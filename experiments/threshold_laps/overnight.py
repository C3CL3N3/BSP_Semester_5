"""Complete the threshold/lap comparison and run a fixed-topology control."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.threshold_laps.run import TimedEvaluator, initial_hash
from environment import Environment, load_config
from train import _json, train

CONDITIONS = {
    'threshold2-three-laps': (2.0, 3, False),
    'threshold3-two-laps': (3.0, 2, False),
    'threshold2-two-laps-fixed': (2.0, 2, True),
}


class FixedEvaluator(TimedEvaluator):
    def __call__(self, genomes, config):
        genomes = list(genomes)
        expected = {(i, o) for i in config.genome_config.input_keys
                    for o in config.genome_config.output_keys}
        for _, genome in genomes:
            if (set(genome.nodes) != set(config.genome_config.output_keys)
                    or set(genome.connections) != expected
                    or not all(c.enabled for c in genome.connections.values())):
                raise RuntimeError('Fixed-topology invariant violated')
        return super().__call__(genomes, config)


def worker(folder, name):
    import train as training
    training.GenomeEvaluator = FixedEvaluator if CONDITIONS[name][2] else TimedEvaluator
    train(load_config(folder/'configs'/f'{name}.json'),
          folder/'configs'/f'{name}.cfg', folder/'runs'/name)


def prepare(folder, previous):
    folder.mkdir(parents=True, exist_ok=False)
    (folder/'configs').mkdir()
    shutil.copytree(previous/'assets', folder/'assets')
    # Reuse the exact simulation/evolution implementation from the completed comparison.
    shutil.copytree(previous/'source', folder/'source',
                    ignore=shutil.ignore_patterns('outputs', '__pycache__', '*.pyc'))
    shutil.copy2(__file__, folder/'source/experiments/threshold_laps/overnight.py')
    base = load_config(previous/'configs/original.json')
    text = (previous/'configs/original.cfg').read_text()
    prior = load_config(previous/'manifest.json')
    hashes = {}
    for name, (threshold, laps, fixed) in CONDITIONS.items():
        cfg = deepcopy(base)
        cfg['track']['path'] = str((folder/'assets/spielberg.json').resolve())
        cfg['simulation']['target_laps'] = laps
        cfg['training'].update(generations=50, max_evaluations=2500,
                               wall_clock_budget_s=28800., render_every_generations=10)
        Environment(cfg).reset()
        _json(folder/'configs'/f'{name}.json', cfg)
        neat_text = text.replace('compatibility_threshold = 3.0', f'compatibility_threshold = {threshold}')
        if fixed:
            for key in ('node_add_prob','node_delete_prob','conn_add_prob','conn_delete_prob',
                        'enabled_mutate_rate','enabled_rate_to_true_add','enabled_rate_to_false_add'):
                neat_text, count = re.subn(r'(?m)^'+key+r'\s*=.*$', key+' = 0.0', neat_text)
                if count != 1:
                    raise ValueError(f'Missing or duplicate setting: {key}')
        path = folder/'configs'/f'{name}.cfg'
        path.write_text(neat_text)
        hashes[name] = initial_hash(path, cfg['seed'])
    expected_hash = prior['initial_population_hashes']['original']
    if any(value != expected_hash for value in hashes.values()):
        raise RuntimeError('Starting populations do not match the prior comparison')
    _json(folder/'manifest.json', {'role':'overnight_development','seed':143,'population':50,
          'max_generations':50,'max_evaluations_per_condition':2500,
          'training_budget_seconds_per_condition':28800,'max_concurrent_workers':3,
          'episode_cap_seconds':2400,'conditions':{
              name:{'threshold':t,'laps':laps,'fixed_topology':fixed}
              for name,(t,laps,fixed) in CONDITIONS.items()},
          'initial_population_hashes':hashes,'reference_experiment':str(previous),
          'reference_source':'source/ copied from the completed reference experiment; only the overnight launcher is added',
          'track_sha256':hashlib.sha256((folder/'assets/spielberg.json').read_bytes()).hexdigest(),
          'limit':'One paired seed, development only. Existing runs used two concurrent processes; new runs use three.'})
    _json(folder/'status.json', {'phase':'prepared'})


def report(folder):
    prior = Path(load_config(folder/'manifest.json')['reference_experiment'])
    conditions = [('original',prior/'runs/original'),('modified',prior/'runs/modified')]
    conditions += [(name,folder/'runs'/name) for name in CONDITIONS]
    records = {}
    lines = ['# Overnight development comparison','',
             'All conditions use seed 143 and identical initial numerical genomes. The original four full-NEAT conditions now separate threshold and lap-target changes; the fifth is a fixed direct-topology control. Results remain one-seed development evidence.', '',
             '| Condition | Evaluations | Full generations | Training hours | Species min-max | First one-lap evaluation | Champion mean lap (s) |',
             '| --- | ---: | ---: | ---: | --- | ---: | ---: |']
    for name,path in conditions:
        s=load_config(path/'summary.json');gs=load_config(path/'generation_metrics.json')
        species=load_config(path/'species_history.json');ev=load_config(path/'evaluations.json')
        complete=[g for g in gs if g['complete']]
        counts=[sum(r['generation']==g['generation'] for r in species) for g in complete]
        first=next((i+1 for i,e in enumerate(ev) if e['laps_completed']>=1),None)
        records[name]={'summary':s,'generations':gs,'species':species,'first_one_lap_evaluation':first}
        champion=s['champion'] or {}
        lines.append(f"| {name} | {s['evaluated_genomes']} | {s['completed_generations']} | {s['training_wall_seconds']/3600:.3f} | {min(counts) if counts else None}-{max(counts) if counts else None} | {first} | {champion.get('mean_lap_time')} |")
    shared=set.intersection(*[{g['generation'] for g in d['generations'] if g['complete']} for d in records.values()])
    lines += ['',f'Shared complete generations across all conditions: {len(shared)}. Compare learning at that common budget; do not treat capped runs as full 50-generation results.', '',
              'Threshold comparisons hold the lap target fixed: original versus threshold2-three-laps, and threshold3-two-laps versus modified. Lap comparisons hold threshold fixed: original versus threshold3-two-laps, and threshold2-three-laps versus modified. Compare fixed structure against modified, both at threshold 2 and two laps.', '',
              'Do not compare raw fitness, own-target completion rates or mean lap times across different lap targets as equal-task scores. Initialisation is matched, but later evolutionary random streams diverge. Timings used different concurrency arrangements between prior and overnight runs and cannot isolate simulator cost savings. A repeated-seed study remains necessary.', '',
              'The fixed condition is checked every evaluated generation for exactly zero hidden nodes and all 48 enabled direct input-output connections. Its results test this architecture, not every possible fixed network.', '',
              'Each run includes pairwise genetic distances, species representative distances, generation timing, failures and population summaries. Raw measurements remain in the original run folders. This report does not change the main protocol automatically.']
    output=folder/'analysis';output.mkdir(exist_ok=False)
    _json(output/'results.json',records)
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')
    from analysis.study import study
    study([path for _,path in conditions],output/'standard',max(shared) if shared else None)


def launch(folder):
    env=os.environ.copy()
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
        env[key]='1'
    script=folder/'source/experiments/threshold_laps/overnight.py'
    def execute(name):
        with (folder/f'{name}.log').open('xb') as log:
            subprocess.run([sys.executable,'-u',str(script),'--worker',name,'--experiment',str(folder)],
                           cwd=folder/'source',env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    _json(folder/'status.json',{'phase':'training','pid':os.getpid()})
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures=[pool.submit(execute,name) for name in CONDITIONS]
            for future in as_completed(futures):future.result()
        _json(folder/'status.json',{'phase':'analysing'})
        report(folder)
        _json(folder/'status.json',{'phase':'complete','report':'analysis/REPORT.md'})
    except BaseException as exc:
        _json(folder/'status.json',{'phase':'failed','error':str(exc)})
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',choices=CONDITIONS)
    parser.add_argument('--experiment',type=Path)
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    if args.worker:
        worker(args.experiment.resolve(),args.worker)
        return
    if args.experiment:
        folder=args.experiment.resolve()
        if load_config(folder/'status.json')['phase']!='prepared':
            raise RuntimeError('Only a newly prepared experiment can be started')
    else:
        previous=ROOT/'outputs/experiments/threshold-laps-50gen-20261124-142048-628200Z'
        folder=ROOT/'outputs/experiments'/datetime.now(timezone.utc).strftime('overnight-evolution-%Y%m%d-%H%M%S-%fZ')
        prepare(folder,previous)
    print('Experiment:',folder,flush=True)
    if not args.prepare_only:launch(folder)


if __name__=='__main__':main()
