"""Read and reconcile the population records without loading genomes or physics.

Every derived statistic has an explicit denominator. A repeated elite is an
evaluated member of that generation, not a new independent experimental repeat.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import math
import statistics as st

from analysis.first_look.first_look import inspect, read


CHECKPOINTS = (50, 1000, 2500, 5000, 10000, 15000, 17500)
CONDITIONS = [('spielberg', 'full'), ('monza', 'full'), ('budapest', 'full'), ('spielberg', 'fixed')]
LABELS = ['Spielberg / full NEAT', 'Monza / full NEAT', 'Budapest / full NEAT', 'Spielberg / fixed topology']
REL_TOL, ABS_TOL = 1e-10, 1e-12
REASONS = ('completed', 'off_track', 'stalled', 'invalid_progress', 'wrong_way', 'time_limit', 'invalid_state', 'invalid_action')
INPUT_FILES = ('config.json', 'neat.cfg', 'evaluations.json', 'generation_metrics.json', 'species_history.json',
               'summary.json', 'provenance.json', 'versions.json', 'status.json')


def file_hash(path):
    result = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def close(a, b):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=REL_TOL, abs_tol=ABS_TOL)


@dataclass
class Audit:
    """Count every check but keep only a few examples if a category fails."""
    checked: Counter = field(default_factory=Counter)
    failed: Counter = field(default_factory=Counter)
    examples: list = field(default_factory=list)

    def check(self, condition, category, detail):
        self.checked[category] += 1
        if not condition:
            self.failed[category] += 1
            if len(self.examples) < 30:
                self.examples.append(f'{category}: {detail}')


def describe(values):
    """Inclusive quartiles match the recorder, including a one-member subset.

    An empty successful subset has no lap time. Returning None prevents failures
    from appearing as zero-second laps in tables and plots.
    """
    if not values:
        return {k: None for k in ('mean', 'median', 'q1', 'q3', 'min', 'max', 'std')}
    q1, _, q3 = st.quantiles(values, n=4, method='inclusive') if len(values) > 1 else [values[0]] * 3
    return dict(mean=st.mean(values), median=st.median(values), q1=q1, q3=q3,
                min=min(values), max=max(values), std=st.pstdev(values))


def aggregate(members):
    """Summarise one complete population, never a mixture of generations."""
    n = len(members)
    row = {'evaluated': n}
    for source, prefix in [('fitness', 'fitness'), ('progress_fraction', 'progress'),
                           ('hidden_nodes', 'hidden'), ('enabled_connections', 'enabled'),
                           ('total_connections', 'total_connections')]:
        row.update({f'{prefix}_{k}': v for k, v in describe([m[source] for m in members]).items()})
    for laps in (1, 2, 3):
        row[f'lap{laps}_rate'] = sum(m['laps_completed'] >= laps for m in members) / n
    row['success_count'] = sum(m['completed'] for m in members)
    row['success_rate'] = row['success_count'] / n
    for field in ('time_bonus', 'speed_bonus', 'overlap_penalty'):
        row[f'{field}_mean'] = st.mean(m[field] for m in members)
    # The completion term is hard-coded as 2 in the frozen environment. It is
    # derived here, not mislabelled as an independently recorded measurement.
    row['completion_bonus_mean'] = 2 * row['success_rate']
    row['overlap_contribution_mean'] = -row['overlap_penalty_mean']
    successful = [m for m in members if m['completed']]
    row['successful_lap_median_s'] = describe([m['mean_lap_time'] for m in successful])['median']
    row['successful_flying_lap_median_s'] = describe([st.mean(m['lap_times'][1:]) for m in successful])['median']
    row['best_median_gap'] = row['fitness_max'] - row['fitness_median']
    counts = Counter(m['termination_reason'] for m in members)
    for reason in REASONS:
        row[f'reason_{reason}_count'] = counts[reason]
        row[f'reason_{reason}_rate'] = counts[reason] / n
    return row


def check_member(m, config, audit, context):
    """Use recorded components and timing to detect inconsistent measurements.

    This checks accounting identities. It does not claim to validate the physical
    realism of the vehicle or rerun the environment.
    """
    laps, success = m['laps_completed'], m['completed']
    audit.check(type(success) is bool and type(laps) is int and 0 <= laps <= 3,
                'outcome_types', context)
    audit.check(m['target_laps'] == 3 and m['seed'] == config['seed'], 'task_identity', context)
    audit.check(success == (laps == 3) and success == (m['termination_reason'] == 'completed'),
                'completion_consistency', context)
    audit.check(0 <= m['progress_fraction'] <= 1 and (not success or close(m['progress_fraction'], 1)),
                'progress_bounds', context)
    audit.check(m['termination_reason'] in REASONS, 'known_termination', context)
    audit.check(len(m['lap_times']) == laps and all(t > 0 for t in m['lap_times']), 'lap_records', context)
    expected_mean = sum(m['lap_times']) / laps if laps else None
    audit.check(m['mean_lap_time'] is None if expected_mean is None else close(m['mean_lap_time'], expected_mean),
                'lap_mean', context)
    audit.check((m['total_time'] is None and m['lap_time'] is None) if not success else
                close(m['total_time'], m['elapsed_time']) and close(m['total_time'], sum(m['lap_times']))
                and close(m['lap_time'], expected_mean), 'completed_time', context)
    f = config['fitness']
    time_bonus = f['time_bonus_weight'] * f['reference_lap_time_s'] / (f['reference_lap_time_s'] + expected_mean) if success else 0
    expected_fitness = m['progress_fraction'] + 2 * success + m['time_bonus'] + m['speed_bonus'] - m['overlap_penalty']
    audit.check(close(time_bonus, m['time_bonus']), 'time_reward', context)
    audit.check(close(expected_fitness, m['fitness']), 'fitness_accounting', context)
    audit.check(-ABS_TOL <= m['speed_bonus'] <= f['speed_bonus_weight'] + ABS_TOL
                and -ABS_TOL <= m['overlap_penalty'] <= f['overlap_penalty_weight'] + ABS_TOL,
                'reward_bounds', context)
    audit.check(close(m['elapsed_time'], m['physics_steps'] * config['simulation']['physics_dt_s']),
                'simulated_time', context)
    audit.check(all(type(m[k]) is int and m[k] >= 0 for k in ('hidden_nodes', 'enabled_connections', 'total_connections'))
                and m['enabled_connections'] <= m['total_connections'], 'stored_counts', context)


def check_generation(members, derived, recorded, species, audit, context):
    """Reconcile independently calculated summaries and species denominators."""
    mapping = {'best_fitness': 'fitness_max', 'mean_fitness': 'fitness_mean', 'median_fitness': 'fitness_median',
               'min_fitness': 'fitness_min', 'fitness_std': 'fitness_std', 'fitness_q1': 'fitness_q1',
               'fitness_q3': 'fitness_q3', 'success_count': 'success_count', 'success_rate': 'success_rate',
               'mean_hidden_nodes': 'hidden_mean', 'mean_enabled_connections': 'enabled_mean'}
    audit.check(recorded['complete'] and recorded['evaluated'] == len(members) == recorded['population_size'],
                'complete_generation', context)
    for target, source in mapping.items():
        agrees = derived[source] == recorded[target] if target == 'success_count' else close(derived[source], recorded[target])
        audit.check(agrees, 'generation_summary', f'{context}/{target}')
    audit.check(recorded['one_lap_count'] == sum(m['laps_completed'] >= 1 for m in members), 'one_lap_count', context)
    audit.check(Counter(m['termination_reason'] for m in members) == recorded['termination_counts'], 'termination_counts', context)
    by_id = {m['genome_id']: m for m in members}
    best = by_id.get(recorded['best_genome_id'])
    audit.check(best is not None and close(best['fitness'], derived['fitness_max'])
                and close(best['distance_to_generation_best'], 0), 'generation_reference', context)
    assignment = defaultdict(list)
    for m in members:
        assignment[m['species_id']].append(m)
    audit.check(len({s['species_id'] for s in species}) == len(species)
                and set(assignment) == {s['species_id'] for s in species}, 'species_assignment', context)
    for s in species:
        group = assignment.get(s['species_id'], [])
        audit.check(s['complete'] and len(group) == s['evaluated'] == s['population_size']
                    and s['success_count'] == sum(m['completed'] for m in group), 'species_counts', context)
        if group:
            audit.check(close(s['mean_fitness'], st.mean(m['fitness'] for m in group))
                        and close(s['best_fitness'], max(m['fitness'] for m in group)), 'species_fitness', context)


def collect(batch, log):
    """Keep one run's individual records in memory at a time.

    Generation summaries and checkpoint distributions are small enough to retain.
    This avoids duplicating all 350,000 source evaluations in an export.
    """
    queue = read(batch / 'queue.json')
    input_paths = {batch / name for name in ('manifest.json', 'queue.json', 'status.json')}
    input_paths.update(batch / job['output'] / name for job in queue for name in INPUT_FILES)
    # Capture identity before calculation, then check it again after all exports.
    # This detects source changes across the actual analysis interval.
    input_hashes = {str(p.relative_to(batch)): file_hash(p) for p in sorted(input_paths)}
    manifest, first_rows, issues, _, _ = inspect(batch)
    if issues:
        raise ValueError(f'First-look integrity checks failed: {issues}')
    inventory = {r['id']: r for r in first_rows}
    audit, generations, runs, checkpoints, distributions = Audit(), [], [], [], []
    audit.check(queue == read(batch / 'queue.json'), 'stable_queue', str(batch))
    for job in queue:
        source = batch / job['output']
        log(f'Reading and reconciling {job["id"]}')
        paths = {name: source / name for name in INPUT_FILES}
        config, members = read(paths['config.json']), read(paths['evaluations.json'])
        recorded, species = read(paths['generation_metrics.json']), read(paths['species_history.json'])
        summary = read(paths['summary.json'])
        identity = {'run': job['id'], 'track': job['track'], 'algorithm': job['algorithm'], 'seed': job['seed']}
        audit.check(len(members) == manifest['evaluations_per_run'], 'run_evaluation_count', job['id'])
        audit.check(len(recorded) == manifest['generations'], 'run_generation_count', job['id'])
        keys = [(m['generation'], m['genome_id']) for m in members]
        audit.check(len(set(keys)) == len(keys), 'unique_evaluation_keys', job['id'])
        order = [m['generation'] for m in members]
        audit.check(order == sorted(order), 'serial_evaluation_order', job['id'])
        by_generation, by_species = defaultdict(list), defaultdict(list)
        for s in species:
            by_species[s['generation']].append(s)
        for i, member in enumerate(members, 1):
            by_generation[member['generation']].append(member)
            check_member(member, config, audit, f'{job["id"]}/{i}')
            if job['algorithm'] == 'fixed':
                audit.check(member['hidden_nodes'] == 0 and member['enabled_connections'] == member['total_connections'] == 48,
                            'fixed_structure', f'{job["id"]}/{i}')
        audit.check(set(by_generation) == set(range(manifest['generations'])), 'generation_indices', job['id'])
        audit.check(len({g['generation'] for g in recorded}) == len(recorded), 'unique_generation_rows', job['id'])
        by_record = {g['generation']: g for g in recorded}
        local, budget, best_so_far = [], 0, -math.inf
        for g, group in sorted(by_generation.items()):
            budget += len(group)
            d = aggregate(group)
            r = by_record[g]
            check_generation(group, d, r, by_species[g], audit, f'{job["id"]}/{g}')
            audit.check(len(group) == manifest['population'], 'population_size', f'{job["id"]}/{g}')
            best_so_far = max(best_so_far, d['fitness_max'])
            d.update(identity, generation=g, evaluations=budget, best_so_far=best_so_far)
            local.append(d)
            generations.append(d)
            if budget in CHECKPOINTS:
                checkpoints.append(d)
                for m in group:
                    distributions.append({**identity, 'evaluations': budget, **{k: m[k] for k in
                                          ('genome_id', 'fitness', 'progress_fraction', 'completed', 'laps_completed')}})
        champion = summary['champion']
        original_best = max(members, key=lambda m: m['fitness'])
        extras = ('genome_id', 'hidden_nodes', 'enabled_connections', 'reload_verified')
        audit.check(original_best['genome_id'] == champion['genome_id']
                    and all(original_best[k] == v for k, v in champion.items() if k not in extras),
                    'champion_selection', job['id'])
        first = next(((i, m) for i, m in enumerate(members, 1) if m['completed']), (None, None))
        final, initial = local[-1], local[0]
        runs.append({**identity, 'evaluations': budget, 'generations': len(local),
                     'hours': inventory[job['id']]['hours'], 'champion_lap_s': champion['mean_lap_time'],
                     'champion_genome_id': champion['genome_id'], 'first_success_evaluations': first[0],
                     'first_success_generation': first[1]['generation'] + 1 if first[1] else None,
                     'initial_success_rate': initial['success_rate'], 'final_success_rate': final['success_rate'],
                     'last20_success_rate': st.mean(d['success_rate'] for d in local[-20:]),
                     'initial_progress_median': initial['progress_median'], 'final_progress_median': final['progress_median'],
                     'initial_fitness_median': initial['fitness_median'], 'final_fitness_median': final['fitness_median'],
                     'final_fitness_best': final['fitness_max'], 'final_successful_count': final['success_count'],
                     'final_successful_lap_median_s': final['successful_lap_median_s'],
                     'repeated_id_evaluations': len(members) - len({m['genome_id'] for m in members})})
        del members
    return {'manifest': manifest, 'audit': audit, 'runs': runs, 'generations': generations,
            'checkpoints': checkpoints, 'distributions': distributions, 'input_paths': sorted(input_paths), 'input_hashes': input_hashes}
