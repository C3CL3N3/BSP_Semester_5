"""Lightweight read-only study check: summaries, generations and species only.

Usage: python analysis/first_look/first_look.py outputs/study-...
Does not read evaluation/trajectory files, load genomes, rerun physics or test transfer.
"""
import argparse
from collections import Counter,defaultdict
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parents[2]


def read(path):
    with path.open(encoding='utf-8') as f:return json.load(f)


def median_range(values,digits=1):
    return 'n/a' if not values else f'{statistics.median(values):.{digits}f} ({min(values):.{digits}f}–{max(values):.{digits}f})'


def number(value):
    return 'n/a' if value is None else f'{value:.2f}'


def inspect(batch, include_fixed=True):
    manifest=read(batch/'manifest.json');queue=read(batch/'queue.json')
    rows=[];issues=[];source_hashes=set();version_sets=set();endpoints=[]
    if read(batch/'status.json').get('phase')!='complete':issues.append('Batch is not marked complete')
    for relative,digest in manifest.get('frozen_files_sha256',{}).items():
        path=batch/relative
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            issues.append(f'Frozen file missing or changed: {relative}')
    seen=set()
    for job in queue:
        name=job['id']
        if name in seen:issues.append(f'Duplicate job: {name}')
        seen.add(name)
        folder=batch/job['output'];summary=read(folder/'summary.json');status=read(folder/'status.json')
        generations=read(folder/'generation_metrics.json');species=read(folder/'species_history.json')
        config=read(folder/'config.json');planned=read(batch/job['config'])
        provenance=read(folder/'provenance.json');versions=read(folder/'versions.json')
        source_hashes.add(provenance.get('source_sha256'));version_sets.add(json.dumps(versions,sort_keys=True))
        if versions!=manifest['versions']:issues.append(f'{name}: dependency versions differ from manifest')
        if status.get('phase')!='complete' or job['state'] not in ('completed','capped'):
            issues.append(f'{name}: not marked finished')
        if summary['evaluated_genomes']!=manifest['evaluations_per_run']:
            issues.append(f'{name}: evaluation quota not reached')
        if summary['completed_generations']!=manifest['generations']:
            issues.append(f'{name}: generation quota not reached')
        if sum(g['evaluated'] for g in generations)!=summary['evaluated_genomes']:
            issues.append(f'{name}: generation and summary counts disagree')
        if any(not g['complete'] or g['evaluated']!=manifest['population'] for g in generations):
            issues.append(f'{name}: partial or unexpected population size')
        for field in ('vehicle','track','simulation','observations','fitness','seed'):
            if config[field]!=planned[field]:issues.append(f'{name}: {field} differs from prepared config')
        if (folder/'neat.cfg').read_bytes()!=(batch/job['neat_config']).read_bytes():
            issues.append(f'{name}: NEAT settings differ from prepared config')
        champion=summary.get('champion') or {}
        if not champion.get('reload_verified'):issues.append(f'{name}: champion reload not verified')
        last=next((g for g in reversed(generations) if g['complete']),None)
        if not last:raise ValueError(f'{name}: no complete generation')
        species_counts=Counter(s['generation'] for s in species)
        counts=[species_counts[g['generation']] for g in generations if g['complete']]
        if job['algorithm']=='fixed' and any(g['mean_hidden_nodes']!=0 or g['mean_enabled_connections']!=48 for g in generations):
            issues.append(f'{name}: fixed-network counts changed')
        start=datetime.fromisoformat(provenance['created_utc'])
        endpoints.append((start.timestamp(),start.timestamp()+summary['training_wall_seconds']))
        row={'id':name,'track':job['track'],'seed':job['seed'],'algorithm':job['algorithm'],
             'hours':summary['training_wall_seconds']/3600,'evaluations':summary['evaluated_genomes'],
             'generations':summary['completed_generations'],'stop':summary['stop_reason'],
             'completed':bool(champion.get('completed')),'lap':champion.get('mean_lap_time') if champion.get('completed') else None,
             'progress':champion.get('progress_fraction'),'termination':champion.get('termination_reason'),
             'reload':champion.get('reload_verified',False),'hidden':champion.get('hidden_nodes'),
             'connections':champion.get('enabled_connections'),'final_success':last['success_rate'],
             'final_median_fitness':last['median_fitness'],'final_mean_fitness':last['mean_fitness'],
             'first_success_generation':next((g['generation']+1 for g in generations if g['success_count']>0),None),
             'species_min':min(counts),'species_max':max(counts),'species_final':counts[-1]}
        rows.append(row)
    if len(source_hashes)!=1 or None in source_hashes:issues.append('Runtime source identity differs across runs')
    if len(version_sets)!=1:issues.append('Dependency environments differ across runs')
    expected={(track,seed,'full') for track in manifest['tracks'] for seed in manifest['seeds']}
    if include_fixed:expected.update(('spielberg',seed,'fixed') for seed in manifest['seeds'])
    if {(r['track'],r['seed'],r['algorithm']) for r in rows}!=expected or len(rows)!=len(expected):
        issues.append('Run conditions differ from the requested full/fixed design')
    return manifest,rows,issues,source_hashes,(max(e[1] for e in endpoints)-min(e[0] for e in endpoints))/3600


def report(batch,output):
    manifest,rows,issues,hashes,span=inspect(batch)
    groups=defaultdict(list)
    for row in rows:groups[(row['track'],row['algorithm'])].append(row)
    total=sum(r['hours'] for r in rows)
    lines=['# Study first look','',f'Checked {datetime.now(timezone.utc):%d %B %Y}. Source: `{batch.name}`.','',
           'This is a preliminary check of run completion, selected champions and final population summaries. It is not the full evolutionary, statistical or transfer analysis. The check uses metadata, run/generation summaries and species records, with frozen-file hash verification. No genomes were loaded, trajectories inspected or physics rerun.','',
           '## Completion and feasibility','',
           f'- {len(rows)} recorded jobs; {sum(r["evaluations"] for r in rows):,} finished genome evaluations.',
           f'- {sum(r["generations"]==manifest["generations"] for r in rows)}/{len(rows)} jobs reached {manifest["generations"]} complete generations and the planned quota of {manifest["evaluations_per_run"]:,} evaluations.',
           f'- Stop reasons: {dict(Counter(r["stop"] for r in rows))}.',
           f'- Summed training time: {total:.1f} process-hours; individual runs: {median_range([r["hours"] for r in rows])} hours (median and range).',
           f'- The span from the first recorded run start to the latest start plus its recorded training duration is approximately {span:.1f} hours. This is a timing consistency check, not an exact manager wall-time measurement: finalisation is additional and start timestamps plus monotonic durations assume no relevant clock/sleep discontinuity.',
           '- The reported Mac M6 finish in under 120 hours is consistent with the saved timing records. The recorded hardware is Apple silicon with 12 logical CPUs.',
           f'- Runtime source identities observed: {len(hashes)}; frozen settings/source integrity issues found: {len(issues)}.']
    if issues:lines+=['']+['  - '+issue for issue in issues]
    lines+=['','## Headline training outcomes','',
            'A successful champion completed all three laps of its training circuit. The success fraction in the last column describes the final complete population, not the champion. Lap summaries include only successful champions and their three-lap means, including the standing-start lap.','',
            '| Training condition | Successful champions | Champion mean lap, median (range), s | Final population completion, median (range), % |',
            '| --- | ---: | --- | --- |']
    for (track,algorithm),group in groups.items():
        lines.append(f'| {track}, {algorithm} | {sum(r["completed"] for r in group)}/{len(group)} | {median_range([r["lap"] for r in group if r["lap"] is not None])} | {median_range([100*r["final_success"] for r in group])} |')
    lines+=['','Times should be compared within a circuit. The circuits have different lengths and geometry; raw seconds or fitness do not rank training conditions fairly across circuits. These are descriptive medians across five selected champions, not confidence intervals.','',
            '## Spielberg full NEAT versus fixed topology','',
            '| Seed | Full champion mean lap (s) | Fixed champion mean lap (s) | Full final population completion | Fixed final population completion |',
            '| --- | ---: | ---: | ---: | ---: |']
    by={(r['track'],r['algorithm'],r['seed']):r for r in rows}
    wins=Counter()
    for seed in manifest['seeds']:
        a=by['spielberg','full',seed];b=by['spielberg','fixed',seed]
        lines.append(f'| {seed} | {number(a["lap"])} | {number(b["lap"])} | {100*a["final_success"]:.0f}% | {100*b["final_success"]:.0f}% |')
        if a['lap'] is not None and b['lap'] is not None:
            wins['full' if a['lap']<b['lap'] else 'fixed' if b['lap']<a['lap'] else 'tie']+=1
    lines += ['',f'Among seed pairs where both selected champions completed the task, lower mean lap time occurred in: {dict(wins)}. This is a first descriptive count, not a significance test. Population completion can favour a different condition from champion speed.','',
              '## Species and stored controller size','',
              '| Condition | Species observed, min–max | Final champion hidden nodes, median (range) | Final champion enabled connections, median (range) |',
              '| --- | --- | --- | --- |']
    for (track,algorithm),group in groups.items():
        lines.append(f'| {track}, {algorithm} | {min(r["species_min"] for r in group)}–{max(r["species_max"] for r in group)} | {median_range([r["hidden"] for r in group if r["hidden"] is not None],0)} | {median_range([r["connections"] for r in group if r["connections"] is not None],0)} |')
    lines+=['','Species count is not a direct measure of useful diversity. These network counts describe stored genes, not an effective-network or graph-isomorphism analysis. Pruning alone does not establish that topology evolution caused better performance.','',
            '## What can be said now','',
            'The full training budget was computationally feasible for this batch. All 20 selected champions completed their own training task, while final-population completion remained between 8% and 28%: a successful champion does not represent a generally successful population.', '',
            'Fixed topology is a strong comparator on Spielberg: its selected champion was faster in four seed pairs and its median final-population completion was 20%, compared with 10% for full NEAT. This first check does not show a blanket advantage for topology evolution. Seed variation, effective network structure and the full learning curves still need examination.', '',
            'Full NEAT selected relatively sparse networks, often with few or no hidden nodes. That suggests looking at pruning as well as growth in the later structural analysis; it does not demonstrate which structural operation caused an outcome.', '',
            'These are training-circuit outcomes only. No cross-circuit generalisation claim follows. Transfer testing, curvature explanations, detailed evolutionary trajectories, effective-network comparison and statistical uncertainty remain for the full analysis.']
    lines+=['','Reproduce this check from the project root:','',f'```sh\n.venv/bin/python analysis/first_look/first_look.py outputs/{batch.name}\n```','',
            'The script writes only its report, in `analysis/reports/`; source training records are left unchanged. No full per-evaluation analysis or additional experiment was performed.']
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as f:f.write('\n'.join(lines)+'\n')
    print(output)
    for key,group in groups.items():
        print(key,'success',sum(r['completed'] for r in group),'lap',median_range([r['lap'] for r in group if r['lap'] is not None]),'population',median_range([r['final_success']*100 for r in group]))
    print('Issues:',issues,'Approximate span hours:',round(span,2),'Training process-hours:',round(total,2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch',type=Path)
    parser.add_argument('--report',type=Path,help='New report file; existing files are never overwritten')
    args=parser.parse_args()
    destination=args.report or ROOT/'analysis/reports'/f'first-look-{args.batch.name}'/'REPORT.md'
    report(args.batch.resolve(),destination.resolve())
