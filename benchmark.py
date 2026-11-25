"""One-hour, three-lap full-NEAT versus fixed-topology development benchmark."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from environment import Environment,load_config
from train import GenomeEvaluator,_json,load_neat_config,train


class FixedEvaluator(GenomeEvaluator):
    def __call__(self,genomes,cfg):
        genomes=list(genomes)
        expected={(i,o) for i in cfg.genome_config.input_keys for o in cfg.genome_config.output_keys}
        for _,g in genomes:
            if set(g.nodes)!=set(cfg.genome_config.output_keys) or set(g.connections)!=expected or not all(c.enabled for c in g.connections.values()):
                raise RuntimeError('Fixed topology changed')
        return super().__call__(genomes,cfg)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minutes',type=float,default=60)
    parser.add_argument('--worker',choices=('full','fixed'))
    parser.add_argument('--folder',type=Path)
    args=parser.parse_args()
    if not 0<args.minutes<=60:parser.error('Duration must be positive and at most 60 minutes')
    if args.worker:
        import train as training
        if args.worker=='fixed':training.GenomeEvaluator=FixedEvaluator
        train(load_config(args.folder/'configs'/f'{args.worker}.json'),
              args.folder/'configs'/f'{args.worker}.cfg',args.folder/'runs'/args.worker)
        return
    folder=ROOT/'outputs'/datetime.now(timezone.utc).strftime('mac-3lap-benchmark-%Y%m%d-%H%M%S-%fZ')
    (folder/'configs').mkdir(parents=True)
    source=folder/'source';source.mkdir()
    for name in ['benchmark.py','train.py','environment.py','track.py','population_stats.py','baseline.py','replay.py','replay_effects.py','neat.cfg','config.json']:
        shutil.copy2(ROOT/name,source/name)
    for name in ['physics','analysis']:
        shutil.copytree(ROOT/name,source/name,ignore=shutil.ignore_patterns('__pycache__','reports','*.pyc'))
    cfg=load_config()
    cfg['seed']=143
    cfg['track']={'shape':'file','path':str(ROOT/'tracks/spielberg.json'),'boundary_contact_allowed':True}
    cfg['simulation'].update(target_laps=3,max_episode_s=2400.)
    cfg=Environment(cfg).config # Embed geometry so neither worker depends on a moving asset.
    Environment(cfg).reset()
    cfg['training'].update(generations=350,max_evaluations=17500,
                          wall_clock_budget_s=args.minutes*60,render_every_generations=0)
    text=(ROOT/'neat.cfg').read_text().replace('compatibility_threshold = 3.0','compatibility_threshold = 2.0')
    hashes={}
    import hashlib,pickle,neat
    for name in ['full','fixed']:
        _json(folder/'configs'/f'{name}.json',cfg)
        nt=text
        if name=='fixed':
            for key in ['node_add_prob','node_delete_prob','conn_add_prob','conn_delete_prob','enabled_mutate_rate','enabled_rate_to_true_add','enabled_rate_to_false_add']:
                nt=re.sub(r'(?m)^'+key+r'\s*=.*$',key+' = 0.0',nt)
        p=folder/'configs'/f'{name}.cfg';p.write_text(nt)
        random.seed(143);pop=neat.Population(load_neat_config(p))
        hashes[name]=hashlib.sha256(pickle.dumps(list(pop.population.items()))).hexdigest()
    assert hashes['full']==hashes['fixed']
    _json(folder/'manifest.json',{'role':'development','seed':143,'population':50,'threshold':2,
          'target_laps':3,'minutes_per_run':args.minutes,'workers':2,'initial_population_hashes':hashes,
          'limit':'Equal wall-time benchmark; compare learning at shared evaluations. Not an independent seed repeat.'})
    env=os.environ.copy()
    for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:env[key]='1'
    _json(folder/'status.json',{'phase':'training','pid':os.getpid()})
    print(folder,flush=True)
    def execute(name):
        with (folder/f'{name}.log').open('xb') as log:
            subprocess.run([sys.executable,'-u',str(source/'benchmark.py'),'--worker',name,'--folder',str(folder)],
                           env=env,cwd=source,stdout=log,stderr=subprocess.STDOUT,check=True)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(execute,['full','fixed']))
        result={name:load_config(folder/'runs'/name/'summary.json') for name in ['full','fixed']}
        _json(folder/'results.json',result)
        from analysis.study import study
        study([folder/'runs'/name for name in result],folder/'analysis')
        _json(folder/'status.json',{'phase':'complete','results':'results.json','analysis':'analysis/REPORT.md'})
    except BaseException as exc:
        _json(folder/'status.json',{'phase':'failed','error':str(exc)});raise


if __name__=='__main__':main()
