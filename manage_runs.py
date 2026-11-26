"""Prepare a frozen queue, then keep up to three independent training jobs active.

Plan only: python manage_runs.py --plan
Start:     python manage_runs.py --start outputs/study-...
Finished jobs are retained. Stopped/failed jobs require inspection, not automatic retraining.
"""
import argparse
from datetime import datetime,timezone
import fcntl
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import pickle
import random
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from environment import Environment,load_config
from train import GenomeEvaluator,_json,load_neat_config,train
import neat

THREAD_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')


def runtime_versions():
    return {'python':sys.version.split()[0],**{key:version(key) for key in ('neat-python','numpy','shapely','matplotlib','pygame-ce')}}


def initial_hash(path,seed):
    previous=random.getstate()
    try:
        random.seed(seed)
        pop=neat.Population(load_neat_config(path))
        return hashlib.sha256(pickle.dumps(list(pop.population.items()))).hexdigest()
    finally:random.setstate(previous)


class RecordedEvaluator(GenomeEvaluator):
    fixed=False
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.timings=[]
    def __call__(self,genomes,cfg):
        genomes=list(genomes)
        if self.fixed:
            expected={(i,o) for i in cfg.genome_config.input_keys for o in cfg.genome_config.output_keys}
            if any(set(g.nodes)!=set(cfg.genome_config.output_keys) or set(g.connections)!=expected or not all(c.enabled for c in g.connections.values()) for _,g in genomes):
                raise RuntimeError('Fixed architecture changed')
        started=time.monotonic();first=len(self.evaluations);generation=len(self.generations)
        try:return super().__call__(genomes,cfg)
        finally:
            self.timings.append({'generation':generation,'evaluated':len(self.evaluations)-first,'wall_seconds':time.monotonic()-started})
            _json(self.output_dir/'generation_timing.json',self.timings)


def prepare(folder,tracks,seeds,population=50,generations=350,hours=72,include_fixed=True):
    if len(set(tracks))!=len(tracks) or len(set(seeds))!=len(seeds):raise ValueError('Tracks and seeds must be distinct')
    if include_fixed and 'spielberg' not in tracks:raise ValueError('Include Spielberg for the fixed comparison, or use --full-only')
    if population<2 or generations<1 or not math.isfinite(hours) or hours<=0 or any(s<0 for s in seeds):raise ValueError('Invalid limits or seed')
    # Validate all settings before creating the batch folder.
    configs={}
    for track in tracks:
        config=load_config()
        config['track']={'shape':'file','path':str(ROOT/'tracks'/f'{track}.json'),
                         'width_m':12.,'checkpoint_spacing_m':25.,'boundary_contact_allowed':True}
        env=Environment(config);env.reset();config=env.config
        config['simulation'].update(target_laps=3,max_episode_s=math.ceil((2*3*env.track.length/12)/60)*60)
        config['training'].update(generations=generations,max_evaluations=population*generations,
                                 wall_clock_budget_s=hours*3600,render_every_generations=25,render_mode='png')
        configs[track]=config
    folder.mkdir(parents=True,exist_ok=False)
    (folder/'configs').mkdir();source=folder/'source';source.mkdir()
    for name in ['manage_runs.py','train.py','environment.py','track.py','population_stats.py','baseline.py','replay.py','replay_effects.py','neat.cfg','config.json']:
        shutil.copy2(ROOT/name,source/name)
    for name in ['physics','analysis']:
        shutil.copytree(ROOT/name,source/name,ignore=shutil.ignore_patterns('__pycache__','reports','*.pyc'))
    shutil.copy2(ROOT/'tracks/sources/f1tenth/LICENSE',folder/'F1TENTH_LICENSE')
    text=(ROOT/'neat.cfg').read_text()
    text=re.sub(r'(?m)^pop_size\s*=.*$',f'pop_size = {population}',text)
    text=re.sub(r'(?m)^compatibility_threshold\s*=.*$','compatibility_threshold = 2.0',text)
    jobs=[];hashes={}
    pairs=[(track,seed,'full') for track in tracks for seed in seeds]
    if include_fixed:pairs.extend(('spielberg',seed,'fixed') for seed in seeds)
    for track,seed,algorithm in pairs:
        name=f'{track}-s{seed}-{algorithm}';config=json.loads(json.dumps(configs[track]));config['seed']=seed
        _json(folder/'configs'/f'{name}.json',config)
        nt=text
        if algorithm=='fixed':
            for key in ['node_add_prob','node_delete_prob','conn_add_prob','conn_delete_prob','enabled_mutate_rate','enabled_rate_to_true_add','enabled_rate_to_false_add']:
                nt=re.sub(r'(?m)^'+key+r'\s*=.*$',key+' = 0.0',nt)
        path=folder/'configs'/f'{name}.cfg';path.write_text(nt)
        fingerprint=initial_hash(path,seed)
        if seed in hashes and hashes[seed]!=fingerprint:raise RuntimeError('Starting populations differ')
        hashes[seed]=fingerprint
        jobs.append({'id':name,'track':track,'seed':seed,'algorithm':algorithm,
                     'config':f'configs/{name}.json','neat_config':f'configs/{name}.cfg',
                     'output':f'runs/{name}','log':f'{name}.log','state':'pending'})
    files={str(p.relative_to(folder)):hashlib.sha256(p.read_bytes()).hexdigest()
           for base in [source,folder/'configs'] for p in base.rglob('*') if p.is_file()}
    _json(folder/'manifest.json',{'created_utc':datetime.now(timezone.utc).isoformat(),
          'population':population,'generations':generations,'evaluations_per_run':population*generations,
          'hours_per_run':hours,'laps':3,'threshold':2.,'tracks':tracks,'seeds':seeds,
          'initial_population_hashes':hashes,'versions':runtime_versions(),'frozen_files_sha256':files,
          'order':'Full NEAT: circuit first, then seeds; fixed Spielberg comparison last.',
          'limits':'Queue restart is not full-population resume. Failed/interrupted runs are retained and block restart.'})
    _json(folder/'queue.json',jobs);_json(folder/'status.json',{'phase':'prepared'})
    return folder


def schedule(folder,jobs,workers,command):
    """Work-conserving scheduler; no circuit or seed-wave barrier."""
    env=os.environ.copy()
    for key in THREAD_KEYS:env[key]='1'
    pending=[j for j in jobs if j['state']=='pending'];active={};handles={}
    def persist():_json(folder/'queue.json',jobs)
    try:
        while pending or active:
            while pending and len(active)<workers:
                job=pending.pop(0)
                handle=(folder/job['log']).open('xb');handles[job['id']]=handle
                process=subprocess.Popen(command(job),cwd=folder/'source',env=env,
                        stdout=handle,stderr=subprocess.STDOUT)
                active[job['id']]=(process,job);job.update(state='running',pid=process.pid)
                persist();print('Started:',job['id'],flush=True)
            finished=[key for key,(p,_) in active.items() if p.poll() is not None]
            failed=False
            for key in finished:
                process,job=active.pop(key);handles.pop(key).close()
                path=folder/job['output'];summary=path/'summary.json';status=path/'status.json'
                valid=(process.returncode==0 and summary.exists() and status.exists()
                       and load_config(status).get('phase')=='complete')
                s=load_config(summary) if summary.exists() else {}
                reason=s.get('stop_reason')
                valid=valid and reason in ('generation_limit','wall_clock_budget','evaluation_limit')
                job.update(state=('completed' if reason!='wall_clock_budget' else 'capped') if valid else 'failed',
                           returncode=process.returncode,evaluations=s.get('evaluated_genomes'),stop_reason=reason)
                failed=failed or not valid
                persist();print('Finished:',job['id'],job['state'],flush=True)
            if failed:raise RuntimeError('A run failed; no new jobs will be launched. Inspect its log.')
            if active:time.sleep(.2)
    finally:
        # On interruption/failure request graceful finalisation of already-running jobs.
        for process,job in active.values():
            if process.poll() is None:process.send_signal(signal.SIGINT)
        for key,(process,job) in active.items():
            try:process.wait(timeout=180)
            except subprocess.TimeoutExpired:process.terminate();process.wait(timeout=15)
            job.update(state='interrupted',returncode=process.returncode)
            handles[key].close()
        persist()


def start(folder,workers):
    with (folder/'manager.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('A manager is already active for this batch')
        manifest=load_config(folder/'manifest.json')
        if manifest['versions']!=runtime_versions():raise RuntimeError('Python/package versions differ from the prepared batch')
        for name,digest in manifest['frozen_files_sha256'].items():
            if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=digest:raise RuntimeError(f'Frozen file changed: {name}')
        jobs=load_config(folder/'queue.json')
        for job in jobs:
            if job['state'] in ('running','failed','interrupted'):raise RuntimeError(f"Inspect existing run before restarting queue: {job['id']}")
            path=folder/job['output']
            if job['state'] in ('completed','capped'):
                if not (path/'summary.json').exists() or load_config(path/'status.json').get('phase')!='complete':raise RuntimeError(f"Invalid completed run: {job['id']}")
            elif path.exists() or (folder/job['log']).exists():raise FileExistsError(f"Existing artifacts retained: {job['id']}")
        def command(job):
            return [sys.executable,'-u',str(folder/'source/manage_runs.py'),'--worker',job['id'],'--batch',str(folder)]
        _json(folder/'status.json',{'phase':'running','workers':workers,'pid':os.getpid()})
        print('Batch:',folder,flush=True)
        try:
            schedule(folder,jobs,workers,command)
            _json(folder/'status.json',{'phase':'complete','runs':len(jobs)})
        except BaseException as exc:
            _json(folder/'status.json',{'phase':'stopped','error':str(exc)});raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--plan',action='store_true')
    modes.add_argument('--start',type=Path)
    modes.add_argument('--worker')
    parser.add_argument('--batch',type=Path)
    parser.add_argument('--workers',type=int,choices=(1,2,3),default=3)
    parser.add_argument('--tracks',nargs='+',choices=('spielberg','monza','budapest'),default=['spielberg','monza','budapest'])
    parser.add_argument('--seeds',type=int,nargs='+',default=[42,43,44,45,46])
    parser.add_argument('--population',type=int,default=50)
    parser.add_argument('--generations',type=int,default=350)
    parser.add_argument('--hours',type=float,default=72)
    parser.add_argument('--full-only',action='store_true')
    args=parser.parse_args()
    if args.worker:
        job=next(j for j in load_config(args.batch/'queue.json') if j['id']==args.worker)
        import train as training
        RecordedEvaluator.fixed=job['algorithm']=='fixed'
        training.GenomeEvaluator=RecordedEvaluator
        train(load_config(args.batch/job['config']),args.batch/job['neat_config'],args.batch/job['output'])
    elif args.start:start(args.start.resolve(),args.workers)
    else:
        path=ROOT/'outputs'/datetime.now(timezone.utc).strftime('study-%Y%m%d-%H%M%S-%fZ')
        prepare(path,args.tracks,args.seeds,args.population,args.generations,args.hours,not args.full_only)
        for job in load_config(path/'queue.json'):print(job['id'])
        print(f'Prepared {path}\nNo training started.\nStart: {sys.executable} manage_runs.py --start {path} --workers 3')


if __name__=='__main__':main()
