"""Generate the final findings after both runs finish, without changing training."""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
import pickle
import statistics
import sys
import time
from zoneinfo import ZoneInfo

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'train.py').exists())


def read(path):
    return json.loads(path.read_text())


def fmt(value, digits=3):
    return 'n/a' if value is None else f'{value:.{digits}f}'


def behaviour(episode):
    rows = episode['trajectory']
    total = sum(b['elapsed_time']-a['elapsed_time'] for a,b in zip(rows,rows[1:]))
    weighted = {}
    for key in ('throttle','brake'):
        weighted[key] = sum((b['elapsed_time']-a['elapsed_time'])*b['action'][key]
                            for a,b in zip(rows,rows[1:]))/total if total else None
    weighted['maximum_brake'] = max((r['action']['brake'] for r in rows if r['action']), default=None)
    return weighted


def generate(folder, destination):
    if destination.exists():
        raise FileExistsError(f'Report already exists: {destination}')
    # Use the exact runtime modules frozen before training, even if the branch changed.
    sys.path.insert(0, str(folder/'source'))
    from train import run_genome, load_neat_config, _json
    output = folder/'findings'
    output.mkdir(exist_ok=False)
    manifest = read(folder/'manifest.json')
    data = {}
    common_config = read(folder/'runs/original/config.json')
    common_config['simulation']['target_laps'] = 2
    for name in ('original','modified'):
        run = folder/'runs'/name
        data[name] = {key: read(run/file) for key,file in {
            'summary':'summary.json','generations':'generation_metrics.json',
            'species':'species_history.json','evaluations':'evaluations.json',
            'timing':'generation_timing.json'}.items()}
        if (run/'champion.pkl').exists():
            with (run/'champion.pkl').open('rb') as handle:
                genome = pickle.load(handle)
            config = read(run/'config.json')
            for key in ('vehicle','track','observations','fitness'):
                if config[key] != common_config[key]:
                    raise ValueError(f'Cannot use a shared evaluation: {key} differs')
            ep = run_genome(genome, load_neat_config(run/'neat.cfg'), deepcopy(common_config), record=True)
            ep.update(config=common_config,genome_id=genome.key)
            _json(output/f'{name}_common_two_laps.json', ep)
            data[name]['common'] = ep['metrics']
            data[name]['behaviour'] = behaviour(ep)
    _json(output/'derived_results.json', data)
    complete = [set(g['generation'] for g in run['generations'] if g['complete']) for run in data.values()]
    shared = sorted(set.intersection(*complete))
    date = datetime.now(ZoneInfo('Europe/Luxembourg')).strftime('%d %B %Y')
    lines = ['# Threshold and lap count findings', '', date, '',
             'This development experiment compares threshold 3.0 with a three-lap target against threshold 2.0 with a two-lap target. Both start from the same seed-143 numerical population, with 50 genomes and a maximum of 50 evaluated generations. The two changes are combined: this experiment cannot isolate a threshold effect from a lap-target effect.', '',
             '## Run completion and timing', '',
             '| Condition | Finished evaluations | Full generations | Training hours | Stop reason |',
             '| --- | ---: | ---: | ---: | --- |']
    for name,d in data.items():
        s = d['summary']
        lines.append(f"| {name} | {s['evaluated_genomes']} | {s['completed_generations']} | {fmt(s['training_wall_seconds']/3600)} | {s['stop_reason']} |")
    lines += ['', 'Wall times were measured while two processes ran concurrently. They include recording/loop overhead but exclude final champion reload, baseline evaluation and final plots. If one run finished first, the other may have had the machine to itself for part of training. These times are not isolated hardware benchmarks.', '',
              '## Shared-budget population comparison', '']
    if shared:
        gen = shared[-1]
        lines += [f'The last shared complete generation is {gen+1} (zero-based record {gen}), after {(gen+1)*50} evaluations. Partial generations are excluded.', '',
                  '| Measurement | Original | Modified |', '| --- | ---: | ---: |']
        selected = {name:next(g for g in d['generations'] if g['generation']==gen) for name,d in data.items()}
        metrics = [('One-lap success (%)',lambda g:100*g['one_lap_count']/g['evaluated']),
                   ('Own-target success (%)',lambda g:100*g['success_rate']),
                   ('Mean pairwise genetic distance',lambda g:g.get('pairwise_distance_mean')),
                   ('Maximum pairwise distance',lambda g:g.get('pairwise_distance_max')),
                   ('Pairs below own threshold (%)',lambda g:100*g['pairwise_fraction_below_threshold']),
                   ('Mean hidden nodes',lambda g:g['mean_hidden_nodes']),
                   ('Mean enabled connections',lambda g:g['mean_enabled_connections'])]
        for label,function in metrics:
            lines.append('| '+label+' | '+' | '.join(fmt(function(selected[n])) for n in data)+' |')
        lines += ['', 'Own-target success means three laps for original and two for modified. The pair fraction uses different cutoffs. Neither is an equal-task performance score. One-lap success and raw genetic-distance distributions provide additional diagnostics. Raw fitness and own-target mean lap time are not directly comparable because the completion event, target-distance normalisation and standing-start proportion differ.', '']
        shared_count = (gen+1)*50
    else:
        shared_count = 0
        lines += ['No complete generation is shared; no full-population comparison is claimed.', '']
    lines += ['## Species and genetic diversity', '']
    for name,d in data.items():
        gs = [g for g in d['generations'] if g['complete']]
        counts = [sum(s['generation']==g['generation'] for s in d['species']) for g in gs]
        distances = [g['pairwise_distance_mean'] for g in gs if g.get('pairwise_distance_mean') is not None]
        lines.append(f"- {name}: species count ranges from {min(counts) if counts else 'n/a'} to {max(counts) if counts else 'n/a'}. Mean pairwise distance changes from {fmt(distances[0] if distances else None)} to {fmt(distances[-1] if distances else None)} across its complete generations.")
        subset = [e for e in d['evaluations'] if e['generation'] in shared]
        rep = [e['distance_to_species_representative'] for e in subset if e.get('distance_to_species_representative') is not None]
        lines.append(f"  Mean distance to the actual species representative over the shared complete generations: {fmt(statistics.mean(rep) if rep else None)}. This is not distance to the generation best.")
    lines += ['', 'A single species can contain diverse genomes. Lowering the cutoff changes grouping but does not inject new genomes or guarantee more useful behavioural diversity. Different species counts must be interpreted alongside genetic spread, population success and network structure.', '',
              '## Learning and failure modes', '']
    for name,d in data.items():
        es = d['evaluations']
        first_one = next((i+1 for i,e in enumerate(es) if e['laps_completed']>=1), None)
        first_two = next((i+1 for i,e in enumerate(es) if e['laps_completed']>=2), None)
        first_target = next((i+1 for i,e in enumerate(es) if e['completed']), None)
        failures = dict(Counter(e['termination_reason'] for e in es[:shared_count])) if shared_count else {}
        lines += [f"- {name}: first one-lap result at evaluation {first_one}; first two-lap result at {first_two}; first own-target completion at {first_target}. A missing value means not observed.",
                  f'  Terminations over the shared complete-evaluation prefix: {failures}.']
    lines += ['', 'These are evaluation counts, not distinct independent drivers. Retained elites can be evaluated repeatedly. This is one paired evolution seed, not a reliability estimate.', '',
              '## Champion evaluation on an identical two-lap task', '',
              'Both training-selected champions are frozen and evaluated from rest on the same two-lap task, with the same 2400 s cap, road, physics, observations and reward coefficients. There is no mutation or adaptation. This removes the target-length difference from this post-training evaluation, but training still differed in two settings.', '',
              '| Measurement | Original champion | Modified champion |', '| --- | ---: | ---: |']
    for field,label in [('completed','Completed'),('laps_completed','Laps'),('mean_lap_time','Mean lap time (s)'),('maximum_validated_progress','Validated progress (m)'),('termination_reason','Termination')]:
        vals = [data[n].get('common',{}).get(field) for n in data]
        if field == 'mean_lap_time':
            vals = [v if data[n].get('common',{}).get('completed') else None for n,v in zip(data,vals)]
        lines.append('| '+label+' | '+' | '.join(fmt(v) if isinstance(v,float) or v is None else str(v) for v in vals)+' |')
    lines += ['', 'Pedal use below is time-weighted over these shared-task episodes:', '',
              '| Command | Original | Modified |', '| --- | ---: | ---: |']
    for key in ('throttle','brake','maximum_brake'):
        lines.append('| '+key+' (%) | '+' | '.join(fmt(100*data[n]['behaviour'][key]) if n in data and data[n].get('behaviour',{}).get(key) is not None else 'n/a' for n in data)+' |')
    lines += ['', 'A two-lap completion demonstrates successful driving in this deterministic task, not efficient high-speed driving or generalisation. The episode JSON files retain the full speed, steering and path trajectory for checking oscillations and braking zones.', '',
              '## Evolution strategy interpretation', '',
              'The initial graphs are identical and fully connected, but their numerical genes vary. The verified starting mean pairwise distance was about 1.148; both thresholds initially formed one species. With one species of 50, approximately ten genomes are eligible parents. Parent sampling allows self-crossing. Two elites are retained per species, and protected species are not forced to disappear through stagnation. Structural mutations can prune networks; additions can fail when a proposed edge already exists or would introduce a cycle.', '',
              'These mechanisms explain possible diversity constraints, but this experiment does not isolate their causal contributions. More species is not automatically better, and a smaller stored graph is not automatically a less capable controller.', '',
              '## Limits and next decision', '',
              'The comparison concerns one paired seed and the combined threshold/lap intervention. Any faster learning, greater diversity or lower runtime cannot be attributed to one change alone. A four-condition repeated-seed study would be needed to separate the effects. These data stay outside the main-study results. No main-study setting should change automatically on the basis of this report.', '',
              '## Figures and records', '',
              'The experiment comparison plot and standard CSV/figures are in `comparison/`. The frozen initialisation manifest, raw run records, timing records and source snapshot remain unchanged. Common two-lap champion episodes and derived results are in `findings/`.']
    # Keep one report beside the experiment and a meeting copy in the requested docs folder.
    report = '\n'.join(lines)+'\n'
    (output/'REPORT.md').write_text(report)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open('x') as handle:
        handle.write(report+f'\nExperiment folder: `{folder.relative_to(ROOT) if folder.is_relative_to(ROOT) else folder}`.\n')
        handle.write(f'\n[Evolution and timing plot]({os.path.relpath(folder/"comparison/comparison.png", destination.parent)})\n')
    _json(folder/'documentation_status.json', {'phase':'complete','document':str(destination),'report':str(output/'REPORT.md')})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment',type=Path)
    parser.add_argument('--wait',action='store_true')
    parser.add_argument('--document',type=Path,default=ROOT/'docs/THRESHOLD_LAPS_FINDINGS.md')
    args = parser.parse_args()
    folder = args.experiment.resolve()
    while True:
        status = read(folder/'status.json')
        if status['phase'] in ('complete','failed'):
            break
        if not args.wait:
            raise RuntimeError('Experiment is not finished')
        time.sleep(20)
    if status['phase']=='failed':
        raise RuntimeError('Training/comparison failed; inspect the experiment logs before reporting findings')
    generate(folder,args.document.resolve())


if __name__=='__main__':
    try:
        main()
    except BaseException as exc:
        print(f'Findings generation failed: {type(exc).__name__}: {exc}',flush=True)
        raise
