"""Run frozen champions on the frozen study targets, then watch their replays.

Prepare: python analysis/main_study/transfer_study.py outputs/transfer-study --study outputs/study-...
Run:     python analysis/main_study/transfer_study.py outputs/transfer-study --start
Watch:   python analysis/main_study/transfer_study.py outputs/transfer-study --watch spielberg-s42-full--monza
"""
import argparse
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import hashlib
from importlib.metadata import version
import json
import multiprocessing
import os
from pathlib import Path
import platform
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
CORE = ['environment.py', 'track.py', 'train.py', 'population_stats.py', 'baseline.py',
        'physics/__init__.py', 'physics/vehicle.py', 'physics/slip_dynamics.py']
PACKAGES = ['neat-python', 'numpy', 'shapely', 'matplotlib', 'pygame-ce']


def read(path):
    return Path(path).read_text(encoding='utf-8')


def load(path):
    return json.loads(read(path))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def config_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def write(path, value):
    from train import _json
    _json(path, value)


def now():
    return datetime.now(timezone.utc).isoformat()


def runtime():
    return {'versions': {'python': platform.python_version(), **{p: version(p) for p in PACKAGES}},
            'core_sha256': {p: digest(ROOT / p) for p in CORE},
            'runner_sha256': digest(__file__), 'transfer_sha256': digest(ROOT / 'transfer.py'),
            'hardware': {'system': platform.system(), 'machine': platform.machine(),
                         'logical_cpus': os.cpu_count()}}


def prepare_batch(study, folder):
    study = study.resolve()
    source_manifest = load(study / 'manifest.json')
    if load(study / 'status.json')['phase'] != 'complete':
        raise ValueError('Training study is not complete.')
    for path, expected in source_manifest['frozen_files_sha256'].items():
        if digest(study / path) != expected:
            raise ValueError(f'Frozen training file changed: {path}')
    identity = runtime()
    for path in CORE:
        if identity['core_sha256'][path] != source_manifest['frozen_files_sha256'][f'source/{path}']:
            raise ValueError(f'Driving code differs from frozen study: {path}')
    sources = {}
    targets = {}
    for job in load(study / 'queue.json'):
        source = study / job['output']
        if load(source / 'status.json')['phase'] != 'complete':
            raise ValueError(f'Unfinished source run: {job["id"]}')
        config = load(source / 'config.json')
        if config != load(study / job['config']):
            raise ValueError(f'Source settings differ from manifest: {job["id"]}')
        if digest(source / 'neat.cfg') != digest(study / job['neat_config']):
            raise ValueError(f'Source NEAT settings differ: {job["id"]}')
        if config['simulation']['target_laps'] != 3:
            raise ValueError('The transfer study requires three laps.')
        # All non-geometric driving settings must agree between sources.
        common = {key: config[key] for key in ('vehicle', 'observations', 'fitness', 'simulation')}
        common = deepcopy(common)
        common['simulation'].pop('max_episode_s')
        if sources and common != next(iter(sources.values()))['common_settings']:
            raise ValueError('Source driving settings differ beyond target episode limits.')
        if job['track'] in targets:
            target = targets[job['track']]
            if target['track'] != config['track'] or target['simulation']['max_episode_s'] != config['simulation']['max_episode_s']:
                raise ValueError('Frozen target settings differ between source runs.')
        else:
            targets[job['track']] = {'track': config['track'],
                                    'simulation': {'max_episode_s': config['simulation']['max_episode_s']}}
        champion = load(source / 'summary.json')['champion']
        if not champion['reload_verified']:
            raise ValueError('Source champion was not reload verified.')
        expected = {k: v for k, v in champion.items()
                    if k not in ('genome_id', 'hidden_nodes', 'enabled_connections', 'reload_verified')}
        sources[job['id']] = {
            'path': str(source), 'track': job['track'], 'seed': job['seed'], 'algorithm': job['algorithm'],
            'genome_id': champion['genome_id'], 'expected_metrics': expected, 'common_settings': common,
            'files_sha256': {p: digest(source / p) for p in ('champion.pkl', 'config.json', 'neat.cfg')},
        }
    if set(targets) != set(source_manifest['tracks']):
        raise ValueError('Target tracks do not match the training manifest.')
    jobs = [{'id': f'{name}--{target}', 'source': name, 'target': target,
             'own_circuit': source['track'] == target, 'state': 'pending'}
            for name, source in sources.items() for target in source_manifest['tracks']]
    # Validate that all intended source conditions are present exactly once.
    expected_sources = {(t, 'full', s) for t in source_manifest['tracks'] for s in source_manifest['seeds']}
    expected_sources.update(('spielberg', 'fixed', s) for s in source_manifest['seeds'])
    if {(s['track'], s['algorithm'], s['seed']) for s in sources.values()} != expected_sources:
        raise ValueError('Expected full three-circuit and fixed Spielberg source conditions.')
    folder.mkdir(parents=True, exist_ok=False)
    (folder / 'episodes').mkdir()
    (folder / 'targets').mkdir()
    for target, config in targets.items():
        write(folder / 'targets' / f'{target}.json', config)
    manifest = {'created_utc': now(), 'study': str(study), 'study_manifest_sha256': digest(study / 'manifest.json'),
                'training_versions': source_manifest['versions'], 'runtime': identity,
                'runtime_matches_training_versions': identity['versions'] == source_manifest['versions'],
                'runtime_policy': 'Exact frozen driving source; exact own-circuit metrics required for every champion. Runtime version differences are recorded.',
                'sources': sources, 'targets': {t: config_hash(c) for t, c in targets.items()},
                'episodes': len(jobs), 'own_checks': sum(j['own_circuit'] for j in jobs)}
    write(folder / 'manifest.json', manifest)
    write(folder / 'queue.json', jobs)
    write(folder / 'status.json', {'phase': 'prepared', 'episodes': len(jobs), 'completed': 0})
    print(f'Prepared {len(jobs)} episodes, including {manifest["own_checks"]} own-circuit checks: {folder}', flush=True)
    if not manifest['runtime_matches_training_versions']:
        print('Runtime versions differ from training; all exact own-circuit checks must pass before transfer.', flush=True)


def validate_batch(folder, manifest):
    current = runtime()
    for field in ('versions', 'core_sha256', 'runner_sha256', 'transfer_sha256'):
        if current[field] != manifest['runtime'][field]:
            raise ValueError(f'Transfer runtime changed since preparation: {field}')
    study = Path(manifest['study'])
    if digest(study / 'manifest.json') != manifest['study_manifest_sha256']:
        raise ValueError('Source study manifest changed.')
    for source in manifest['sources'].values():
        for path, expected in source['files_sha256'].items():
            if digest(Path(source['path']) / path) != expected:
                raise ValueError(f'Source champion/settings changed: {source["path"]}/{path}')
    for target, expected in manifest['targets'].items():
        if config_hash(load(folder / 'targets' / f'{target}.json')) != expected:
            raise ValueError(f'Target settings changed: {target}')


def evaluate(folder, job, source):
    from transfer import prepare, drive
    started = time.monotonic()
    target = folder / 'targets' / f'{job["target"]}.json'
    env, network, key = prepare(Path(source['path']), target_config=target)
    if key != source['genome_id']:
        raise ValueError('Loaded genome identity differs from manifest.')
    episode = drive(env, network)
    episode.update(source_run=source['path'], genome_id=key, source_track=source['track'],
                   target_track=job['target'], seed=source['seed'], algorithm=source['algorithm'],
                   own_circuit=job['own_circuit'], created_utc=now(),
                   transfer_manifest_sha256=digest(folder / 'manifest.json'),
                   champion_sha256=source['files_sha256']['champion.pkl'])
    result_folder = folder / 'episodes' / job['id']
    result_folder.mkdir(exist_ok=True)
    write(result_folder / 'champion_episode.json', episode)
    differences = {k: {'expected': source['expected_metrics'].get(k), 'actual': episode['metrics'].get(k)}
                   for k in set(source['expected_metrics']) | set(episode['metrics'])
                   if source['expected_metrics'].get(k) != episode['metrics'].get(k)} if job['own_circuit'] else {}
    result = {'id': job['id'], 'state': 'mismatch' if differences else 'completed',
              'completed_utc': now(), 'wall_seconds': time.monotonic() - started,
              'episode_sha256': digest(result_folder / 'champion_episode.json'),
              'metrics': episode['metrics'], 'differences': differences}
    write(result_folder / 'result.json', result)
    return result


def reconcile(folder, jobs):
    for job in jobs:
        result_path = folder / 'episodes' / job['id'] / 'result.json'
        if result_path.exists():
            result = load(result_path)
            if result['id'] != job['id']:
                raise ValueError(f'Saved result has the wrong identity: {job["id"]}')
            if digest(result_path.parent / 'champion_episode.json') != result['episode_sha256']:
                raise ValueError(f'Saved episode changed: {job["id"]}')
            job.update(result)
        elif job['state'] == 'completed':
            raise ValueError(f'Completed episode has no result record: {job["id"]}')
        elif job['state'] == 'running':
            job.update(state='pending')
        if job['state'] in ('mismatch', 'error'):
            raise ValueError(f'Investigate {job["id"]} ({job["state"]}) before continuing.')


def save_progress(folder, jobs, phase):
    write(folder / 'queue.json', jobs)
    write(folder / 'status.json', {'phase': phase, 'updated_utc': now(), 'episodes': len(jobs),
                                 'completed': sum(j['state'] == 'completed' for j in jobs),
                                 'own_checks_passed': sum(j['state'] == 'completed' and j['own_circuit'] for j in jobs)})


def run_phase(folder, manifest, jobs, own, workers):
    pending = iter(j for j in jobs if j['own_circuit'] == own and j['state'] != 'completed')
    phase = 'own_circuit_checks' if own else 'transferring'
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context('spawn')) as pool:
        active = {}
        def launch():
            job = next(pending, None)
            if job is None:
                return
            job['state'] = 'running'
            active[pool.submit(evaluate, folder, dict(job), manifest['sources'][job['source']])] = job
            print(f'Start {job["id"]}', flush=True)
        for _ in range(workers):
            launch()
        save_progress(folder, jobs, phase)
        while active:
            done, _ = wait(active, timeout=30, return_when=FIRST_COMPLETED)
            if not done:
                print(f'{phase}: {sum(j["state"] == "completed" for j in jobs)}/{len(jobs)} finished; {len(active)} active', flush=True)
                continue
            # Inspect all returned results before launching replacements.
            for future in done:
                job = active.pop(future)
                try:
                    job.update(future.result())
                except Exception as exc:
                    job.update(state='error', error=str(exc))
                save_progress(folder, jobs, phase)
                metrics = job.get('metrics', {})
                print(f'{job["state"]}: {job["id"]}; {metrics.get("termination_reason")}; progress={metrics.get("progress_fraction")}', flush=True)
            if any(j['state'] in ('mismatch', 'error') for j in jobs):
                save_progress(folder, jobs, 'needs_investigation')
                raise RuntimeError('Own-circuit mismatch or evaluation error; see queue.json and episode result.json.')
            for _ in done:
                launch()
            save_progress(folder, jobs, phase)


def summarise(folder, manifest, jobs):
    groups = defaultdict(list)
    for job in jobs:
        source = manifest['sources'][job['source']]
        groups[(source['algorithm'], source['track'], job['target'])].append(job['metrics'])
    lines = ['# Frozen champion transfer results', '',
             f'{len(jobs)} deterministic episodes; {manifest["own_checks"]} exact own-circuit checks passed.', '',
             'Controllers were selected from training fitness only. Each target used its frozen study geometry and its own three-lap episode cap.', '',
             '| Algorithm | Training circuit | Target | Three-lap completion | Progress median (range) | Successful mean lap median (range), s |',
             '| --- | --- | --- | ---: | --- | --- |']
    for (algorithm, source, target), values in groups.items():
        progress = [v['progress_fraction'] for v in values]
        laps = [v['mean_lap_time'] for v in values if v['completed']]
        pace = f'{statistics.median(laps):.2f} ({min(laps):.2f}–{max(laps):.2f})' if laps else 'n/a'
        lines.append(f'| {algorithm} | {source} | {target} | {len(laps)}/{len(values)} | '
                     f'{statistics.median(progress):.3f} ({min(progress):.3f}–{max(progress):.3f}) | {pace} |')
    lines += ['', 'Lap times include the standing-start lap and are conditional on three-lap completion. Compare pace within a target circuit. All failures remain in the progress summaries.', '',
              f'Training versions: `{manifest["training_versions"]}`.', '',
              f'Transfer versions: `{manifest["runtime"]["versions"]}`.', '',
              'Driving source hashes match the frozen study. Runtime version differences, where present, were retained in the manifest and checked through exact own-circuit metric reproduction for every champion.', '',
              'Watch a completed episode from the project root:', '', '```sh',
              f'.venv/bin/python analysis/main_study/transfer_study.py {folder.relative_to(ROOT) if folder.is_relative_to(ROOT) else folder} --watch {jobs[0]["id"]}', '```', '']
    (folder / 'RESULTS.md').write_text('\n'.join(lines), encoding='utf-8')
    write(folder / 'results.json', [{'id': j['id'], 'source': j['source'], 'target': j['target'],
                                  'own_circuit': j['own_circuit'], 'metrics': j['metrics']} for j in jobs])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='Separate transfer output folder')
    parser.add_argument('--study', type=Path, help='Completed training study; needed only to prepare a new folder')
    parser.add_argument('--start', action='store_true', help='Run or continue the prepared batch')
    parser.add_argument('--workers', type=int, default=3, choices=(1, 2, 3))
    parser.add_argument('--watch', help='Replay a completed episode ID, e.g. spielberg-s42-full--monza')
    parser.add_argument('--speed', type=float, default=1., help='Replay speed')
    args = parser.parse_args()
    folder = args.folder.resolve()
    try:
        if args.watch:
            jobs = load(folder / 'queue.json')
            if args.watch not in {j['id'] for j in jobs}:
                raise ValueError('Unknown episode ID; inspect queue.json.')
            result_folder = folder / 'episodes' / args.watch
            if not (result_folder / 'result.json').exists():
                raise ValueError('Episode has not finished yet.')
            from replay import load_replay, play
            play(load_replay(result_folder), speed=args.speed)
            return
        if not folder.exists():
            if args.study is None:
                raise ValueError('Supply --study to prepare a new transfer folder.')
            prepare_batch(args.study, folder)
        if not args.start:
            print(json.dumps(load(folder / 'status.json'), indent=2))
            print(f'Start: {sys.executable} {Path(__file__).relative_to(ROOT)} {args.folder} --start --workers {args.workers}')
            return
        with (folder / 'runner.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            manifest = load(folder / 'manifest.json')
            validate_batch(folder, manifest)
            jobs = load(folder / 'queue.json')
            reconcile(folder, jobs)
            for own in (True, False):
                run_phase(folder, manifest, jobs, own, args.workers)
            summarise(folder, manifest, jobs)
            save_progress(folder, jobs, 'complete')
            print(f'Finished. Results: {folder / "RESULTS.md"}', flush=True)
    except KeyboardInterrupt:
        print('Interrupted. Finished episodes are retained; use --start to continue.', file=sys.stderr)
        raise SystemExit(130)
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        parser.exit(1, f'Transfer study: {exc}\n')


if __name__ == '__main__':
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        os.environ[key] = '1'
    main()
