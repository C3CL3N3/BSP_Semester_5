"""Compare mutations of known successful parents under two NEAT profiles.

This isolates mutation. It is not a new training run, a crossover experiment,
or proof of a long-run population advantage. Code and inputs are saved with results.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import multiprocessing
import os
from pathlib import Path
import pickle
import platform
import random
import shlex
import shutil
import statistics as st
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from neat.innovation import InnovationTracker
from analysis.study import write_csv
from environment import load_config
from train import load_neat_config, run_genome, _json


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def load_parent(source):
    with (source / 'champion.pkl').open('rb') as handle:
        return pickle.load(handle)


def mutate_parent(parent, config, seed):
    """Independent, seeded parent copies exclude selection and extra elitism.

    A fresh innovation tracker starts beyond this saved genome's existing genes.
    No evolving population is being restored or resumed by this diagnostic.
    """
    previous = random.getstate()
    try:
        random.seed(seed)
        config.genome_config.innovation_tracker = InnovationTracker(max(c.innovation for c in parent.connections.values()))
        child = deepcopy(parent)
        child.key = 1000000 + seed
        child.fitness = None
        child.mutate(config.genome_config)
        return child
    finally:
        random.setstate(previous)


def verify_parent(source):
    parent = load_parent(source)
    metrics = run_genome(parent, load_neat_config(source / 'neat.cfg'), load_config(source / 'config.json'))['metrics']
    champion = read(source / 'summary.json')['champion']
    expected = {k: v for k, v in champion.items() if k not in ('genome_id', 'hidden_nodes', 'enabled_connections', 'reload_verified')}
    return {'parent': source.name, 'exact_reproduction': metrics == expected, 'metrics': metrics}


def evaluate(job):
    source, profile, config_path, seed = job
    parent = load_parent(source)
    cfg = load_neat_config(config_path)
    child = mutate_parent(parent, cfg, seed)
    started = time.monotonic()
    metrics = run_genome(child, cfg, load_config(source / 'config.json'))['metrics']
    shared = parent.connections.keys() & child.connections.keys()
    return {'parent': source.name, 'parent_genome_id': parent.key, 'profile': profile, 'mutation_seed': seed,
            'changed_shared_weights': sum(parent.connections[k].weight != child.connections[k].weight for k in shared),
            'new_connections': len(child.connections.keys() - parent.connections.keys()),
            'deleted_connections': len(parent.connections.keys() - child.connections.keys()),
            'parent_distance': child.distance(parent, cfg.genome_config),
            'wall_seconds': time.monotonic() - started, **metrics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42, 43, 45])
    parser.add_argument('--offspring', type=int, default=8, help='Mutations per successful parent and profile')
    parser.add_argument('--workers', type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    if args.offspring < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error('Use a positive offspring count and distinct source seeds.')
    study, output = args.study.resolve(), args.output.resolve()
    if output == study or study in output.parents:
        parser.error('Keep diagnostic outputs outside the original study.')
    frozen = read(study / 'manifest.json')
    # Check the physics/geometry implementation, without requiring the training
    # recorder to be byte-identical after adding offspring instrumentation.
    for path in ('environment.py', 'track.py', 'physics/__init__.py', 'physics/vehicle.py', 'physics/slip_dynamics.py'):
        if sha(ROOT / path) != frozen['frozen_files_sha256'][f'source/{path}']:
            raise ValueError(f'Simulation source changed: {path}')
    parents = [study / 'runs' / f'spielberg-s{seed}-full' for seed in args.seeds]
    for source in parents:
        if sha(source / 'neat.cfg') != sha(ROOT / 'configs/neat_reference.cfg'):
            raise ValueError('Reference profile differs from the original study.')
    output.mkdir(parents=True, exist_ok=False)
    _json(output / 'status.json', {'phase': 'parent_checks'})
    for name, source in [('reference.cfg', ROOT / 'configs/neat_reference.cfg'), ('conservative.cfg', ROOT / 'neat.cfg'),
                         ('check_inheritance.py', Path(__file__))]:
        shutil.copy2(source, output / name)
    inputs = [p for source in parents for p in (source / 'config.json', source / 'champion.pkl', source / 'neat.cfg', source / 'summary.json')]
    manifest = {'created_utc': datetime.now(timezone.utc).isoformat(), 'command': shlex.join([sys.executable, *sys.argv]),
                'source_study': str(study), 'parent_seeds': args.seeds, 'offspring_per_profile_parent': args.offspring,
                'versions': {'python': platform.python_version(), **{p: version(p) for p in ('neat-python', 'numpy', 'shapely')}},
                'inputs_sha256': {str(p): sha(p) for p in inputs},
                'code_sha256': {str(p.relative_to(ROOT)): sha(p) for p in
                               [Path(__file__), ROOT / 'train.py', ROOT / 'environment.py', ROOT / 'track.py',
                                *sorted((ROOT / 'physics').glob('*.py'))]},
                'profiles_sha256': {p: sha(output / f'{p}.cfg') for p in ('reference', 'conservative')},
                'scope': 'Independent mutations of successful parent copies; no crossover between distinct parents, selection or multigeneration training.'}
    _json(output / 'manifest.json', manifest)
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context('spawn')) as pool:
        checks = list(pool.map(verify_parent, parents))
        _json(output / 'parent_checks.json', checks)
        if not all(c['exact_reproduction'] for c in checks):
            _json(output / 'status.json', {'phase': 'reconstruction_mismatch'})
            raise RuntimeError('A source champion did not reproduce its original metrics.')
        print(f'{len(checks)} parent reconstructions matched exactly.', flush=True)
        jobs = [(source, profile, output / f'{profile}.cfg', 10000 + parent_seed * 100 + i)
                for source, parent_seed in zip(parents, args.seeds)
                for i in range(args.offspring) for profile in ('reference', 'conservative')]
        _json(output / 'status.json', {'phase': 'evaluating', 'total': len(jobs), 'finished': 0})
        futures = [pool.submit(evaluate, job) for job in jobs]
        rows = []
        for future in as_completed(futures):
            row = future.result()
            rows.append(row)
            # Save terminal records as results arrive, retaining progress on interruption.
            write_csv(output / 'offspring.csv', sorted(rows, key=lambda r: (r['parent'], r['mutation_seed'], r['profile'])))
            _json(output / 'status.json', {'phase': 'evaluating', 'total': len(jobs), 'finished': len(rows)})
            print(f'{len(rows)}/{len(jobs)} {row["parent"]} {row["profile"]}: {row["termination_reason"]}, progress={row["progress_fraction"]:.3f}', flush=True)
    if any(sha(p) != manifest['inputs_sha256'][str(p)] for p in inputs):
        raise RuntimeError('Source records changed during the diagnostic.')
    lines = ['# Offspring inheritance diagnostic', '',
             f'{len(rows)} independently mutated children from {len(parents)} successful Spielberg parents. All source parents reproduced their saved metrics exactly.', '',
             'The same parent genomes and mutation seeds were used for each profile. Mutation settings change random draws, so later random streams need not correspond operation by operation. No extra elites are copied into these success counts.', '',
             '| Parent | Profile | Children completing three laps | Median progress | Median fitness | Median changed shared weights |',
             '| --- | --- | ---: | ---: | ---: | ---: |']
    for source in parents:
        for profile in ('reference', 'conservative'):
            group = [r for r in rows if r['parent'] == source.name and r['profile'] == profile]
            lines.append(f'| {source.name} | {profile} | {sum(r["completed"] for r in group)}/{len(group)} | '
                         f'{st.median(r["progress_fraction"] for r in group):.3f} | {st.median(r["fitness"] for r in group):.3f} | '
                         f'{st.median(r["changed_shared_weights"] for r in group):.1f} |')
    lines += ['', '## Interpretation limits', '',
              'This is a small development diagnostic of mutation damage around already successful controllers. Children of one parent are not independent training-seed repeats. The parent sample is selected for training success.', '',
              'The test does not include crossover between different parents, speciation, selection across generations, discovery from random initial populations or transfer. Improved offspring retention here does not establish a better long-run evolution strategy. Smaller changes may also slow exploration or reduce genetic spread.', '',
              'Fresh paired training runs at shared budgets are the next check. Keep these diagnostic results separate from the completed main study.', '',
              '## Reproduction', '', '```sh', manifest['command'], '```', '',
              'Use a new output directory to repeat. The copied script, two exact config files, source/input hashes, software versions, parent checks and individual offspring table are saved here.']
    (output / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    _json(output / 'status.json', {'phase': 'complete', 'total': len(rows), 'finished': len(rows)})
    print(output / 'REPORT.md', flush=True)


if __name__ == '__main__':
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        os.environ[key] = '1'
    main()
