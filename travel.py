"""Portable CPU benchmark and explicit, resumable development training."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import pickle
import platform
import re
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
# Set before importing numerical libraries, including in spawned benchmark children.
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'


def bench_worker(config, genome_path, cfg_path, seconds, ready, start):
    import neat
    from environment import Environment
    from train import load_neat_config,network_action
    with open(genome_path,'rb') as f:g=pickle.load(f)
    net=neat.nn.FeedForwardNetwork.create(g,load_neat_config(cfg_path))
    env=Environment(config);obs=env.reset()
    for _ in range(100):
        obs,_,_=env.step(network_action(net.activate(obs)))
        if env.done:obs=env.reset()
    Path(ready).write_text(str(os.getpid()))
    while not Path(start).exists():time.sleep(.01)
    began=time.monotonic();steps=decisions=episodes=0
    while time.monotonic()-began<seconds:
        previous=env.physics_steps
        obs,_,_=env.step(network_action(net.activate(obs)))
        steps+=env.physics_steps-previous;decisions+=1
        if env.done:episodes+=1;obs=env.reset()
    return {'pid':os.getpid(),'wall_seconds':time.monotonic()-began,
            'physics_steps':steps,'decisions':decisions,'episodes':episodes}


def hardware():
    result={'platform':platform.platform(),'logical_cpus':os.cpu_count(),'processor':platform.processor()}
    if sys.platform=='darwin':
        for key,label in [('machdep.cpu.brand_string','processor'),('hw.physicalcpu','physical_cores'),('hw.memsize','memory_bytes')]:
            try:result[label]=subprocess.check_output(['sysctl','-n',key],stderr=subprocess.DEVNULL,text=True).strip()
            except (OSError,subprocess.CalledProcessError):pass
    elif Path('/proc/cpuinfo').exists():
        blocks=Path('/proc/cpuinfo').read_text().strip().split('\n\n')
        parsed=[dict(line.split(':',1) for line in b.splitlines() if ':' in line) for b in blocks]
        parsed=[{k.strip():v.strip() for k,v in b.items()} for b in parsed]
        if parsed:result['processor']=parsed[0].get('model name',result['processor'])
        pairs={(b.get('physical id'),b.get('core id')) for b in parsed if 'physical id' in b and 'core id' in b}
        if pairs:result['physical_cores']=len(pairs)
        try:result['memory_bytes']=os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES')
        except (OSError,ValueError):pass
    return result


def benchmark(args):
    from environment import load_config
    from train import _json,provenance
    output=ROOT/'outputs'/datetime.now(timezone.utc).strftime('benchmark-%Y%m%d-%H%M%S-%fZ')
    output.mkdir(parents=True)
    config=load_config(ROOT/'benchmark_assets/config.json')
    config['simulation']['max_episode_s']=180.
    config['training']['render_every_generations']=0
    records=[]
    for workers in args.workers:
        trial=output/f'workers-{workers}';trial.mkdir()
        processes=[];handles=[]
        try:
            for index in range(workers):
                handle=(trial/f'{index}.stderr.log').open('xb');handles.append(handle)
                command=[sys.executable,'-u',str(ROOT/'travel.py'),'bench-worker',
                         '--folder',str(trial),'--index',str(index),'--seconds',str(args.seconds)]
                processes.append(subprocess.Popen(command,stdin=subprocess.DEVNULL,
                                                  stdout=subprocess.DEVNULL,stderr=handle))
            timeout=time.monotonic()+180
            while not all((trial/f'{i}.ready').exists() for i in range(workers)):
                if any(p.poll() is not None for p in processes) or time.monotonic()>timeout:
                    raise RuntimeError(f'Benchmark worker failed during startup; inspect {trial}')
                time.sleep(.05)
            began=time.monotonic();(trial/'start').touch()
            for process in processes:process.wait(timeout=args.seconds+180)
            wall=time.monotonic()-began
            if any(p.returncode for p in processes):raise RuntimeError(f'Benchmark worker failed: {trial}')
            data=[json.loads((trial/f'{i}.result.json').read_text()) for i in range(workers)]
        finally:
            for process in processes:
                if process.poll() is None:process.terminate();process.wait(timeout=10)
            for handle in handles:handle.close()
        total=sum(r['physics_steps'] for r in data)
        record={'workers':workers,'wall_seconds':wall,'physics_steps_per_second':total/wall,
                'simulated_seconds_per_wall_second':total*config['simulation']['physics_dt_s']/wall,
                'per_worker':data}
        records.append(record);_json(output/'results.json',{'machine':provenance(),'hardware':hardware(),'measurements':records})
        print(json.dumps(record),flush=True)
    best=max(records,key=lambda r:r['physics_steps_per_second'])
    # Prefer the lowest worker count within 5% of the best measured throughput.
    recommended=min(r['workers'] for r in records if r['physics_steps_per_second']>=.95*best['physics_steps_per_second'])
    text=f"Recommended tested worker count: {recommended}\nMeasured with a frozen successful controller, not random early failures.\nStartup/warm-up excluded. No plotting or trajectory recording. This measures physics throughput, not convergence or full study completion time.\n"
    (output/'README.txt').write_text(text)
    _json(output/'results.json',{'machine':provenance(),'hardware':hardware(),'measurements':records,'recommended_workers':recommended})
    _json(ROOT/'outputs/benchmark_latest.json',{'folder':str(output),'recommended_workers':recommended})
    print(text);print('Benchmark output:',output)


def pair(args):
    from copy import deepcopy
    from environment import load_config
    from train import _json
    from portable_training import initial_hash
    output=ROOT/'outputs'/datetime.now(timezone.utc).strftime('development-pair-%Y%m%d-%H%M%S-%fZ')
    (output/'configs').mkdir(parents=True)
    config=load_config(ROOT/'configs'/f'travel-{args.track}.json')
    config['seed']=args.seed
    config['simulation']['target_laps']=args.laps
    # Retain the same 2400 s cap to avoid silently changing a second task variable.
    config['training'].update(generations=args.generations,max_evaluations=args.population*args.generations,
                              wall_clock_budget_s=args.hours*3600,render_every_generations=25)
    text=(ROOT/'neat.cfg').read_text()
    text=re.sub(r'(?m)^pop_size\s*=.*$',f'pop_size = {args.population}',text)
    text=re.sub(r'(?m)^compatibility_threshold\s*=.*$',f'compatibility_threshold = {args.threshold}',text)
    hashes={}
    for name in ('full','fixed'):
        _json(output/'configs'/f'{name}.json',config)
        cfg=text
        if name=='fixed':
            for key in ('node_add_prob','node_delete_prob','conn_add_prob','conn_delete_prob',
                        'enabled_mutate_rate','enabled_rate_to_true_add','enabled_rate_to_false_add'):
                cfg=re.sub(r'(?m)^'+key+r'\s*=.*$',key+' = 0.0',cfg)
        path=output/'configs'/f'{name}.cfg';path.write_text(cfg)
        hashes[name]=initial_hash(path,args.seed)
    if len(set(hashes.values()))!=1:raise RuntimeError('Initial populations differ')
    _json(output/'manifest.json',{'role':'development_not_frozen_main_study','arguments':vars(args),
          'initial_population_hashes':hashes,'checkpoint':'Each completed generation; interruptions roll back to that boundary.'})
    print('Pair output:',output,flush=True)
    def execute(name):
        cmd=[sys.executable,'-u',str(ROOT/'travel.py'),'worker','--config',str(output/'configs'/f'{name}.json'),
             '--neat-config',str(output/'configs'/f'{name}.cfg'),'--output',str(output/'runs'/name)]
        if name=='fixed':cmd.append('--fixed')
        with (output/f'{name}.log').open('xb') as log:
            subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(execute,['full','fixed']))
    print('Pair finished:',output)


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('benchmark');p.add_argument('--workers',type=int,nargs='+',default=[1,2,3]);p.add_argument('--seconds',type=float,default=60)
    p=sub.add_parser('bench-worker');p.add_argument('--folder',type=Path);p.add_argument('--index',type=int);p.add_argument('--seconds',type=float)
    p=sub.add_parser('pair')
    p.add_argument('--workers',type=int,choices=(1,2),default=2)
    p.add_argument('--track',choices=('spielberg','monza','budapest'),default='spielberg')
    p.add_argument('--seed',type=int,default=42);p.add_argument('--population',type=int,default=50)
    p.add_argument('--generations',type=int,default=350);p.add_argument('--threshold',type=float,default=2.)
    p.add_argument('--laps',type=int,choices=(2,3),default=2);p.add_argument('--hours',type=float,default=72)
    p=sub.add_parser('resume');p.add_argument('run',type=Path)
    p=sub.add_parser('worker');p.add_argument('--config',type=Path);p.add_argument('--neat-config',type=Path);p.add_argument('--output',type=Path);p.add_argument('--fixed',action='store_true')
    args=parser.parse_args()
    if args.mode=='benchmark':
        if args.seconds<=0 or any(n<1 for n in args.workers):parser.error('Positive duration and worker counts required')
        benchmark(args)
    elif args.mode=='bench-worker':
        from environment import load_config
        config=load_config(ROOT/'benchmark_assets/config.json');config['simulation']['max_episode_s']=180.
        result=bench_worker(config,str(ROOT/'benchmark_assets/champion.pkl'),str(ROOT/'benchmark_assets/neat.cfg'),args.seconds,args.folder/f'{args.index}.ready',args.folder/'start')
        (args.folder/f'{args.index}.result.json').write_text(json.dumps(result))
    elif args.mode=='pair':
        if min(args.population,args.generations,args.hours,args.threshold)<=0:parser.error('Positive settings required')
        pair(args)
    else:
        from portable_training import run
        if args.mode=='resume':run(None,None,args.run,resume=True)
        else:run(args.config,args.neat_config,args.output,fixed=args.fixed)


if __name__=='__main__':main()
