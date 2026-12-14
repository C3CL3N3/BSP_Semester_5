"""Figures keep seed replicates visible and distinguish failure from missing pace."""
from collections import defaultdict
import statistics as st

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
from matplotlib.lines import Line2D
import numpy as np

CONDITIONS = ('full', 'fixed', 'conservative')
LABELS = {'full': 'Original full NEAT', 'fixed': 'Fixed topology', 'conservative': 'Conservative NEAT'}
COLORS = {'full': '#3275b5', 'fixed': '#dc8e28', 'conservative': '#218474'}
SEEDS = ('#3275b5', '#dc8e28', '#218474', '#9966ad', '#bb5c70')


def select(rows, condition, track='spielberg'):
    return [r for r in rows if r['condition'] == condition and r['track'] == track]


def save(fig, folder, name):
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f'{name}.png', dpi=190, bbox_inches='tight')
    fig.savefig(folder / f'{name}.pdf', bbox_inches='tight')
    plt.close(fig)


def curve(ax, rows, key, scale=1, color='#182a40'):
    runs = [sorted([r for r in rows if r['seed'] == s], key=lambda r: r['evaluations']) for s in range(42, 47)]
    for shade, run in zip(SEEDS, runs):
        ax.plot([r['evaluations'] / 1000 for r in run], [scale * r[key] if r.get(key) is not None else np.nan for r in run],
                color=shade, lw=.7, alpha=.5)
    by_budget = defaultdict(list)
    for r in rows:
        if r.get(key) is not None:
            by_budget[r['evaluations'] / 1000].append(r[key] * scale)
    ax.plot(sorted(by_budget), [st.median(by_budget[b]) for b in sorted(by_budget)], color=color, lw=2)
    ax.set(xlabel='Finished evaluations (thousands)', xlim=(0, 17.5))
    ax.grid(axis='y', alpha=.2)


def graph(ax, graph, title, size=6):
    used = [key for key in graph['inputs'] if any(a == key for a, _, _ in graph['edges'])]
    hidden = [key for key in graph['nodes'] if key not in graph['outputs']]
    positions = {key: (0, y) for key, y in zip(used, np.linspace(0, 1, max(len(used), 1)))}
    max_depth = max(graph['depths'].values(), default=1)
    levels = defaultdict(list)
    for key in hidden:
        levels[graph['depths'][str(key)]].append(key)
    for depth, keys in levels.items():
        for key, y in zip(keys, np.linspace(.15, .85, len(keys)) if len(keys) > 1 else [.5]):
            positions[key] = (max(.3, min(.7, depth / max(max_depth, 2))), y)
    positions.update({key: (1, y) for key, y in zip(graph['outputs'], (.83, .5, .17))})
    for a, b, weight in graph['edges']:
        if a not in positions or b not in positions:
            continue
        ax.add_patch(FancyArrowPatch(positions[a], positions[b], arrowstyle='->', mutation_scale=5,
                                    lw=.25 + min(abs(weight), 3) * .3,
                                    color='#2575a5' if weight >= 0 else '#c5644b', alpha=.35,
                                    shrinkA=3, shrinkB=4, zorder=1))
    for key, (x, y) in positions.items():
        ax.scatter(x, y, s=22, color='#1f4059' if key in graph['inputs'] else '#d9962a' if key in graph['outputs'] else '#278b77', zorder=3)
        if key in graph['inputs']:
            ax.text(x - .035, y, graph['input_labels'][str(key)], ha='right', va='center', fontsize=size)
        elif key in graph['outputs']:
            ax.text(x + .035, y, ('steer', 'throttle', 'brake')[graph['outputs'].index(key)], va='center', fontsize=size)
    ax.set(xlim=(-.48, 1.32), ylim=(-.12, 1.12))
    ax.set_title(title, fontsize=size + 3, loc='left', pad=12)
    ax.axis('off')


def figures(data, output):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 12,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'savefig.facecolor': 'white'})
    folder = output / 'figures'
    fig, axes = plt.subplots(3, 3, figsize=(15, 11), constrained_layout=True)
    fig.suptitle('Spielberg: does successful driving spread through the population?\nThin lines: five seeds; black: pointwise median of five run summaries.', fontsize=16)
    for col, condition in enumerate(CONDITIONS):
        rows = select(data['generations'], condition)
        for row, key, label in ((0, 'success_rate', 'Population completing three laps (%)'),
                                (1, 'progress_median', 'Population median progress (%)'),
                                (2, 'offspring_success_rate', 'New offspring completing three laps (%)')):
            curve(axes[row, col], rows, key, scale=100)
            axes[row, col].set(ylim=(0, 100), ylabel=label)
        axes[0, col].set_title(LABELS[condition], fontweight='bold')
    fig.legend([Line2D([], [], color=color) for color in SEEDS],
               [f'Seed {s}' for s in range(42, 47)], ncol=5, loc='outside lower center', frameon=False)
    save(fig, folder, 'population-learning')

    fig, axes = plt.subplots(2, 1, figsize=(8, 8), constrained_layout=True)
    for ax, key, label in zip(axes, ('success_rate', 'offspring_success_rate'),
                               ('Whole population completing three laps (%)', 'New offspring completing three laps (%)')):
        for condition in CONDITIONS:
            groups = defaultdict(list)
            for r in select(data['generations'], condition):
                if r.get(key) is not None:
                    groups[r['evaluations'] / 1000].append(100 * r[key])
            ax.plot(sorted(groups), [st.median(groups[b]) for b in sorted(groups)],
                    color=COLORS[condition], lw=1.6, label=LABELS[condition])
        ax.set(xlabel='Finished evaluations (thousands)', ylabel=label, ylim=(0, 100), xlim=(0, 17.5))
        ax.grid(axis='y', alpha=.2)
    axes[0].legend(fontsize=10)
    fig.suptitle('Spielberg: pointwise medians across five seeds', fontsize=15)
    save(fig, folder, 'population-summary')

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.7), constrained_layout=True)
    fig.suptitle('Retention and reproduction are different measurements', fontsize=16)
    for j, field in enumerate(('last20_success', 'last20_offspring_success', 'last20_retained_success')):
        for seed in range(42, 47):
            group = [next(r for r in select(data['runs'], c) if r['seed'] == seed) for c in CONDITIONS]
            axes[j].plot(range(3), [100 * r[field] for r in group], color='#bdc9d2', lw=.8, zorder=1)
        for x, condition in enumerate(CONDITIONS):
            rows = select(data['runs'], condition)
            values = [100 * r[field] for r in rows]
            axes[j].scatter([x + (r['seed'] - 44) * .035 for r in rows], values,
                            color=COLORS[condition], s=40, zorder=3)
            axes[j].hlines(st.median(values), x - .2, x + .2, color='#152f43', lw=2)
        axes[j].set(xticks=range(3), xticklabels=['Original', 'Fixed', 'Conservative'],
                    ylim=(0, 105), ylabel='Completion (%)', title=('Whole population', 'New offspring', 'Retained individuals')[j])
        axes[j].grid(axis='y', alpha=.2)
    save(fig, folder, 'reproduction-retention')

    fig, ax = plt.subplots(figsize=(10, 5), constrained_layout=True)
    for seed, color in zip(range(42, 47), SEEDS):
        rows = [r for r in data['offspring'] if r['seed'] == seed]
        values = []
        for n in range(3):
            group = [r for r in rows if r['successful_parents'] == n]
            values.append(100 * sum(r['completed'] for r in group) / len(group) if group else np.nan)
        ax.plot(range(3), values, marker='o', color=color, label=f'Seed {seed}')
    ax.set(xticks=range(3), xticklabels=['Neither parent', 'One parent', 'Both parents'],
           ylabel='Offspring completing three laps (%)', ylim=(0, 100),
           title='Conservative runs: completion conditional on creating-parent outcomes')
    ax.grid(axis='y', alpha=.2); ax.legend(ncol=5, loc='upper left')
    save(fig, folder, 'parent-offspring')

    fig, axes = plt.subplots(2, 3, figsize=(15, 7.5), constrained_layout=True)
    fig.suptitle('Species count and genetic distance describe different kinds of spread', fontsize=16)
    for col, condition in enumerate(CONDITIONS):
        rows = select(data['generations'], condition)
        curve(axes[0, col], rows, 'species_count')
        axes[0, col].set(ylabel='Species', title=LABELS[condition], ylim=(0, max(3, max(r['species_count'] for r in rows) + 1)))
        curve(axes[1, col], rows, 'distance_mean')
        axes[1, col].axhline(2, color='#aa5648', ls='--', lw=1, label='Threshold 2.0')
        axes[1, col].set(ylabel='Mean pairwise genetic distance', ylim=(0, None))
        axes[1, col].legend(fontsize=8)
    save(fig, folder, 'species-diversity')

    fig, axes = plt.subplots(2, 3, figsize=(15, 7.5), constrained_layout=True)
    fig.suptitle('Stored network size during training\nCounts include genes that may not affect the evaluated outputs.', fontsize=16)
    for col, condition in enumerate(CONDITIONS):
        rows = select(data['generations'], condition)
        curve(axes[0, col], rows, 'hidden_mean')
        axes[0, col].set(title=LABELS[condition], ylabel='Mean stored hidden nodes', ylim=(0, None))
        curve(axes[1, col], rows, 'enabled_mean')
        axes[1, col].set(ylabel='Mean enabled connections', ylim=(0, 55))
    save(fig, folder, 'network-evolution')

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2), constrained_layout=True)
    fig.suptitle('Final-population structure: successes and failures within the same seed', fontsize=15)
    for ax, metric in zip(axes, ('hidden_nodes_median', 'enabled_connections_median')):
        for x, condition in enumerate(CONDITIONS):
            for seed in range(42, 47):
                group = [r for r in select(data['outcomes'], condition) if r['evaluations'] == 17500 and r['seed'] == seed]
                values = {r['completed']: r[metric] for r in group}
                if all(values.get(k) is not None for k in (False, True)):
                    ax.plot([x - .13, x + .13], [values[False], values[True]], color='#c5ccd4', lw=.8)
                for success, marker, offset in ((False, 'x', -.13), (True, 'o', .13)):
                    if values.get(success) is not None:
                        ax.scatter(x + offset + (seed - 44) * .015, values[success], marker=marker,
                                   color=COLORS[condition], s=32)
        ax.set(xticks=range(3), xticklabels=['Original', 'Fixed', 'Conservative'],
               ylabel=metric.replace('_median', '').replace('_', ' ').capitalize())
        ax.grid(axis='y', alpha=.2)
    fig.text(.01, -.025, 'Cross: median among failed members. Circle: median among successful members. Lines join one seed; empty subsets are omitted.')
    save(fig, folder, 'success-failure-structure')

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), constrained_layout=True)
    fig.suptitle('Spielberg pace: selected champions and successful final members', fontsize=16)
    for seed, color in zip(range(42, 47), SEEDS):
        champs = [next(r for r in select(data['champions'], c) if r['seed'] == seed) for c in CONDITIONS]
        axes[0].plot(range(3), [r['mean_lap_s'] if r['completed'] else np.nan for r in champs], marker='o', color=color, label=f'Seed {seed}')
    axes[0].set(ylabel='Selected champion mean lap (s)', xticks=range(3), xticklabels=['Original', 'Fixed', 'Conservative'])
    axes[0].legend(fontsize=8)
    for x, condition in enumerate(CONDITIONS):
        for row in select(data['pace'], condition):
            offset = (row['seed'] - 44) * .12
            if row['median_s'] is not None:
                axes[1].plot([x + offset] * 2, [row['fastest_s'], row['slowest_s']], color=COLORS[condition], lw=1)
                axes[1].scatter(x + offset, row['median_s'], color=COLORS[condition], s=25)
                axes[1].annotate(str(row['successes']), (x + offset, row['slowest_s']), xytext=(0, 4), textcoords='offset points', ha='center', fontsize=7)
    axes[1].set(ylabel='Successful final-population mean lap (s)', xticks=range(3), xticklabels=['Original', 'Fixed', 'Conservative'])
    for ax in axes:
        ax.grid(axis='y', alpha=.2)
    fig.text(.01, -.025, 'Right: line = fastest to slowest; dot = median; number = successful members out of 50. Failures have no completed-race pace.')
    save(fig, folder, 'pace-comparison')

    fig, axes = plt.subplots(3, 3, figsize=(16, 13), constrained_layout=True)
    ranks = ('Fastest successful champion', 'Middle-ranked successful champion', 'Slowest successful champion')
    for row, condition in enumerate(CONDITIONS):
        champs = sorted([c for c in select(data['champions'], condition) if c['completed']], key=lambda r: r['mean_lap_s'])
        for col, index in enumerate((0, (len(champs) - 1) // 2, len(champs) - 1)):
            c = champs[index]
            title = f'{LABELS[condition]} / seed {c["seed"]}\n{ranks[col]}: {c["mean_lap_s"]:.2f} s\n{c["effective_hidden"]} hidden, {c["effective_edges"]} evaluated edges'
            graph(axes[row, col], data['graphs'][c['run']], title)
    fig.suptitle('Effective champion networks, ranked among successful Spielberg seeds\nBlue/red edges: positive/negative weights. Conservative seed 44 failed and is shown separately. Middle rank is lower-middle for four successes.', fontsize=15)
    save(fig, folder, 'champion-topologies')

    fig, axes = plt.subplots(2, 1, figsize=(8, 9.5), constrained_layout=True)
    choices = [('fixed', 46), ('conservative', 44)]
    for ax, (condition, seed) in zip(axes, choices):
        c = next(r for r in select(data['champions'], condition) if r['seed'] == seed)
        outcome = f'{c["mean_lap_s"]:.2f} s mean lap' if c['completed'] else f'Failed off track: {100*c["progress"]:.2f}% progress'
        graph(ax, data['graphs'][c['run']], f'{LABELS[condition]} / seed {seed}\n{outcome}; {c["effective_hidden"]} hidden, {c["effective_edges"]} evaluated links', size=9)
    save(fig, folder, 'success-failure-topologies')

    # A full-size diagram for every champion avoids hiding the unselected seeds.
    for c in data['champions']:
        fig, ax = plt.subplots(figsize=(11, 8))
        pace = f'{c["mean_lap_s"]:.2f} s per lap' if c['completed'] else f'FAILED: {100*c["progress"]:.2f}% progress'
        graph(ax, data['graphs'][c['run']], f'{c["run"]}: {pace}', size=9)
        save(fig, output / 'topologies', c['run'].replace('/', '-'))

    fig, axes = plt.subplots(1, 3, figsize=(16, 6), constrained_layout=True)
    for ax, condition in zip(axes, CONDITIONS):
        counts = np.zeros((16, 3))
        group = select(data['champions'], condition)
        for c in group:
            g = data['graphs'][c['run']]
            for a, b, _ in g['edges']:
                if a in g['inputs'] and b in g['outputs']:
                    counts[g['inputs'].index(a), g['outputs'].index(b)] += 1
        image = ax.imshow(counts, vmin=0, vmax=5, cmap='Blues', aspect='auto')
        g = data['graphs'][group[0]['run']]
        ax.set(yticks=range(16), yticklabels=[g['input_labels'][str(k)] for k in g['inputs']],
               xticks=range(3), xticklabels=['steer', 'throttle', 'brake'], title=LABELS[condition])
    fig.colorbar(image, ax=axes, label='Champions containing direct edge (out of five)', shrink=.8)
    fig.suptitle('Shared labelled direct connections across seeds\nPresence is structural; it does not measure sensor importance or weight magnitude.', fontsize=15)
    save(fig, folder, 'direct-edge-frequency')
