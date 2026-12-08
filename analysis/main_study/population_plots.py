"""Figures for the population stage; all plotted values come from saved tables.

Thin curves are individual runs. The thick curve is a median across five runs,
not a smooth fitted learning model. No statistical confidence band is implied.
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import statistics as st

from analysis.main_study.population_data import CONDITIONS, LABELS, CHECKPOINTS, REASONS

SEED_COLORS = ['#2563eb', '#d97518', '#0f887e', '#8856b9', '#b74970']
REASON_COLORS = ['#119b86', '#d85752', '#929cac', '#8856b9', '#d79a20', '#3d8ac2', '#643b37', '#bd5d9b']
INK, MUTED = '#182a40', '#53657b'


def setup():
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.edgecolor': '#dce3ec', 'axes.labelcolor': MUTED,
                         'text.color': INK, 'xtick.color': MUTED, 'ytick.color': MUTED,
                         'figure.facecolor': 'white', 'savefig.facecolor': 'white'})


def curves(data, condition):
    selected = [r for r in data if (r['track'], r['algorithm']) == condition]
    return [sorted((r for r in selected if r['seed'] == s), key=lambda r: r['evaluations'])
            for s in sorted({r['seed'] for r in selected})]


def panels(title, subtitle, figsize=(14, 10)):
    fig, axes = plt.subplots(2, 2, figsize=figsize)
    fig.suptitle(title, x=.065, y=.975, ha='left', fontsize=22, fontweight='bold')
    fig.text(.065, .925, subtitle, color=MUTED, fontsize=11)
    fig.subplots_adjust(left=.075, right=.97, top=.85, bottom=.14, wspace=.23, hspace=.36)
    for ax, label in zip(axes.flat, LABELS):
        ax.set_title(label, loc='left', fontweight='bold', pad=12)
        ax.grid(axis='y', color='#e8edf3')
        ax.set_axisbelow(True)
    return fig, axes.flat


def save(fig, path):
    # Figure-level labels stay fixed when stacked areas trigger automatic title
    # positioning. The circuit/algorithm names must remain visible in exports.
    if len(fig.axes) == 4:
        for ax, label in zip(fig.axes, LABELS):
            ax.set_title('', loc='left')
            position = ax.get_position()
            fig.text(position.x0, position.y1 + .014, label, fontsize=14, fontweight='bold')
    fig.savefig(path, dpi=220)
    plt.close(fig)


def population_curves(data, field, title, ylabel, destination):
    fig, axes = panels(title, 'Five seeds per condition. Thin lines: runs; black: pointwise median across runs.')
    for ax, condition in zip(axes, CONDITIONS):
        runs = curves(data, condition)
        for color, run in zip(SEED_COLORS, runs):
            ax.plot([r['evaluations'] / 1000 for r in run], [100 * r[field] for r in run],
                    color=color, alpha=.58, lw=.9, label=f'Seed {run[0]["seed"]}')
        x = [r['evaluations'] / 1000 for r in runs[0]]
        medians = [100 * st.median(r[i][field] for r in runs) for i in range(len(x))]
        ax.plot(x, medians, color=INK, lw=2.2, label='Median of five seeds')
        ax.set(xlabel='Finished genome evaluations (thousands)', ylabel=ylabel, xlim=(0, 17.5), ylim=(0, 100))
        ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    fig.legend(*ax.get_legend_handles_labels(), loc='lower center', ncol=6, frameon=False, bbox_to_anchor=(.5, .035))
    save(fig, destination)


def milestones(data, destination):
    fig, axes = panels('Lap completion milestones across the population',
                       'Pointwise medians of five run-level fractions. Milestones overlap: three-lap successes also count at one and two laps.')
    for ax, condition in zip(axes, CONDITIONS):
        runs = curves(data, condition)
        x = [r['evaluations'] / 1000 for r in runs[0]]
        for laps, color in zip((1, 2, 3), SEED_COLORS):
            values = [100 * st.median(r[i][f'lap{laps}_rate'] for r in runs) for i in range(len(x))]
            ax.plot(x, values, color=color, lw=1.8, label=f'At least {laps} lap' + ('s' if laps > 1 else ''))
        ax.set(xlabel='Finished genome evaluations (thousands)', ylabel='Evaluated population (%)', ylim=(0, 100), xlim=(0, 17.5))
    fig.legend(*ax.get_legend_handles_labels(), loc='lower center', ncol=3, frameon=False, bbox_to_anchor=(.5, .035))
    save(fig, destination)


def first_success(data, destination):
    fig, ax = plt.subplots(figsize=(13, 6.8))
    fig.subplots_adjust(left=.25, right=.95, top=.78, bottom=.20)
    fig.text(.06, .94, 'First three-lap success by seed', fontsize=20, fontweight='bold')
    fig.text(.06, .87, 'One dot per seed: serial finished-evaluation count to the first complete three-lap episode.', color=MUTED)
    for y, condition in enumerate(CONDITIONS):
        runs = sorted((r for r in data if (r['track'], r['algorithm']) == condition), key=lambda r: r['seed'])
        values = []
        for i, (color, r) in enumerate(zip(SEED_COLORS, runs)):
            x = r['first_success_evaluations']
            if x is None:
                ax.annotate(f'{r["seed"]}: no success', (17500, y + (i - 2) * .11), ha='right', color=color)
                continue
            values.append(x)
            dy = (i - 2) * .12
            ax.scatter(x, y + dy, color=color, s=65, edgecolor='white', zorder=3)
            ax.annotate(str(r['seed']), (x, y + dy), xytext=(6, 0), textcoords='offset points', va='center', color=color, fontsize=10)
        if values:
            ax.vlines(st.median(values), y - .34, y + .34, color=INK, lw=2)
    upper = max(r['first_success_evaluations'] or 17500 for r in data) * 1.18
    ax.set(xlim=(0, upper), ylim=(3.6, -.6), xlabel='Finished genome evaluations to first three-lap completion')
    ax.set_yticks(range(4), LABELS)
    ax.grid(axis='x', color='#e8edf3'); ax.set_axisbelow(True)
    fig.text(.06, .06, 'Black ticks: condition medians. These events do not establish convergence or provide extra independent repeats.', color=MUTED)
    save(fig, destination)


def fitness(data, destination):
    # One panel per run keeps population spread separate from between-seed spread.
    fig, axes = plt.subplots(4, 5, figsize=(21, 14), sharex=True, sharey=True)
    fig.suptitle('Does fitness improvement reach the middle of the population?', x=.06, ha='left', fontsize=22, fontweight='bold', y=.985)
    fig.subplots_adjust(left=.065, right=.98, top=.88, bottom=.08, wspace=.18, hspace=.32)
    for i, condition in enumerate(CONDITIONS):
        for ax, run in zip(axes[i], curves(data, condition)):
            x = [r['evaluations'] / 1000 for r in run]
            ax.fill_between(x, [r['fitness_q1'] for r in run], [r['fitness_q3'] for r in run], color='#2563eb', alpha=.15)
            for field, color, width, dash in [('fitness_median', '#2563eb', 1.4, '-'), ('fitness_mean', '#d97518', 1, '-'),
                                               ('fitness_max', '#929cac', .8, '-'), ('best_so_far', INK, 1, '--')]:
                ax.plot(x, [r[field] for r in run], color=color, lw=width, linestyle=dash)
            ax.set_title(f'Seed {run[0]["seed"]}', fontsize=11)
            ax.grid(axis='y', color='#e8edf3'); ax.set_xlim(0, 17.5); ax.set_ylim(-.1, 4.5)
        axes[i, 0].set_ylabel(LABELS[i] + '\nFitness', fontsize=10)
    for ax in axes[-1]: ax.set_xlabel('Evaluations (thousands)')
    handles = [Patch(color='#2563eb', alpha=.15, label='Within-population 25–75%'),
               Line2D([], [], color='#2563eb', label='Population median'), Line2D([], [], color='#d97518', label='Population mean'),
               Line2D([], [], color='#929cac', label='Generation best'), Line2D([], [], color=INK, linestyle='--', label='Best so far')]
    fig.legend(handles=handles, loc='upper center', ncol=5, frameon=False, bbox_to_anchor=(.53, .955))
    save(fig, destination)


def rewards(data, destination):
    fig, axes = panels('Mean fitness and its reward contributions',
                       'Each bar averages five run-level means. The completion contribution is derived as 2 × completion fraction.')
    fields = ['progress_mean', 'completion_bonus_mean', 'time_bonus_mean', 'speed_bonus_mean']
    labels = ['Validated progress', 'Completion bonus', 'Time bonus', 'Speed bonus']
    for ax, condition in zip(axes, CONDITIONS):
        by_checkpoint = [[r for r in data if (r['track'], r['algorithm']) == condition and r['evaluations'] == c] for c in CHECKPOINTS]
        bottom = [0.] * len(CHECKPOINTS)
        for field, label, color in zip(fields, labels, SEED_COLORS):
            values = [st.mean(r[field] for r in group) for group in by_checkpoint]
            ax.bar(range(len(values)), values, bottom=bottom, color=color, label=label, width=.7)
            bottom = [a + b for a, b in zip(bottom, values)]
        overlap = [st.mean(r['overlap_contribution_mean'] for r in group) for group in by_checkpoint]
        ax.bar(range(len(overlap)), overlap, color='#b74970', label='Overlap penalty (negative)', width=.7)
        ax.set_xticks(range(len(CHECKPOINTS)), [str(c / 1000).rstrip('0').rstrip('.') for c in CHECKPOINTS], rotation=30)
        ax.set(xlabel='Finished evaluations (thousands)', ylabel='Mean contribution to fitness')
    fig.legend(*ax.get_legend_handles_labels(), loc='lower center', ncol=5, frameon=False, bbox_to_anchor=(.5, .025), fontsize=10)
    save(fig, destination)


def failures(data, destination, final_destination):
    observed = [r for r in REASONS if any(g[f'reason_{r}_count'] for g in data)]
    colors = {r: c for r, c in zip(REASONS, REASON_COLORS)}
    fig, axes = panels('Population outcomes during evolution',
                       'Mean of five run-level fractions at every complete generation. The denominator includes successes and failures.')
    for ax, condition in zip(axes, CONDITIONS):
        runs = curves(data, condition)
        x = [r['evaluations'] / 1000 for r in runs[0]]
        rates = [[100 * st.mean(run[i][f'reason_{reason}_rate'] for run in runs) for i in range(len(x))] for reason in observed]
        ax.stackplot(x, rates, labels=[r.replace('_', ' ') for r in observed], colors=[colors[r] for r in observed], linewidth=0)
        ax.set(xlim=(0, 17.5), ylim=(0, 100), xlabel='Finished evaluations (thousands)', ylabel='Evaluated population (%)')
    fig.legend(*ax.get_legend_handles_labels(), loc='lower center', ncol=len(observed), frameon=False, bbox_to_anchor=(.5, .035))
    save(fig, destination)
    final = [run[-1] for condition in CONDITIONS for run in curves(data, condition)]
    fig, ax = plt.subplots(figsize=(15, 11))
    fig.subplots_adjust(left=.29, right=.96, top=.87, bottom=.13)
    fig.suptitle('Final population outcomes for every seed', x=.06, ha='left', fontsize=22, fontweight='bold', y=.96)
    left = [0.] * len(final)
    for reason in observed:
        values = [100 * r[f'reason_{reason}_rate'] for r in final]
        ax.barh(range(len(final)), values, left=left, color=colors[reason], label=reason.replace('_', ' '), height=.72)
        left = [a + b for a, b in zip(left, values)]
    ax.set_yticks(range(len(final)), [f'{r["track"].title()} / {r["algorithm"]} / seed {r["seed"]}' for r in final])
    ax.invert_yaxis(); ax.set(xlim=(0, 100), xlabel='Final evaluated population (%)')
    ax.legend(loc='lower center', bbox_to_anchor=(.5, - .13), ncol=len(observed), frameon=False)
    save(fig, final_destination)
