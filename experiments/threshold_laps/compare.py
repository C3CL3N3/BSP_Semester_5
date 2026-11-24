"""Compare evolution and timing without treating the two fitness scales as equal."""
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from analysis.study import study
from train import _json


def compare(folder):
    output = folder/'comparison'
    output.mkdir(exist_ok=False)
    runs = {}
    for name in ('original', 'modified'):
        path = folder/'runs'/name
        read = lambda file: json.loads((path/file).read_text())
        runs[name] = {'summary': read('summary.json'), 'generations': read('generation_metrics.json'),
                      'evaluations': read('evaluations.json'), 'species': read('species_history.json'),
                      'timing': read('generation_timing.json')}
    study([folder/'runs'/name for name in runs], output/'standard')
    os.environ.setdefault('MPLCONFIGDIR', str(folder/'.plot-cache'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    for name, run in runs.items():
        gs = [g for g in run['generations'] if g['complete']]
        x = [g['generation']+1 for g in gs]
        axes[0, 0].plot(x, [sum(s['generation']==g['generation'] for s in run['species']) for g in gs], label=name)
        axes[0, 1].plot(x, [g['pairwise_distance_mean'] for g in gs], label=name)
        axes[0, 2].plot(x, [g['success_rate']*100 for g in gs], label=name)
        axes[1, 0].plot(x, [g['one_lap_count']/g['evaluated']*100 for g in gs], label=name)
        axes[1, 1].plot(x, [g['mean_enabled_connections'] for g in gs], label=name)
        axes[1, 2].plot([r['generation']+1 for r in run['timing']], [r['wall_seconds'] for r in run['timing']], label=name)
    for ax, title in zip(axes.flat, ['Species count', 'Mean pairwise genetic distance', 'Own-target completion (%)',
                                     'At least one lap (%)', 'Mean enabled connections', 'Generation wall seconds']):
        ax.set(title=title, xlabel='Evaluated generation (1-based)')
        ax.grid(alpha=.2)
        ax.legend()
    fig.suptitle('Combined threshold/lap change; own-target success means 3 laps versus 2')
    fig.tight_layout()
    fig.savefig(output/'comparison.png', dpi=170)
    plt.close(fig)
    lines = ['# Threshold and lap count comparison', '',
             'Same initial numerical population, seed 143, population 50, maximum 50 generations. This is a combined intervention, not an isolated threshold effect.', '',
             '| Condition | Evaluations | Full generations | Training hours | Champion laps | Mean lap (s) |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, run in runs.items():
        s = run['summary']
        c = s['champion'] or {}
        lines.append(f"| {name} | {s['evaluated_genomes']} | {s['completed_generations']} | {s['training_wall_seconds']/3600:.3f} | {c.get('laps_completed')} | {c.get('mean_lap_time')} |")
    lines += ['', '![Evolution and timing](comparison.png)', '',
              'Target completion, time bonuses and raw fitness differ because the target laps differ. The first-lap success fraction and genetic diversity give additional comparable diagnostics. Mean lap times still include different standing-start proportions. Failed runs remain in the records. Partial generations are excluded from full-population curves.', '',
              'The timings were measured with two simultaneous training processes. They are not isolated-machine speed measurements. Representative IDs/distances are in evaluations.json; pairwise summaries are in generation_metrics.json. Final champions remain selected by training fitness only.']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')
    _json(output/'summaries.json', {name: run['summary'] for name, run in runs.items()})


if __name__ == '__main__':
    compare(Path(sys.argv[1]).resolve())
