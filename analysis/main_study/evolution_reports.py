"""Run-level comparison tables and notes from the checked numerical analysis."""
from itertools import combinations
import json
import shutil
import statistics as st

from analysis.study import write_csv
from analysis.main_study.evolution_plots import CONDITIONS, select


def summarise(data):
    output = []
    keys = [('spielberg', 'full'), ('monza', 'full'), ('budapest', 'full'),
            ('spielberg', 'fixed'), ('spielberg', 'conservative')]
    for track, condition in keys:
        runs = select(data['runs'], condition, track)
        champions = select(data['champions'], condition, track)
        successful = [c for c in champions if c['completed']]
        times = [c['mean_lap_s'] for c in successful]
        output.append(dict(track=track, condition=condition, seeds=len(runs),
                           successful_champions=len(successful),
                           lap_best_s=min(times) if times else None,
                           lap_median_s=st.median(times) if times else None,
                           lap_worst_s=max(times) if times else None,
                           final_success_median=st.median(r['final_success'] for r in runs),
                           last20_success_median=st.median(r['last20_success'] for r in runs),
                           last20_offspring_median=st.median(r['last20_offspring_success'] for r in runs),
                           last20_retained_median=st.median(r['last20_retained_count'] for r in runs),
                           final_progress_median=st.median(r['final_progress'] for r in runs),
                           process_hours=sum(r['hours'] for r in runs)))
    return output


def paired(data):
    pairs = []
    for seed in range(42, 47):
        by = {condition: next(r for r in select(data['runs'], condition) if r['seed'] == seed) for condition in CONDITIONS}
        for condition in ('fixed', 'conservative'):
            a, b = by['full'], by[condition]
            pairs.append(dict(seed=seed, comparison=condition, reference_lap_s=a['champion_lap_s'],
                              compared_lap_s=b['champion_lap_s'],
                              lap_delta_s=b['champion_lap_s'] - a['champion_lap_s'] if b['champion_lap_s'] is not None else None,
                              last20_completion_delta_pp=100 * (b['last20_success'] - a['last20_success']),
                              last20_offspring_delta_pp=100 * (b['last20_offspring_success'] - a['last20_offspring_success'])))
    return pairs


def reports(data, output):
    metrics, pairs = summarise(data), paired(data)
    write_csv(output / 'condition-summary.csv', metrics)
    write_csv(output / 'paired-differences.csv', pairs)
    parent_rows = []
    for seed in range(42, 47):
        children = [r for r in data['offspring'] if r['seed'] == seed]
        for n in range(3):
            group = [r for r in children if r['successful_parents'] == n]
            parent_rows.append(dict(seed=seed, successful_parent_slots=n, offspring=len(group),
                                    successful_offspring=sum(r['completed'] for r in group),
                                    success_rate=sum(r['completed'] for r in group) / len(group) if group else None,
                                    median_fitness_delta=st.median(r['fitness_delta'] for r in group) if group else None))
    write_csv(output / 'parent-outcomes.csv', parent_rows)
    similarity = []
    for condition in CONDITIONS:
        for a, b in combinations(select(data['champions'], condition), 2):
            ga, gb = data['graphs'][a['run']], data['graphs'][b['run']]
            ea = {(u, v) for u, v, _ in ga['edges'] if u in ga['inputs'] and v in ga['outputs']}
            eb = {(u, v) for u, v, _ in gb['edges'] if u in gb['inputs'] and v in gb['outputs']}
            similarity.append(dict(condition=condition, seed_a=a['seed'], seed_b=b['seed'],
                                   direct_edge_jaccard=len(ea & eb) / len(ea | eb) if ea | eb else 1.0))
    write_csv(output / 'direct-edge-similarity.csv', similarity)
    (output / 'research-metrics.json').write_text(json.dumps(dict(conditions=metrics, pairs=pairs), indent=2) + '\n')
    from analysis.main_study.research_notes import main as notes
    notes(['--source', str(output), '--output', str(output), '--overwrite'])
    shutil.copy2(output / 'FINDINGS.md', output / 'REPORT.md')
