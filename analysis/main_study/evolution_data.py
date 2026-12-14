"""Read-only evolutionary analysis, with one run in memory at a time.

Genome IDs identify retained individuals across generations. Parent IDs identify
creating parents only in the newer conservative runs. I keep those two sources
of evidence separate rather than invent ancestry for the original study.
"""
from collections import Counter, defaultdict
import math
from pathlib import Path
import pickle
import statistics as st

import neat

from analysis.first_look.first_look import inspect, read
from analysis.main_study.population_data import (
    Audit, aggregate, check_generation, check_member, close, describe, file_hash,
)
from train import load_neat_config

CHECKPOINTS = {50, 1000, 2500, 5000, 10000, 15000, 17500}
INPUT_LABELS = ['forward speed', 'side speed', 'yaw rate', 'heading error', 'offset',
                'ray -90', 'ray -67.5', 'ray -45', 'ray -22.5', 'ray 0',
                'ray 22.5', 'ray 45', 'ray 67.5', 'ray 90', 'heading 30m', 'heading 100m']
OUTPUT_LABELS = ['steering', 'throttle', 'brake']


def rate(rows):
    return sum(r['completed'] for r in rows) / len(rows) if rows else None


def eligible_parents(members, survival=.2):
    """Match DefaultReproduction's species-local sort and minimum-parent rule."""
    groups = defaultdict(list)
    for member in members:
        groups[member['species_id']].append(member)
    return {sid: sorted(group, key=lambda r: (r['fitness'], r['genome_id']), reverse=True)
            [:max(2, math.ceil(survival * len(group)))] for sid, group in groups.items()}


def classify(members, previous, audit=None):
    groups = defaultdict(list)
    for row in members:
        origin = 'initial' if previous is None else 'retained' if row['genome_id'] in previous else 'offspring'
        if audit is not None and 'origin' in row:
            audit.check(row['origin'] == origin, 'origin_identity', str(row['genome_id']))
        groups[origin].append(row)
    return groups


def topology(genome, cfg):
    """Use the actual pinned network builder, including bias-only nodes.

    A stored/enabled gene is not necessarily evaluated. Link weights of zero
    still count structurally. These counts do not measure causal importance.
    """
    network = neat.nn.FeedForwardNetwork.create(genome, cfg)
    edges = [(source, target, weight) for target, _, _, _, _, links in network.node_evals
             for source, weight in links]
    nodes = {r[0] for r in network.node_evals}
    inputs, outputs = cfg.genome_config.input_keys, cfg.genome_config.output_keys
    used = {a for a, _, _ in edges if a in inputs}
    depths = {key: 0 for key in inputs}
    for target, _, _, _, _, links in network.node_evals:
        depths[target] = 1 + max((depths[source] for source, _ in links), default=0)
    row = dict(stored_hidden=len(set(genome.nodes) - set(outputs)),
               stored_connections=len(genome.connections),
               enabled_connections=sum(c.enabled for c in genome.connections.values()),
               effective_hidden=len(nodes - set(outputs)), effective_edges=len(edges),
               used_inputs=len(used), depth=max((depths[k] for k in outputs), default=0),
               direct_edges=sum(a in inputs and b in outputs for a, b, _ in edges),
               bias_only_nodes=sum(not r[5] for r in network.node_evals),
               used_input_labels=[INPUT_LABELS[inputs.index(key)] for key in inputs if key in used])
    # Paths from inputs distinguish sensor-connected outputs from a constant
    # output supported only by biases. A connection is not a sensitivity test.
    reach = set(inputs)
    for target, _, _, _, _, links in network.node_evals:
        if any(source in reach for source, _ in links):
            reach.add(target)
    row['sensor_connected_outputs'] = [OUTPUT_LABELS[i] for i, key in enumerate(outputs) if key in reach]
    return row, dict(inputs=inputs, outputs=outputs, nodes=sorted(nodes), edges=edges,
                     biases={str(k): genome.nodes[k].bias for k in nodes},
                     depths={str(k): v for k, v in depths.items()},
                     input_labels=dict(zip(map(str, inputs), INPUT_LABELS)))


def collect(batches, log):
    audit = Audit()
    data = {key: [] for key in ('runs', 'generations', 'species', 'offspring', 'outcomes',
                               'pace', 'champions', 'snapshots', 'edges', 'paired_initial')}
    data.update(graphs={}, inputs={}, batch_manifests={}, audits=audit)
    task_reference = None
    starting = {}
    for label, batch in batches:
        batch = Path(batch).resolve()
        manifest, _, issues, _, _ = inspect(batch, include_fixed=label != 'conservative')
        if issues:
            raise ValueError(f'{label}: {issues}')
        if data['batch_manifests']:
            reference = next(iter(data['batch_manifests'].values()))
            audit.check(manifest['versions'] == reference['versions'], 'matched_training_versions', label)
            audit.check(manifest['initial_population_hashes'] == reference['initial_population_hashes'],
                        'matched_initial_population_hashes', label)
            for name in ('environment.py', 'track.py', 'physics/vehicle.py', 'physics/slip_dynamics.py'):
                audit.check(manifest['frozen_files_sha256']['source/' + name] ==
                            reference['frozen_files_sha256']['source/' + name], 'matched_driving_source', name)
        data['batch_manifests'][label] = manifest
        for path in [batch / n for n in ('manifest.json', 'queue.json', 'status.json')]:
            data['inputs'][str(path)] = file_hash(path)
        for job in read(batch / 'queue.json'):
            condition = 'conservative' if label == 'conservative' else job['algorithm']
            source = batch / job['output']
            identity = dict(run=f'{label}/{job["id"]}', condition=condition,
                            track=job['track'], seed=job['seed'])
            log(f'Reconcile {identity["run"]}; derive origins, parent pools and topology.')
            # Include every numerical input and every saved trusted genome.
            names = ['config.json', 'neat.cfg', 'evaluations.json', 'generation_metrics.json',
                     'species_history.json', 'summary.json', 'versions.json', 'provenance.json', 'status.json',
                     'champion.pkl', 'champion_episode.json']
            names += [str(p.relative_to(source)) for p in (source / 'generation_champions').glob('*/champion.pkl')]
            for name in names:
                data['inputs'][str(source / name)] = file_hash(source / name)
            config, rows = read(source / 'config.json'), read(source / 'evaluations.json')
            records, species = read(source / 'generation_metrics.json'), read(source / 'species_history.json')
            summary, cfg = read(source / 'summary.json'), load_neat_config(source / 'neat.cfg')
            task = {k: config[k] for k in ('vehicle', 'simulation', 'observations', 'fitness', 'track')}
            if job['track'] == 'spielberg':
                if task_reference is None:
                    task_reference = task
                audit.check(task == task_reference, 'matched_spielberg_task', identity['run'])
            audit.check(len(rows) == 17500 and len(records) == 350, 'full_budget', identity['run'])
            audit.check(len({(r['generation'], r['genome_id']) for r in rows}) == len(rows), 'unique_evaluation', identity['run'])
            audit.check([r['generation'] for r in rows] == sorted(r['generation'] for r in rows), 'serial_order', identity['run'])
            by_generation, by_species = defaultdict(list), defaultdict(list)
            for row in rows:
                check_member(row, config, audit, identity['run'])
                by_generation[row['generation']].append(row)
                if condition == 'fixed':
                    audit.check(row['hidden_nodes'] == 0 and row['enabled_connections'] == row['total_connections'] == 48,
                                'fixed_topology', identity['run'])
            for row in species:
                by_species[row['generation']].append(row)
                data['species'].append({**identity, **row})
            audit.check(set(by_generation) == set(range(350)), 'generation_range', identity['run'])
            initial = [{k: r[k] for k in ('genome_id', 'fitness', 'progress_fraction', 'completed', 'elapsed_time')}
                       for r in by_generation[0]]
            pair_key = (job['track'], job['seed'])
            if pair_key in starting:
                audit.check(initial == starting[pair_key], 'matched_initial_outcomes', identity['run'])
                data['paired_initial'].append({**identity, 'exact_initial_outcomes_match': initial == starting[pair_key]})
            else:
                starting[pair_key] = initial
            previous, best_so_far, local, child_local = None, -math.inf, [], []
            for generation, members in sorted(by_generation.items()):
                record = records[generation]
                d = aggregate(members)
                check_generation(members, d, record, by_species[generation], audit, identity['run'])
                audit.check(len(members) == 50, 'population_50', identity['run'])
                best_so_far = max(best_so_far, d['fitness_max'])
                d.update(identity, generation=generation, evaluations=(generation + 1) * 50, best_so_far=best_so_far)
                origins = classify(members, previous, audit)
                for origin in ('initial', 'retained', 'offspring'):
                    group = origins[origin]
                    d[origin + '_count'] = len(group)
                    d[origin + '_success_rate'] = rate(group)
                    if origin + '_count' in record:
                        audit.check(len(group) == record[origin + '_count'], 'recorded_origin_count', identity['run'])
                        audit.check(rate(group) == record[origin + '_success_rate'], 'recorded_origin_rate', identity['run'])
                for row in origins['retained']:
                    p = previous[row['genome_id']]
                    audit.check(all(row[k] == p[k] for k in ('fitness', 'completed', 'progress_fraction', 'elapsed_time',
                                                            'hidden_nodes', 'enabled_connections', 'total_connections')),
                                'retained_determinism', identity['run'])
                if previous is not None:
                    pools = eligible_parents(list(previous.values()), cfg.reproduction_config.survival_threshold)
                    pool_all = [m for pool in pools.values() for m in pool]
                    d.update(eligible_parent_count=len(pool_all), eligible_parent_success_rate=rate(pool_all))
                    parent_draws = Counter()
                    for child in origins['offspring']:
                        parents = child.get('parent_ids')
                        if parents is None:
                            continue
                        audit.check(len(parents) == 2 and all(p in previous for p in parents),
                                    'parent_resolution', identity['run'])
                        if len(parents) != 2 or any(p not in previous for p in parents):
                            continue
                        p1, p2 = (previous[k] for k in parents)
                        sid = p1['species_id']
                        pool_ids = {m['genome_id'] for m in pools[sid]}
                        audit.check(p2['species_id'] == sid and set(parents) <= pool_ids,
                                    'parents_eligible_same_species', identity['run'])
                        parent_draws.update(parents)
                        c = dict(**identity, generation=generation, child_id=child['genome_id'],
                                 parents=parents, successful_parents=int(p1['completed']) + int(p2['completed']),
                                 same_parent=parents[0] == parents[1], completed=child['completed'],
                                 fitness=child['fitness'], progress=child['progress_fraction'],
                                 better_parent_fitness=max(p1['fitness'], p2['fitness']),
                                 fitness_delta=child['fitness'] - max(p1['fitness'], p2['fitness']),
                                 reason=child['termination_reason'],
                                 parent_mean_hidden=st.mean([p1['hidden_nodes'], p2['hidden_nodes']]),
                                 child_hidden=child['hidden_nodes'])
                        data['offspring'].append(c)
                        child_local.append(c)
                    d['observed_parent_count'] = len(parent_draws) if parent_draws else None
                    d['parent_draw_hhi'] = sum((n / sum(parent_draws.values())) ** 2 for n in parent_draws.values()) if parent_draws else None
                species_sizes = [s['population_size'] for s in by_species[generation]]
                d.update(species_count=len(species_sizes), largest_species_share=max(species_sizes) / 50,
                         distance_mean=record['pairwise_distance_mean'], distance_median=record['pairwise_distance_median'],
                         fraction_below_threshold=record['pairwise_fraction_below_threshold'])
                d['initial_count_signature_rate'] = sum(r['hidden_nodes'] == 0 and r['enabled_connections'] == r['total_connections'] == 48
                                                        for r in members) / len(members)
                # Successful and failed members stay in separate distributions.
                if d['evaluations'] in CHECKPOINTS:
                    for success in (False, True):
                        subset = [r for r in members if r['completed'] == success]
                        counts = {f'{key}_{stat}': value for key in ('hidden_nodes', 'enabled_connections', 'total_connections')
                                  for stat, value in describe([r[key] for r in subset]).items()}
                        data['outcomes'].append({**identity, 'evaluations': d['evaluations'],
                                                 'completed': success, 'count': len(subset), **counts})
                if generation == 349:
                    success = sorted([r for r in members if r['completed']], key=lambda r: r['mean_lap_time'])
                    data['pace'].append({**identity, 'successes': len(success), 'population': 50,
                                         'fastest_s': success[0]['mean_lap_time'] if success else None,
                                         'median_s': st.median(r['mean_lap_time'] for r in success) if success else None,
                                         'slowest_s': success[-1]['mean_lap_time'] if success else None,
                                         'fastest_id': success[0]['genome_id'] if success else None,
                                         'slowest_id': success[-1]['genome_id'] if success else None,
                                         'failed': 50 - len(success)})
                data['generations'].append(d)
                local.append(d)
                previous = {r['genome_id']: r for r in members}
            champion = summary['champion']
            winner = max(rows, key=lambda r: r['fitness'])
            audit.check(winner['genome_id'] == champion['genome_id'] and close(winner['fitness'], champion['fitness']),
                        'champion_selection', identity['run'])
            with (source / 'champion.pkl').open('rb') as handle:
                genome = pickle.load(handle)  # Only the user's trusted local recordings.
            top, graph = topology(genome, cfg)
            audit.check(genome.key == champion['genome_id'] and close(genome.fitness, champion['fitness']),
                        'champion_pickle_identity', identity['run'])
            audit.check(top['stored_hidden'] == champion['hidden_nodes'] and top['enabled_connections'] == champion['enabled_connections'],
                        'champion_stored_counts', identity['run'])
            episode = read(source / 'champion_episode.json')
            audit.check(episode['metrics']['fitness'] == champion['fitness'], 'champion_episode_identity', identity['run'])
            actions = [p['action'] for p in episode['trajectory'] if p.get('action') is not None]
            controls = {f'{key}_mean': st.mean(a[key] for a in actions) for key in ('steering', 'throttle', 'brake')}
            controls['high_throttle_fraction'] = sum(a['throttle'] >= .95 for a in actions) / len(actions)
            controls['braking_fraction'] = sum(a['brake'] >= .1 for a in actions) / len(actions)
            c = dict(**identity, **top, **controls, genome_id=genome.key,
                     first_best_evaluation=next(i for i, r in enumerate(rows, 1) if r['genome_id'] == genome.key),
                     fitness=champion['fitness'], completed=champion['completed'],
                     progress=champion['progress_fraction'], reason=champion['termination_reason'],
                     mean_lap_s=champion['mean_lap_time'] if champion['completed'] else None,
                     best_lap_s=min(champion['lap_times']) if champion['completed'] else None,
                     median_lap_s=st.median(champion['lap_times']) if champion['completed'] else None,
                     worst_lap_s=max(champion['lap_times']) if champion['completed'] else None,
                     flying_mean_s=st.mean(champion['lap_times'][1:]) if champion['completed'] else None)
            data['champions'].append(c)
            data['graphs'][identity['run']] = graph
            for a, b, weight in graph['edges']:
                data['edges'].append({**identity, 'source': a, 'target': b, 'weight': weight,
                                      'direct': a in graph['inputs'] and b in graph['outputs']})
            for number in (50, 100, 200, 350):
                path = source / f'generation_champions/generation-{number:04d}/champion.pkl'
                if not path.exists():
                    continue
                with path.open('rb') as handle:
                    snapshot = pickle.load(handle)
                sizes, _ = topology(snapshot, cfg)
                recorded = records[number - 1]
                audit.check(snapshot.key == recorded['best_genome_id'] and close(snapshot.fitness, recorded['best_fitness']),
                            'snapshot_generation_winner', str(path))
                data['snapshots'].append({**identity, 'generation': number, 'genome_id': snapshot.key,
                                          'fitness': snapshot.fitness, **sizes})
            final = local[-1]
            final20 = local[-20:]
            before = st.mean(r['success_rate'] for r in local[49:69])
            data['runs'].append({**identity, 'evaluations': len(rows), 'generations': len(local),
                                 'hours': summary['training_wall_seconds'] / 3600,
                                 'first_success': next((i for i, r in enumerate(rows, 1) if r['completed']), None),
                                 'final_success': final['success_rate'], 'final_progress': final['progress_median'],
                                 'last20_success': st.mean(r['success_rate'] for r in final20),
                                 'early20_success': before, 'last20_offspring_success':
                                     st.mean(r['offspring_success_rate'] for r in final20 if r['offspring_success_rate'] is not None),
                                 'last20_retained_success': st.mean(r['retained_success_rate'] for r in final20 if r['retained_success_rate'] is not None),
                                 'last20_retained_count': st.mean(r['retained_count'] for r in final20),
                                 'last20_success_fraction_retained':
                                     sum(r['retained_count'] * r['retained_success_rate'] for r in final20) /
                                     sum(r['success_count'] for r in final20) if sum(r['success_count'] for r in final20) else None,
                                 'last20_hidden': st.mean(r['hidden_mean'] for r in final20),
                                 'last20_enabled': st.mean(r['enabled_mean'] for r in final20),
                                 'min_species': min(r['species_count'] for r in local),
                                 'max_species': max(r['species_count'] for r in local),
                                 'final_distance': final['distance_mean'],
                                 'final_below_threshold': final['fraction_below_threshold'],
                                 'champion_lap_s': champion['mean_lap_time'],
                                 'champion_effective_hidden': top['effective_hidden'],
                                 'champion_effective_edges': top['effective_edges'],
                                 'offspring_both_success_count': sum(r['successful_parents'] == 2 for r in child_local),
                                 'offspring_both_success_rate': rate([r for r in child_local if r['successful_parents'] == 2]),
                                 'offspring_same_parent_fraction': st.mean(r['same_parent'] for r in child_local) if child_local else None,
                                 'unique_genomes': len({r['genome_id'] for r in rows}),
                                 'unique_successful_genomes': len({r['genome_id'] for r in rows if r['completed']}),
                                 'initial_count_signature_after_initial': st.mean(r['initial_count_signature_rate'] for r in local[1:])})
            del rows, by_generation, episode
    return data
