"""Checkpointed serial training for a portable development run."""
import ast
import fcntl
import copyreg
import itertools
from copy import deepcopy
import json
import os
from pathlib import Path
import pickle
import random
import sys
import tempfile
import time
from importlib.metadata import version

import neat
from environment import Environment, load_config
from train import (GenomeEvaluator, BudgetExpired, EvaluationLimitReached, _json,
                   _plot, load_neat_config, provenance, run_genome)


def _restore_counter(*args):
    return itertools.count(*args)


def _counter_state(counter):
    # These NEAT ID counters contain integers. Reading repr does not advance them.
    args = ast.literal_eval('(' + repr(counter)[6:-1] + ',)')
    if not all(type(v) is int for v in args):
        raise TypeError('Only integer ID counters are supported')
    return _restore_counter, args


copyreg.pickle(itertools.count, _counter_state)


def _restore_genome_config(state):
    config = neat.genome.DefaultGenomeConfig.__new__(neat.genome.DefaultGenomeConfig)
    config.__dict__.update(state)
    return config


def _genome_config_state(config):
    # The library's default serializer advances node_indexer. Preserve it without
    # consuming an ID so checkpointing cannot change subsequent evolution.
    return _restore_genome_config, (config.__dict__.copy(),)


copyreg.pickle(neat.genome.DefaultGenomeConfig, _genome_config_state)


def initial_hash(path, seed):
    import hashlib
    previous = random.getstate()
    try:
        random.seed(seed)
        pop = neat.Population(load_neat_config(path))
        return hashlib.sha256(pickle.dumps(list(pop.population.items()))).hexdigest()
    finally:
        random.setstate(previous)


def versions():
    return {'python': f'{sys.version_info.major}.{sys.version_info.minor}',
            **{name: version(name) for name in ('neat-python','numpy','shapely','matplotlib','pygame-ce')}}


class CheckedEvaluator(GenomeEvaluator):
    def __init__(self, *args, fixed=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixed = fixed

    def __call__(self, genomes, cfg):
        genomes = list(genomes)
        if self.fixed:
            expected = {(i,o) for i in cfg.genome_config.input_keys for o in cfg.genome_config.output_keys}
            for _,g in genomes:
                if (set(g.nodes) != set(cfg.genome_config.output_keys)
                        or set(g.connections) != expected or not all(c.enabled for c in g.connections.values())):
                    raise RuntimeError('Fixed architecture changed')
        return super().__call__(genomes, cfg)


def checkpoint(path, state):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            temporary = Path(f.name)
            pickle.dump(state,f,protocol=pickle.HIGHEST_PROTOCOL)
            f.flush();os.fsync(f.fileno())
        os.replace(temporary,path)
    finally:
        if temporary: temporary.unlink(missing_ok=True)


def run(config_path, neat_path, output, *, fixed=False, resume=False, segment_generations=None):
    output = Path(output).resolve()
    old_rng = random.getstate()
    existed = output.exists()
    output.parent.mkdir(parents=True,exist_ok=True)
    with (output.parent/('.'+output.name+'.lock')).open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('This run is already active')
        try:
            return _run(config_path,neat_path,output,fixed,resume,segment_generations)
        except BaseException as exc:
            if (not existed or resume) and output.exists():
                _json(output/'status.json',{'phase':'failed','error_type':type(exc).__name__,'error':str(exc)})
            raise
        finally:
            random.setstate(old_rng)
            fcntl.flock(lock,fcntl.LOCK_UN)


def _run(config_path, neat_path, output, fixed, resume, segment_generations):
    identity=provenance()['source_sha256']
    if resume:
        # Trusted local checkpoints only: pickle can execute code.
        with (output/'checkpoint.pkl').open('rb') as f: saved = pickle.load(f)
        if saved['source_sha256'] != identity:
            raise ValueError('Resume requires the same runtime source files. Transfer the complete original package.')
        if saved['versions'] != versions():
            raise ValueError('Resume requires the same Python major/minor and package versions. Recreate the saved environment first.')
        pop,evaluator = saved['population'],saved['evaluator']
        config=evaluator.config
        previous=load_config(output/'progress.json')
        elapsed=max(saved['elapsed'],previous['training_wall_seconds'])
        random.setstate(saved['rng'])
        # Preserve records of a partial attempt before rolling back to the complete checkpoint.
        archive=output/f"attempt-{time.time_ns()}";archive.mkdir()
        for name in ('evaluations.json','generation_metrics.json','species_history.json','status.json','progress.json','summary.json','champion.pkl','champion_episode.json'):
            path=output/name
            if path.exists(): (archive/name).write_bytes(path.read_bytes())
        evaluator.output_dir=output
        evaluator.species_set=pop.species
        _json(archive/'resume_machine.json',provenance())
    else:
        config=Environment(load_config(config_path)).config
        Environment(config).reset()
        cfg=load_neat_config(neat_path)
        output.mkdir(parents=True,exist_ok=False)
        _json(output/'config.json',config)
        (output/'neat.cfg').write_text(Path(neat_path).read_text())
        _json(output/'versions.json',versions())
        _json(output/'provenance.json',provenance())
        random.seed(config['seed'])
        pop=neat.Population(cfg)
        evaluator=CheckedEvaluator(config,output_dir=output,fixed=fixed,
                                   max_evaluations=config['training']['max_evaluations'])
        evaluator.species_set=pop.species
        elapsed=0.0
    budget=config['training']['wall_clock_budget_s']
    target=config['training']['generations']
    started=time.monotonic()
    start_gen=pop.generation
    def save():
        used=elapsed+time.monotonic()-started
        checkpoint(output/'checkpoint.pkl',{'population':pop,'evaluator':evaluator,
                   'rng':random.getstate(),'elapsed':used,'versions':versions(),'source_sha256':identity})
        _json(output/'progress.json',{'next_generation':pop.generation,
              'training_wall_seconds':used,'evaluated_genomes':len(evaluator.evaluations)})
    if not resume: save()
    evaluator.deadline=started+max(0,budget-elapsed)
    reason='generation_limit'
    _json(output/'status.json',{'phase':'training','pid':os.getpid(),'resume':resume})
    try:
        while pop.generation<target:
            if elapsed+time.monotonic()-started>=budget:
                raise BudgetExpired
            pop.run(evaluator,1)
            save() # Population, reproduction/innovation state and RNG are all preserved.
            if segment_generations is not None and pop.generation-start_gen>=segment_generations:
                reason='paused_checkpoint';break
    except BudgetExpired: reason='wall_clock_budget'
    except EvaluationLimitReached: reason='evaluation_limit'
    except KeyboardInterrupt: reason='manual_stop'
    used=elapsed+time.monotonic()-started
    _json(output/'progress.json',{'next_generation':pop.generation,'training_wall_seconds':used,
          'evaluated_genomes':len(evaluator.evaluations)})
    for name,rows in [('evaluations',evaluator.evaluations),('generation_metrics',evaluator.generations),('species_history',evaluator.species_history)]:
        _json(output/(name+'.json'),rows)
    _json(output/'status.json',{'phase':'finalising','stop_reason':reason})
    summary={'stop_reason':reason,'training_wall_seconds':used,'seed':config['seed'],
             'evaluated_genomes':len(evaluator.evaluations),
             'completed_generations':sum(g['complete'] for g in evaluator.generations),'champion':None}
    if evaluator.champion is not None:
        checkpoint(output/'champion.pkl',evaluator.champion)
        episode=run_genome(evaluator.champion,pop.config,config,record=True)
        if episode['metrics']!=evaluator.champion_metrics:
            raise RuntimeError('Champion reload check failed')
        episode.update(config=config,genome_id=evaluator.champion.key)
        _json(output/'champion_episode.json',episode)
        summary['champion']={**episode['metrics'],'genome_id':evaluator.champion.key,'reload_verified':True}
    if evaluator.generations: _plot(evaluator.generations,output/'population.png',evaluator.species_history)
    _json(output/'summary.json',summary)
    _json(output/'status.json',{'phase':'complete','stop_reason':reason})
    return summary
