"""Plot the first-look summaries without loading genomes or trajectories.

Run from the project root:
    .venv/bin/python analysis/first_look/plots.py outputs/study-... --update-report
"""
import argparse
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, PercentFormatter

from first_look import ROOT, inspect


CONDITIONS = [
    ('spielberg', 'full', 'Spielberg · full NEAT', '#2563eb'),
    ('monza', 'full', 'Monza · full NEAT', '#0f887e'),
    ('budapest', 'full', 'Budapest · full NEAT', '#8856b9'),
    ('spielberg', 'fixed', 'Spielberg · fixed topology', '#d97518'),
]
INK = '#182a40'
MUTED = '#53657b'


def style():
    plt.rcParams.update({
        'font.family': 'DejaVu Sans', 'font.size': 11,
        'text.color': INK, 'axes.labelcolor': MUTED, 'xtick.color': MUTED,
        'ytick.color': INK, 'axes.edgecolor': '#dce3ec',
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.spines.left': False, 'axes.titleweight': 'bold',
        'axes.titlesize': 14, 'axes.titlepad': 16,
        'figure.facecolor': 'white', 'axes.facecolor': 'white',
        'savefig.facecolor': 'white', 'svg.fonttype': 'none',
    })


def groups(rows):
    return [sorted((r for r in rows if (r['track'], r['algorithm']) == (t, a)),
                   key=lambda r: r['seed']) for t, a, _, _ in CONDITIONS]


def heading(fig, title, subtitle):
    fig.text(.055, .955, title, fontsize=23, fontweight='bold', va='top')
    fig.text(.055, .903, subtitle, fontsize=11.5, color=MUTED, va='top')


def footer(fig, text):
    fig.text(.055, .045, text, fontsize=10, color=MUTED, va='bottom', linespacing=1.6)


def grouped_dots(ax, rows, field, scale=1, decimals=0):
    for y, (condition, group) in enumerate(zip(CONDITIONS, groups(rows))):
        values = [r[field] * scale for r in group]
        offsets = [(i - (len(group) - 1) / 2) * .095 for i in range(len(group))]
        ax.hlines(y, min(values), max(values), color=condition[3], alpha=.22, lw=5)
        ax.scatter(values, [y + offset for offset in offsets], s=64,
                   color=condition[3], edgecolors='white', linewidths=.9, zorder=3)
        median = statistics.median(values)
        ax.plot([median, median], [y - .26, y + .26], color=condition[3], lw=2.8, zorder=4)
        ax.text(1.015, y, f'{median:.{decimals}f}', transform=ax.get_yaxis_transform(),
                ha='left', va='center', color=condition[3], fontweight='bold')
    ax.text(1.015, 1.035, 'Median', transform=ax.transAxes, fontsize=9, color=MUTED)
    ax.set_yticks(range(len(CONDITIONS)), [c[2] for c in CONDITIONS])
    ax.set_ylim(len(CONDITIONS) - .45, -.55)
    ax.grid(axis='x', color='#e8edf3', linewidth=.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis='y', length=0, pad=10)


def overview(rows, span, destination):
    fig, axes = plt.subplots(1, 2, figsize=(15, 7.7))
    fig.subplots_adjust(left=.215, right=.935, top=.72, bottom=.22, wspace=.34)
    heading(fig, 'The planned budget was feasible',
            '20 runs finished 350 generations each. Every selected champion completed its three-lap training task.')
    fig.text(.055, .802, f'{sum(r["evaluations"] for r in rows):,} evaluations',
             fontsize=15, fontweight='bold')
    fig.text(.39, .802, f'{span:.1f} h approximate elapsed span', fontsize=15, fontweight='bold')
    fig.text(.75, .802, f'{sum(r["hours"] for r in rows):.1f} process-hours', fontsize=15, fontweight='bold')
    grouped_dots(axes[0], rows, 'hours', decimals=1)
    axes[0].set(title='Training time per run', xlabel='Hours')
    axes[0].set_xlim(0, 35)
    grouped_dots(axes[1], rows, 'final_success', scale=100)
    axes[1].set(title='Final population completing three laps', xlabel='Population completion (%)')
    axes[1].set_xlim(0, 100)
    axes[1].xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    axes[1].tick_params(axis='y', labelleft=False)
    footer(fig, 'Each dot is one seed; vertical ticks show medians (5 seeds per condition). All runs stayed below the 72 h per-run cap.\n'
           'Elapsed span uses recorded start times plus training durations; finalisation is additional. Process-hours sum concurrent run durations.')
    save(fig, destination / '01-budget-and-population.png')


def paired(rows, seeds, destination):
    by = {(r['algorithm'], r['seed']): r for r in rows if r['track'] == 'spielberg'}
    full_color, fixed_color = CONDITIONS[0][3], CONDITIONS[3][3]
    fig, axes = plt.subplots(1, 2, figsize=(14, 8))
    fig.subplots_adjust(left=.085, right=.92, top=.77, bottom=.23, wspace=.35)
    heading(fig, 'Spielberg: fixed topology is a strong comparator',
            'Both conditions completed three laps in all five seeds. Lines pair runs with the same seed.')
    for ax, field, scale, title, ylabel in [
        (axes[0], 'lap', 1, 'Selected champion pace', 'Mean lap time (s) · lower is faster'),
        (axes[1], 'final_success', 100, 'Final population completion', 'Three-lap completion (%)'),
    ]:
        limits = (125, 340) if field == 'lap' else (0, 32)
        ax.set_ylim(*limits)
        for seed in seeds:
            left = by['full', seed][field] * scale
            right = by['fixed', seed][field] * scale
            ax.plot([0, 1], [left, right], color='#bdc8d6', lw=1.8, zorder=1)
            ax.scatter([0, 1], [left, right], c=[full_color, fixed_color], s=72,
                       edgecolors='white', linewidths=1, zorder=3)
        # Spread nearby labels, with small leaders back to their true values.
        gap = (limits[1] - limits[0]) * .052
        for algorithm, x, color, side in [('full', 0, full_color, -1), ('fixed', 1, fixed_color, 1)]:
            ordered = sorted((by[algorithm, seed][field] * scale, seed) for seed in seeds)
            positions = []
            for value, _ in ordered:
                positions.append(max(value, positions[-1] + gap) if positions else value)
            shift = statistics.mean(p - value for p, (value, _) in zip(positions, ordered))
            for position, (value, seed) in zip(positions, ordered):
                ax.annotate(f'{seed} · {value:.1f}', (x, value),
                            xytext=(x + side * .075, position - shift),
                            ha='right' if side < 0 else 'left', va='center',
                            fontsize=9.5, color=color,
                            arrowprops={'arrowstyle': '-', 'color': color, 'alpha': .45, 'lw': .7})
        ax.set_xlim(-.48, 1.48)
        ax.set_xticks([0, 1], ['Full NEAT', 'Fixed topology'])
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.grid(axis='y', color='#e8edf3')
        ax.set_axisbelow(True)
        ax.tick_params(axis='x', length=0, pad=12)
    axes[1].yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    faster = sum(by['fixed', s]['lap'] < by['full', s]['lap'] for s in seeds)
    more = sum(by['fixed', s]['final_success'] > by['full', s]['final_success'] for s in seeds)
    fig.text(.085, .135, f'Fixed champion faster in {faster}/{len(seeds)} pairs', fontsize=13, fontweight='bold')
    fig.text(.56, .135, f'Fixed population completion higher in {more}/{len(seeds)} pairs', fontsize=13, fontweight='bold')
    footer(fig, 'Champion lap times average all three laps, including the standing-start lap. Labels show seed and value.\n'
           'Descriptive training-circuit results only: five pairs do not establish significance or cross-circuit generalisation.')
    save(fig, destination / '02-spielberg-paired-comparison.png')


def topology(rows, destination):
    fig, axes = plt.subplots(1, 2, figsize=(15, 7.4))
    fig.subplots_adjust(left=.215, right=.935, top=.75, bottom=.23, wspace=.34)
    heading(fig, 'Full NEAT selected small, sparse controllers',
            'Stored champion gene counts at the end of each run, with all five seeds shown.')
    grouped_dots(axes[0], rows, 'hidden')
    axes[0].set(title='Hidden nodes', xlabel='Stored hidden-node genes', xlim=(-.35, 5))
    axes[0].xaxis.set_major_locator(MaxNLocator(integer=True))
    grouped_dots(axes[1], rows, 'connections')
    axes[1].set(title='Enabled connections', xlabel='Enabled connection genes', xlim=(0, 55))
    axes[1].tick_params(axis='y', labelleft=False)
    footer(fig, 'Each dot is one selected champion; vertical ticks show medians. Dot offsets separate overlapping observations.\n'
           'Fixed topology retained 0 hidden nodes and 48 enabled connections. Gene counts do not measure effective network structure or explain causality.')
    save(fig, destination / '03-champion-network-size.png')


def save(fig, path):
    fig.savefig(path, dpi=220)
    plt.close(fig)
    print(path)


def update_report(destination, batch):
    path = destination / 'REPORT.md'
    if not path.exists():
        raise FileNotFoundError(f'No first-look report at {path}; omit --update-report to write plots only')
    start, end = '<!-- first-look-plots:start -->', '<!-- first-look-plots:end -->'
    section = '\n'.join([
        start, '## First-look figures', '',
        'Each condition contains five runs. These figures use the same summary records as the tables below.', '',
        '![Training time and final population completion](01-budget-and-population.png)', '',
        'All runs reached the planned budget. Every selected champion completed the task, but only 8% to 28% of each final population completed three laps.', '',
        '![Paired Spielberg results by seed](02-spielberg-paired-comparison.png)', '',
        'On Spielberg, fixed topology produced a faster selected champion in four of five seed pairs. This is a descriptive comparison, not a significance test.', '',
        '![Stored champion network sizes](03-champion-network-size.png)', '',
        'Full NEAT selected relatively sparse controllers with few hidden nodes. These counts describe stored genes, not the effective computation graph.', '',
        'Reproduce the figures from the project root:', '', '```sh',
        f'.venv/bin/python analysis/first_look/plots.py outputs/{batch.name} --update-report', '```', end, '',
    ])
    content = path.read_text(encoding='utf-8')
    if start in content:
        before, rest = content.split(start, 1)
        _, after = rest.split(end, 1)
        content = before + section + after.lstrip('\n')
    else:
        content = content.replace('## Completion and feasibility', section + '\n## Completion and feasibility', 1)
    path.write_text(content, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--output', type=Path, help='Figure folder; defaults to the first-look report folder')
    parser.add_argument('--update-report', action='store_true', help='Embed the figures in the existing REPORT.md')
    args = parser.parse_args()
    batch = args.batch.resolve()
    manifest, rows, issues, _, span = inspect(batch)
    if issues:
        raise ValueError(f'First-look integrity checks failed: {issues}')
    if any(not r['completed'] or r['lap'] is None for r in rows):
        raise ValueError('These figures expect complete champions in all study conditions')
    expected = {(t, a, s) for t, a, _, _ in CONDITIONS for s in manifest['seeds']}
    if {(r['track'], r['algorithm'], r['seed']) for r in rows} != expected:
        raise ValueError('Unexpected study design; check the figure conditions')
    destination = args.output or ROOT / 'analysis/reports' / f'first-look-{batch.name}'
    destination.mkdir(parents=True, exist_ok=True)
    style()
    overview(rows, span, destination)
    paired(rows, manifest['seeds'], destination)
    topology(rows, destination)
    if args.update_report:
        update_report(destination, batch)


if __name__ == '__main__':
    main()
