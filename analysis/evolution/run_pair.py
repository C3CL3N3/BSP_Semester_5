"""Freeze and run one seed under reference and conservative evolution settings.

Both runs start fresh and use the same driving task and numerical population.
Results are compared at a shared complete-generation budget, including new
offspring success. Training is serial within each of the two independent runs.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import shutil
import statistics as st
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from environment import Environment, load_config
from train import _json, load_neat_config
from manage_runs import initial_hash, runtime_versions, schedule


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def prepare(folder, task_path, seed, generations, hours):
    if seed < 0 or generations < 1 or not math.isfinite(hours) or hours <= 0:
        raise ValueError('Invalid seed, generations or training hours.')
    config = load_config(task_path)
    config['seed'] = seed
    config = Environment(config).config  # Keep the exact embedded study geometry.
    if config['simulation']['target_laps'] != 3:
        raise ValueError('This comparison requires the three-lap task.')
    profiles = {'reference': ROOT / 'configs/neat_reference.cfg', 'conservative': ROOT / 'neat.cfg'}
    sizes = {load_neat_config(path).pop_size for path in profiles.values()}
    if len(sizes) != 1:
        raise ValueError('Profiles have different population sizes.')
    population = sizes.pop()
    hashes = {name: initial_hash(path, seed) for name, path in profiles.items()}
    if len(set(hashes.values())) != 1:
        raise ValueError('Initial numerical populations do not match.')
    config['training'].update(generations=generations, max_evaluations=population * generations,
                              wall_clock_budget_s=hours * 3600, render_every_generations=25,
                              render_mode='png', save_baseline_trajectory=False)
    folder.mkdir(parents=True, exist_ok=False)
    source = folder / 'source'; source.mkdir()
    (folder / 'configs').mkdir()
    for name in ('train.py', 'environment.py', 'track.py', 'population_stats.py', 'baseline.py',
                 'replay.py', 'replay_effects.py', 'manage_runs.py'):
        shutil.copy2(ROOT / name, source / name)
    shutil.copytree(ROOT / 'physics', source / 'physics', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copy2(__file__, folder / 'run_pair.py')
    jobs = []
    for name, path in profiles.items():
        shutil.copy2(path, folder / 'configs' / f'{name}.cfg')
        _json(folder / 'configs' / f'{name}.json', config)
        jobs.append({'id': f'{name}-s{seed}', 'profile': name, 'state': 'pending',
                     'config': f'configs/{name}.json', 'neat_config': f'configs/{name}.cfg',
                     'output': f'runs/{name}-s{seed}', 'log': f'{name}-s{seed}.log'})
    files = [p for base in (source, folder / 'configs') for p in base.rglob('*') if p.is_file()]
    _json(folder / 'manifest.json', {'created_utc': datetime.now(timezone.utc).isoformat(),
          'seed': seed, 'generations': generations, 'population': population,
          'evaluations_per_run': population * generations, 'hours_per_run': hours,
          'task_source': str(task_path.resolve()), 'task_source_sha256': sha(task_path),
          'initial_population_sha256': hashes, 'versions': runtime_versions(),
          'files_sha256': {str(p.relative_to(folder)): sha(p) for p in files},
          'command': shlex.join([sys.executable, *sys.argv]),
          'scope': 'One fresh seed, paired profiles. Development comparison; not part of the main study.'})
    _json(folder / 'queue.json', jobs)
    _json(folder / 'status.json', {'phase': 'prepared', 'runs': 2})
    print(f'Prepared fresh seed {seed}: {generations} generations / {population * generations} evaluations per profile.', flush=True)
    print('Initial numerical populations match exactly.', flush=True)


def shared_budget(generations):
    """Use complete-population endpoints; never compare two unequal budgets."""
    endpoints = []
    for rows in generations:
        cumulative, complete = 0, {}
        for row in rows:
            cumulative += row['evaluated']
            if row['complete']:
                complete[cumulative] = row
        endpoints.append(complete)
    common = set.intersection(*(set(rows) for rows in endpoints))
    budget = max(common) if common else 0
    return budget, [rows.get(budget) for rows in endpoints]


def comparison_report(folder, jobs):
    from analysis.study import write_csv
    from analysis.main_study.population_data import describe
    summaries = [read(folder / j['output'] / 'summary.json') for j in jobs]
    histories = [read(folder / j['output'] / 'generation_metrics.json') for j in jobs]
    budget, endpoints = shared_budget(histories)
    if not budget:
        (folder / 'REPORT.md').write_text('# Seed comparison\n\nNo shared complete populations; inspect the run logs and caps.\n')
        return
    rows = []
    for job, summary, history, end in zip(jobs, summaries, histories, endpoints):
        evaluations = read(folder / job['output'] / 'evaluations.json')[:budget]
        final = [r for r in evaluations if r['generation'] == end['generation']]
        best = max(evaluations, key=lambda r: r['fitness'])
        first = next((i for i, r in enumerate(evaluations, 1) if r['completed']), None)
        recent = [r for r in history if r['complete'] and r['generation'] <= end['generation']][-20:]
        offspring = [r for r in final if r['origin'] == 'offspring']
        rows.append({'profile': job['profile'], 'shared_evaluations': budget,
                     'actual_evaluations': summary['evaluated_genomes'], 'stop_reason': summary['stop_reason'],
                     'first_success_evaluations': first, 'final_population_success_rate': end['success_rate'],
                     'recent_population_success_rate': st.mean(r['success_rate'] for r in recent),
                     'recent_generations': len(recent), 'final_offspring_count': len(offspring),
                     'final_offspring_success_rate': sum(r['completed'] for r in offspring) / len(offspring) if offspring else None,
                     'median_progress': describe([r['progress_fraction'] for r in final])['median'],
                     'median_fitness': end['median_fitness'], 'best_fitness': best['fitness'],
                     'selected_mean_lap_s': best['mean_lap_time'] if best['completed'] else None,
                     'training_hours': summary['training_wall_seconds'] / 3600})
    write_csv(folder / 'comparison.csv', rows)
    labels = [('first_success_evaluations', 'First three-lap success, evaluations', 1),
              ('final_population_success_rate', 'Population completion at shared endpoint, %', 100),
              ('recent_population_success_rate', 'Recent population mean completion, %', 100),
              ('final_offspring_success_rate', 'New offspring completion at shared endpoint, %', 100),
              ('median_progress', 'Population median progress, %', 100),
              ('median_fitness', 'Population median fitness', 1),
              ('selected_mean_lap_s', 'Selected completed mean lap time, s', 1)]
    lines = ['# Fresh seed evolution comparison', '',
             f'Seed {read(folder / "manifest.json")["seed"]}; {budget:,} shared finished evaluations in complete populations.', '',
             'Both profiles started fresh from exactly matched numerical populations and the same frozen driving task. No previous champion was used to initialise training.', '',
             '| Measurement | Reference | Conservative |', '| --- | ---: | ---: |']
    for key, label, scale in labels:
        values = ['n/a' if r[key] is None else f'{r[key] * scale:.3f}' for r in rows]
        lines.append(f'| {label} | {values[0]} | {values[1]} |')
    lines += ['', '## Interpretation', '',
              'This is one seed and a short shared budget. Retained elites are separated from newly created offspring. Recent completion averages up to twenty complete generations at the shared endpoint and is descriptive.', '',
              'A first-success event that did not occur by the shared budget is n/a. Selected lap time belongs to the highest-fitness individual within that budget, conditional on completing three laps. Compare progress and completion alongside pace.', '',
              'Both the initial profiles and numerical population fingerprints, runtime versions and source hashes are in manifest.json. Actual endpoint counts, stop reasons and training durations are in comparison.csv; differing time-capped endpoints are not treated as equal budgets.', '',
              '![Learning curves](comparison.png)', '', 'Read the curves and seed variation before generalising this result to other seeds or circuits.']
    (folder / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for ax, (field, label, scale) in zip(axes.flat, [('success_rate', 'Population completion (%)', 100),
                     ('offspring_success_rate', 'New offspring completion (%)', 100),
                     ('median_fitness', 'Population median fitness', 1), ('mean_fitness', 'Population mean fitness', 1)]):
        for job, history, color in zip(jobs, histories, ('#2563eb', '#d97518')):
            selected = [r for r in history if r['complete'] and (r['generation'] + 1) * r['evaluated'] <= budget]
            ax.plot([(r['generation'] + 1) * r['evaluated'] for r in selected],
                    [r[field] * scale if r[field] is not None else float('nan') for r in selected],
                    label=job['profile'], color=color, lw=1.6)
        ax.set(xlabel='Finished genome evaluations', ylabel=label)
        if scale == 100: ax.set_ylim(0, 100)
        ax.grid(alpha=.2); ax.legend(frameon=False)
    fig.suptitle(f'Fresh seed {read(folder / "manifest.json")["seed"]}: shared-budget evolution comparison', fontsize=17)
    fig.tight_layout(); fig.savefig(folder / 'comparison.png', dpi=220); plt.close(fig)
    print(f'Comparison: {folder / "REPORT.md"}', flush=True)


def start(folder):
    with (folder / 'manager.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = read(folder / 'manifest.json')
        if runtime_versions() != manifest['versions']:
            raise RuntimeError('Runtime versions differ from the prepared pair.')
        for path, digest in manifest['files_sha256'].items():
            if sha(folder / path) != digest:
                raise RuntimeError(f'Frozen experiment file changed: {path}')
        jobs = read(folder / 'queue.json')
        if any(j['state'] not in ('pending', 'completed', 'capped') for j in jobs):
            raise RuntimeError('A previous job is running or needs inspection; do not restart it automatically.')
        _json(folder / 'status.json', {'phase': 'training', 'pid': os.getpid(), 'runs': 2})
        def command(job):
            return [sys.executable, '-u', 'train.py', '--config', str(folder / job['config']),
                    '--neat-config', str(folder / job['neat_config']), '--output', str(folder / job['output'])]
        try:
            schedule(folder, jobs, 2, command)
            comparison_report(folder, jobs)
        except BaseException as exc:
            _json(folder / 'status.json', {'phase': 'interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed', 'error': str(exc)})
            raise
        _json(folder / 'status.json', {'phase': 'complete', 'runs': 2, 'report': 'REPORT.md'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--generations', type=int, default=50)
    parser.add_argument('--hours', type=float, default=2.)
    parser.add_argument('--start', action='store_true')
    args = parser.parse_args()
    folder = args.folder.resolve()
    if not folder.exists():
        if args.config is None: parser.error('Supply --config when preparing a pair.')
        prepare(folder, args.config, args.seed, args.generations, args.hours)
    if args.start: start(folder)
    else: print(json.dumps(read(folder / 'status.json'), indent=2))


if __name__ == '__main__':
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        os.environ[key] = '1'
    main()
