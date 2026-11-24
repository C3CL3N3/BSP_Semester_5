"""Prepare and run a frozen, seed-matched two-condition development experiment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import pickle
import random
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from environment import Environment, load_config
from train import GenomeEvaluator, _json, load_neat_config, train
import neat


def initial_hash(path, seed):
    state = random.getstate()
    try:
        random.seed(seed)
        cfg = load_neat_config(path)
        pop = neat.Population(cfg)
        # Species grouping is intentionally excluded; the numerical genomes must match.
        return hashlib.sha256(pickle.dumps(list(pop.population.items()))).hexdigest()
    finally:
        random.setstate(state)


class TimedEvaluator(GenomeEvaluator):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.timings = []

    def __call__(self, genomes, config):
        start = time.monotonic()
        before = len(self.evaluations)
        generation = len(self.generations)
        try:
            return super().__call__(genomes, config)
        finally:
            self.timings.append({'generation': generation,
                                 'finished_evaluations': len(self.evaluations)-before,
                                 'wall_seconds': time.monotonic()-start})
            _json(self.output_dir/'generation_timing.json', self.timings)


def worker(folder, condition):
    import train as training
    training.GenomeEvaluator = TimedEvaluator
    train(load_config(folder/'configs'/f'{condition}.json'),
          folder/'configs'/f'{condition}.cfg', folder/'runs'/condition)


def prepare(output, track_path, seed=143):
    output.mkdir(parents=True, exist_ok=False)
    (output/'configs').mkdir()
    (output/'assets').mkdir()
    shutil.copy2(track_path, output/'assets/spielberg.json')
    source = ROOT/'outputs/experiments/f1tenth-spielberg-champion28-20261113-162923/upstream'
    for name in ('LICENSE', 'revision.txt'):
        shutil.copy2(source/name, output/'assets'/name)
    config = load_config()
    config['seed'] = seed
    config['track'] = {'shape': 'file', 'path': str((output/'assets/spielberg.json').resolve()),
                       'boundary_contact_allowed': True}
    config['simulation'].update(target_laps=3, max_episode_s=2400.0)
    config['training'].update(generations=50, max_evaluations=2500,
                             wall_clock_budget_s=259200.0,
                             render_every_generations=10, render_mode='png')
    base_text = (ROOT/'neat.cfg').read_text()
    hashes = {}
    for name, threshold, laps in [('original', 3.0, 3), ('modified', 2.0, 2)]:
        cfg = deepcopy(config)
        cfg['simulation']['target_laps'] = laps
        env = Environment(cfg)
        env.reset()
        _json(output/'configs'/f'{name}.json', cfg)
        path = output/'configs'/f'{name}.cfg'
        path.write_text(base_text.replace('compatibility_threshold = 3.0',
                                         f'compatibility_threshold = {threshold}'))
        hashes[name] = initial_hash(path, seed)
    if len(set(hashes.values())) != 1:
        raise RuntimeError('Initial numerical genomes differ')
    # Preserve code, tests and tracked settings; exclude ignored outputs and machine files.
    paths = subprocess.check_output(['git', '-C', str(ROOT), 'ls-files', '--cached',
                                     '--others', '--exclude-standard', '-z']).decode().split('\0')
    for relative in filter(None, paths):
        src = ROOT/relative
        if src.is_file():
            dst = output/'source'/relative
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    _json(output/'manifest.json', {'seed': seed, 'role': 'development', 'generations': 50,
          'population': 50, 'evaluations_per_condition': 2500,
          'training_budget_seconds_per_condition': 259200,
          'conditions': {'original': {'threshold': 3.0, 'laps': 3},
                         'modified': {'threshold': 2.0, 'laps': 2}},
          'initial_population_hashes': hashes,
          'track_sha256': hashlib.sha256((output/'assets/spielberg.json').read_bytes()).hexdigest(),
          'comparison_limit': 'Combined intervention, one paired seed; not an isolated threshold or lap effect.'})
    _json(output/'status.json', {'phase': 'prepared'})
    return output


def launch(output):
    script = output/'source/experiments/threshold_laps/run.py'
    env = os.environ.copy()
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        env[name] = '1'
    def execute(condition):
        with (output/f'{condition}.log').open('xb') as log:
            subprocess.run([sys.executable, '-u', str(script), '--worker', condition,
                            '--experiment', str(output)], env=env, cwd=output/'source',
                           stdout=log, stderr=subprocess.STDOUT, check=True)
    _json(output/'status.json', {'phase': 'training', 'pid': os.getpid()})
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(execute, name) for name in ('original', 'modified')]
            for future in futures:
                future.result()
        subprocess.run([sys.executable, str(script.with_name('compare.py')), str(output)],
                       env=env, cwd=output/'source', check=True)
        _json(output/'status.json', {'phase': 'complete', 'report': 'comparison/REPORT.md'})
    except BaseException as exc:
        _json(output/'status.json', {'phase': 'failed', 'error': str(exc)})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--worker', choices=('original', 'modified'))
    parser.add_argument('--experiment', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.experiment.resolve(), args.worker)
        return
    if args.experiment:
        folder = args.experiment.resolve()
        if load_config(folder/'status.json')['phase'] != 'prepared':
            raise ValueError('Only a newly prepared experiment can be launched')
    else:
        folder = ROOT/'outputs/experiments'/datetime.now(timezone.utc).strftime('threshold-laps-50gen-%Y%m%d-%H%M%S-%fZ')
        # Match the earlier Spielberg pilot's 12 m road, not the technical development config.
        track = ROOT/'outputs/experiments/three-circuit-study-20261119-153149/tracks/spielberg.json'
        folder = prepare(folder, track)
    print('Experiment:', folder, flush=True)
    if not args.prepare_only:
        launch(folder)


if __name__ == '__main__':
    main()
