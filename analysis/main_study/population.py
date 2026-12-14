"""Population analysis in four independently documented blocks.

Run from the project root. Choose a new output folder on each execution:
    .venv/bin/python analysis/main_study/population.py outputs/study-... --output analysis/reports/...

Source recordings are read only. This script does not train, load pickle genomes,
rerun physics, or treat evaluated individuals as independent seed replicates.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
import json
import platform
from pathlib import Path
import shlex
import shutil
import statistics as st
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from analysis.study import write_csv
from analysis.main_study.population_data import collect, CONDITIONS, LABELS, CHECKPOINTS, REASONS, file_hash as sha
from analysis.main_study import population_plots as plots

BLOCKS = ('01-record-audit', '02-completion-and-progress', '03-fitness-and-rewards', '04-failure-modes')
SOURCE_FILES = ['analysis/main_study/population.py', 'analysis/main_study/population_data.py',
                'analysis/main_study/population_plots.py', 'analysis/main_study/__init__.py',
                'analysis/first_look/first_look.py', 'analysis/study.py', 'analysis/__init__.py',
                'tests/test_population_analysis.py']


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def condition_rows(rows, condition):
    return [r for r in rows if (r['track'], r['algorithm']) == condition]


def fmt(value, digits=3):
    return 'n/a' if value is None else f'{value:.{digits}f}'


def spread(values, scale=1, digits=1):
    values = [v * scale for v in values if v is not None]
    return 'n/a' if not values else f'{st.median(values):.{digits}f} ({min(values):.{digits}f} to {max(values):.{digits}f})'


def report(path, title, sections):
    # Every block carries its own methods, evidence and limits. It can be read
    # alone, rather than relying on a final overview to explain the denominator.
    intro = [f'# {title}', '', 'Original population stage: 3 December 2026. Wording reviewed 14 December 2026.', '',
             'The [execution record](../REPRODUCE.md) identifies the data and command. Each condition has five independent training seeds. '
             'Population members and repeated elites are related measurements, not additional repeats.', '']
    path.write_text('\n'.join(intro + sections) + '\n', encoding='utf-8')


def audit_report(data, output):
    audit = data['audit']
    rows = [{'check': k, 'comparisons': v, 'failures': audit.failed[k]} for k, v in sorted(audit.checked.items())]
    write_csv(output / BLOCKS[0] / 'checks.csv', rows)
    write_csv(output / BLOCKS[0] / 'runs.csv', data['runs'])
    sections = ['## Question', '', 'Are the individual evaluation records internally consistent with the saved generation, species and champion summaries?', '',
                '## Method and reason', '',
                'I checked the frozen source and settings before calculating results. I then read one run at a time and reconciled its individual outcomes with the generation, species and champion summaries. The checks cover evaluation order, timing, rewards and the fixed architecture. Reading runs separately also keeps the original order needed to locate first success.', '',
                'Generation and species summaries were recomputed from individual evaluations. Integer counts and champion selection use exact comparisons. Recomputed floating-point aggregates use relative tolerance 1e-10 and absolute tolerance 1e-12. Reward components are checked against the frozen objective, including its fixed completion contribution of 2.', '',
                '## Results', '',
                f'{sum(r["evaluations"] for r in data["runs"]):,} evaluation rows across {len(data["runs"])} runs and {len(data["generations"]):,} complete populations were examined. '
                f'{sum(audit.checked.values()):,} accounting and consistency comparisons were made; {sum(audit.failed.values()):,} failed.', '',
                '| Check | Comparisons | Failures |', '| --- | ---: | ---: |']
    sections += [f'| {r["check"]} | {r["comparisons"]:,} | {r["failures"]} |' for r in rows]
    if audit.examples:
        sections += ['', '## Discrepancies', ''] + ['- ' + x for x in audit.examples]
    sections += ['', '## Interpretation and limits', '',
                 'The checked records agree with their summaries. This establishes consistent accounting and identity, but it does not validate the physics or show that the reward is optimal. A retained genome can appear in several generations. The same genome cannot appear twice in one evaluated generation.', '',
                 'The raw recordings do not have a pre-existing checksum for every evaluation file. This execution records their current SHA-256 hashes so later reruns can establish which exact inputs were used. Frozen source/configuration checks provide a separate link to the training manifest.', '',
                 '## Saved evidence', '', '`checks.csv` lists every check category; `runs.csv` identifies each run. Input hashes, copied analysis source and software versions are stored one folder above this report.']
    report(output / BLOCKS[0] / 'REPORT.md', 'Block 1 Record reconciliation', sections)


def completion_report(data, output):
    folder = output / BLOCKS[1]
    fields = ['run', 'track', 'algorithm', 'seed', 'evaluations', 'generation', 'success_count', 'success_rate',
              'lap1_rate', 'lap2_rate', 'lap3_rate', 'progress_mean', 'progress_median', 'progress_q1', 'progress_q3']
    write_csv(folder / 'checkpoints.csv', [{k: r[k] for k in fields} for r in data['checkpoints']])
    write_csv(folder / 'first-success-and-endpoints.csv', data['runs'])
    sections = ['## Question', '', 'Does improvement reach the whole population, and how early does the first successful driver appear?', '',
                '## Method and reason', '',
                'For each complete population of fifty, I counted members reaching one, two and three laps and summarised their validated progress. Progress is divided by the full three-lap distance, so one lap is about one third of the target. Each point describes the population evaluated at that stage.', '',
                'Curves retain each seed. The black curve is the pointwise median of five seed-level values, not the trajectory of a particular run. Tables show the median and minimum-to-maximum range across five runs. The first-success event is the one-based serial evaluation position, verified against the generation ordering. The last-20-generation mean is an exploratory stability description, not a convergence test.', '',
                '## Results', '', '| Condition | First success, evaluations | Final three-lap completion, % | Last 20 generations, % | Final median progress, % |',
                '| --- | --- | --- | --- | --- |']
    for c, label in zip(CONDITIONS, LABELS):
        group = condition_rows(data['runs'], c)
        sections.append(f'| {label} | {spread([r["first_success_evaluations"] for r in group], digits=0)} | '
                        f'{spread([r["final_success_rate"] for r in group], 100)} | {spread([r["last20_success_rate"] for r in group], 100)} | '
                        f'{spread([r["final_progress_median"] for r in group], 100)} |')
    sections += ['', '![Three-lap completion by run](completion.png)', '', '![Median population progress by run](progress.png)', '',
                 '![Lap milestones](lap-milestones.png)', '', '![First successful evaluation](first-success.png)', '',
                 '## Checkpoints', '',
                 'Values below summarise five run-level rates or five population medians. The 50-evaluation row describes the initial population.', '',
                 '| Condition | Evaluations | Three-lap completion, median (range), % | Median progress, median (range), % |', '| --- | ---: | --- | --- |']
    for c, label in zip(CONDITIONS, LABELS):
        for budget in CHECKPOINTS:
            group = [r for r in condition_rows(data['checkpoints'], c) if r['evaluations'] == budget]
            sections.append(f'| {label} | {budget:,} | {spread([r["success_rate"] for r in group], 100)} | {spread([r["progress_median"] for r in group], 100)} |')
    sections += ['', '## Interpretation', '']
    for c, label in zip(CONDITIONS, LABELS):
        group = condition_rows(data['runs'], c)
        improved = sum(r['final_progress_median'] > r['initial_progress_median'] for r in group)
        sections.append(f'{label}: the final population median progress exceeded its initial value in {improved}/5 runs. '
                        f'The median three-lap completion at the final generation was {100 * st.median(r["final_success_rate"] for r in group):.1f}%, '
                        f'compared with {100 * st.median(r["initial_success_rate"] for r in group):.1f}% initially. '
                        f'The final-20-generation mean completion had a median of {100 * st.median(r["last20_success_rate"] for r in group):.1f}% across runs.')
        sections.append('')
    sections += ['All twenty selected champions completed their own training task, but a champion is an extreme selected observation. The completion curves and progress medians describe how limited or widespread that success is within the population. Early first success alone cannot establish that later offspring are reliable.', '',
                 f'Across the twenty runs, first success occurred between {min(r["first_success_evaluations"] for r in data["runs"]):,} and '
                 f'{max(r["first_success_evaluations"] for r in data["runs"]):,} evaluations. By contrast, the final condition medians of population progress lie between '
                 f'{100 * min(st.median(r["final_progress_median"] for r in condition_rows(data["runs"], c)) for c in CONDITIONS):.1f}% and '
                 f'{100 * max(st.median(r["final_progress_median"] for r in condition_rows(data["runs"], c)) for c in CONDITIONS):.1f}% of the full target. '
                 'The centre improved from the initial near-zero values, but typical final-population progress remained far below one complete lap. The evidence supports finding successful controllers while retaining a largely unsuccessful evaluated population.', '',
                 '## Limits and next block', '',
                 'No confidence interval or significance claim is inferred from individual evaluation rows. Elites can be evaluated repeatedly. Progress does not measure racing-line quality, and it does not locate failures. The next block examines fitness distributions and which reward components account for score changes.']
    report(folder / 'REPORT.md', 'Block 2 Population completion and progress', sections)


def fitness_report(data, output):
    folder = output / BLOCKS[2]
    fields = ['run', 'track', 'algorithm', 'seed', 'evaluations', 'fitness_mean', 'fitness_median', 'fitness_q1', 'fitness_q3',
              'fitness_max', 'best_so_far', 'best_median_gap', 'progress_mean', 'completion_bonus_mean', 'time_bonus_mean',
              'speed_bonus_mean', 'overlap_penalty_mean', 'success_count', 'successful_lap_median_s', 'successful_flying_lap_median_s']
    write_csv(folder / 'fitness-and-components.csv', [{k: r[k] for k in fields} for r in data['checkpoints']])
    sections = ['## Question', '', 'Does the population centre improve with the champion, and which recorded rewards contribute to its score?', '',
                '## Method and reason', '',
                'I recalculated the fitness mean, median and inclusive quartiles within each population. Each seed has its own panel. Its shaded band contains the middle half of that population and does not show uncertainty across seeds. I draw generation best and all-time best separately.', '',
                'For the component figure I averaged each contribution over 50 evaluated individuals, then averaged those run-level means across five seeds. The completion contribution is derived as twice the three-lap success rate. Pedal overlap is a positive recorded penalty and is plotted as a negative contribution. The record audit verifies that the components reconstruct total fitness.', '',
                'Completed-run mean lap times include the standing-start lap. Population pace is conditional on successful members of the final generation; it is not the pace of the failures or a sample of independent repeats.', '',
                '## Results', '',
                '| Condition | Initial median fitness | Final median fitness | Final generation best | Final best minus median |',
                '| --- | --- | --- | --- | --- |']
    for c, label in zip(CONDITIONS, LABELS):
        group = condition_rows(data['runs'], c)
        sections.append(f'| {label} | {spread([r["initial_fitness_median"] for r in group], digits=3)} | '
                        f'{spread([r["final_fitness_median"] for r in group], digits=3)} | '
                        f'{spread([r["final_fitness_best"] for r in group], digits=3)} | '
                        f'{spread([r["final_fitness_best"]-r["final_fitness_median"] for r in group], digits=3)} |')
    sections += ['', 'Table entries are medians and ranges across five runs, within each circuit/algorithm condition.', '',
                 '![Fitness distributions for every run](fitness-by-seed.png)', '', '![Population mean reward contributions](reward-components.png)', '',
                 '## Final population mean contributions', '',
                 '| Condition | Mean fitness | Progress | Completion | Time | Speed | Overlap subtracted |',
                 '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for c, label in zip(CONDITIONS, LABELS):
        group = [r for r in condition_rows(data['checkpoints'], c) if r['evaluations'] == 17500]
        values = [st.mean(r[k] for r in group) for k in ('fitness_mean', 'progress_mean', 'completion_bonus_mean', 'time_bonus_mean', 'speed_bonus_mean', 'overlap_penalty_mean')]
        sections.append('| ' + label + ' | ' + ' | '.join(f'{v:.5g}' for v in values) + ' |')
    sections += ['', 'These are equal-weight means of five run means, not medians. They retain the additive reward accounting.', '',
                 '## Champion and successful population pace', '',
                 '| Run | Final population completing task | Successful population median lap, s | Selected champion mean lap, s |',
                 '| --- | ---: | ---: | ---: |']
    sections += [f'| {r["run"]} | {r["final_successful_count"]}/50 | {fmt(r["final_successful_lap_median_s"], 2)} | {fmt(r["champion_lap_s"], 2)} |' for r in data['runs']]
    sections += ['', '## Interpretation and limits', '',
                 'Finishing the task adds a large completion contribution to fitness. A few successful drivers can therefore lift the mean while the median barely changes. The seed curves show how this score gap develops; the completion curves show how many individuals actually solve the task.', '',
                 'A small speed contribution is not evidence that the controller ignores speed, and the reward breakdown does not isolate a causal effect of a weight. Time reward is conditional on finishing. Faster conditional lap times are not an improvement in reliability unless the completion fraction also supports that reading.', '',
                 'Raw fitness and lap seconds are not used to rank different circuits. The reports describe the frozen objective; they do not justify changing reward settings after observing these results.']
    sections += ['', '## Size of the recorded contributions', '']
    for c, label in zip(CONDITIONS, LABELS):
        group = [r for r in condition_rows(data['checkpoints'], c) if r['evaluations'] == 17500]
        total = st.mean(r['fitness_mean'] for r in group)
        sections += [f'{label}: the derived completion contribution accounts for '
                     f'{100 * st.mean(r["completion_bonus_mean"] for r in group) / total:.1f}% of the final population mean fitness; '
                     f'the explicit speed contribution accounts for {100 * st.mean(r["speed_bonus_mean"] for r in group) / total:.1f}%.', '']
    sections += ['These are arithmetic shares of mean fitness, not causal estimates. Validated progress, completion and time rewards are related to the same driving outcome. They cannot be treated as independent experimental treatments.']
    report(folder / 'REPORT.md', 'Block 3 Population fitness and reward accounting', sections)


def failure_report(data, output):
    folder = output / BLOCKS[3]
    observed = [reason for reason in REASONS if any(g[f'reason_{reason}_count'] for g in data['generations'])]
    table = []
    for row in data['checkpoints']:
        failed = row['evaluated'] - row['success_count']
        for reason in observed:
            count = row[f'reason_{reason}_count']
            table.append({**{k: row[k] for k in ('run', 'track', 'algorithm', 'seed', 'evaluations')},
                          'reason': reason, 'count': count, 'population_denominator': row['evaluated'],
                          'population_fraction': count / row['evaluated'], 'failure_denominator': failed,
                          'fraction_among_failures': count / failed if failed and reason != 'completed' else None})
    write_csv(folder / 'termination-checkpoints.csv', table)
    sections = ['## Question', '', 'Which outcomes still limit the population after learning, and how do they change from the initial population?', '',
                '## Method and reason', '',
                'I counted how every evaluated episode ended and checked those counts against the recorder. For each curve I average five run-level fractions, including completed episodes in the denominator. The final-population figure shows each seed, so differences between runs remain visible.', '',
                'The CSV additionally gives a failure-only denominator. Successful episodes are excluded from that denominator and their failure-only fraction remains undefined. Missing categories are not silently treated as missing records: every evaluation must have one recognised terminal reason.', '',
                '## Final population results', '',
                '| Condition | ' + ' | '.join(r.replace('_', ' ') for r in observed) + ' |',
                '| --- | ' + ' | '.join('---' for _ in observed) + ' |']
    for c, label in zip(CONDITIONS, LABELS):
        final = [r for r in condition_rows(data['generations'], c) if r['evaluations'] == 17500]
        sections.append('| ' + label + ' | ' + ' | '.join(spread([r[f'reason_{reason}_rate'] for r in final], 100) for reason in observed) + ' |')
    sections += ['', 'Each cell is the median and range across five run-level population percentages. Medians of categories need not sum to 100%; the mean fractions in the stacked figure do.', '',
                 '![Outcome fractions through evolution](termination-curves.png)', '', '![Final outcomes by seed](final-outcomes-by-seed.png)', '',
                 '## Initial and final dominant failures', '',
                 '| Condition | Initial dominant failure | Initial fraction of population, % | Final dominant failure | Final fraction of population, % | Final fraction among failures, % |',
                 '| --- | --- | ---: | --- | ---: | ---: |']
    for c, label in zip(CONDITIONS, LABELS):
        initial = [r for r in condition_rows(data['generations'], c) if r['evaluations'] == 50]
        final = [r for r in condition_rows(data['generations'], c) if r['evaluations'] == 17500]
        candidates = [r for r in observed if r != 'completed']
        a = max(candidates, key=lambda reason: st.mean(r[f'reason_{reason}_rate'] for r in initial))
        b = max(candidates, key=lambda reason: st.mean(r[f'reason_{reason}_rate'] for r in final))
        conditionals = [r[f'reason_{b}_count'] / (r['evaluated'] - r['success_count']) for r in final if r['evaluated'] != r['success_count']]
        sections.append(f'| {label} | {a} | {100 * st.mean(r[f"reason_{a}_rate"] for r in initial):.1f} | {b} | '
                        f'{100 * st.mean(r[f"reason_{b}_rate"] for r in final):.1f} | {100 * st.mean(conditionals):.1f} |')
    sections += ['', 'This last table uses the mean across runs and chooses the dominant category using that mean. Failure-only means exclude any run with no failures; all denominators are retained in the CSV.', '',
                 '## Interpretation and limits', '',
                 'The common ending changes from stalling initially to leaving the road later. Off-track outcomes account for about half of each final population on average. These records show how an episode ended; they do not identify which steering or pedal decision caused the departure.', '',
                 'An off-track outcome identifies the recorded terminal condition, not the precise cause of the driving mistake. Invalid progress is a gate/progress validation outcome and is kept as its own category. It must not be relabelled as a crash or automatically removed.', '',
                 'The population records do not contain every driving trajectory, tyre-force history or failure coordinate. This block cannot locate all failures on the circuit or establish whether steering, braking or grip caused them. Saved champions and transfer trajectories can support the later spatial analysis.', '',
                 '## Next analysis', '',
                 'The December 14 research analysis now connects these results to reproduction, species, effective topology and the fixed-topology comparison. Detailed geometric and spatial interpretation of the original transfer tests remains separate work.']
    report(folder / 'REPORT.md', 'Block 4 Population failure modes', sections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--output', type=Path, required=True, help='New report directory; never overwrite a previous execution')
    parser.add_argument('--previous', type=Path, help='Optional previous execution: require identical derived generation and checkpoint-individual tables')
    args = parser.parse_args()
    batch, output = args.batch.resolve(), args.output.resolve()
    if output == batch or batch in output.parents:
        parser.error('Report folder must be outside the source training batch.')
    output.mkdir(parents=True, exist_ok=False)
    for block in BLOCKS: (output / block).mkdir()
    (output / 'reproduce/code').mkdir(parents=True)
    started = datetime.now(timezone.utc).isoformat()
    command = shlex.join([sys.executable, *sys.argv])
    log_path = output / 'RUN.log'
    def log(message):
        print(message, flush=True)
        with log_path.open('a', encoding='utf-8') as handle: handle.write(message + '\n')
    sources = {}
    for relative in SOURCE_FILES:
        path = ROOT / relative
        destination = output / 'reproduce/code' / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        sources[relative] = sha(path)
    metadata = {'started_utc': started, 'command': command, 'working_directory': str(ROOT), 'source_batch': str(batch),
                'versions': {'python': platform.python_version(), **{p: version(p) for p in ('numpy', 'matplotlib')}},
                'analysis_source_sha256': sources, 'status': 'running'}
    dump(output / 'RUN.json', metadata)
    (output / 'REPRODUCE.md').write_text('# Reproduce the population analysis\n\n'
        'Exact analysis command, executed from the project root:\n\n```sh\n' + command + '\n```\n\n'
        'Use a new `--output` folder when repeating the command. Previous reports are never overwritten.\n\n'
        'Focused calculation tests:\n\n```sh\n.venv/bin/python -m unittest tests.test_population_analysis\n```\n\n'
        'The commented Python source and tests are copied under `reproduce/code/`. The same source lives in `analysis/main_study/`. '
        '`RUN.json` records its hashes, runtime versions and all input-file hashes; `RUN.log` records progress. '
        'Derived generation tables can be compared on rerun without loading genomes or running the simulator.\n\n'
        'Methods and interpretation are in the four block reports. This execution is a population analysis, not a new experiment or a preregistration.\n', encoding='utf-8')
    log('Block 1: reconcile frozen metadata and individual population records.')
    data = collect(batch, log)
    metadata['inputs_sha256'] = data['input_hashes']
    metadata['checks'] = dict(data['audit'].checked)
    metadata['failed_checks'] = dict(data['audit'].failed)
    audit_report(data, output)
    if data['audit'].failed:
        metadata.update(status='failed_audit', finished_utc=datetime.now(timezone.utc).isoformat())
        dump(output / 'RUN.json', metadata)
        raise RuntimeError('Record reconciliation failed; inspect block 1 before interpreting the data.')
    write_csv(output / 'generations.csv', data['generations'])
    write_csv(output / 'checkpoint-individuals.csv', data['distributions'])
    if args.previous:
        metadata['previous_execution'] = str(args.previous.resolve())
        metadata['same_derived_tables_as_previous'] = all(sha(output / name) == sha(args.previous / name)
                                                        for name in ('generations.csv', 'checkpoint-individuals.csv'))
        if not metadata['same_derived_tables_as_previous']:
            raise RuntimeError('Derived numeric tables differ from the previous execution; investigate before reporting.')
    plots.setup()
    log('Block 2: current-population completion, progress and first-success events.')
    plots.population_curves(data['generations'], 'success_rate', 'Three-lap success across the population', 'Population completing three laps (%)', output / BLOCKS[1] / 'completion.png')
    plots.population_curves(data['generations'], 'progress_median', 'How far does the median individual drive?', 'Median progress towards three laps (%)', output / BLOCKS[1] / 'progress.png')
    plots.milestones(data['generations'], output / BLOCKS[1] / 'lap-milestones.png')
    plots.first_success(data['runs'], output / BLOCKS[1] / 'first-success.png')
    completion_report(data, output)
    log('Block 3: within-population fitness spread and additive reward contributions.')
    plots.fitness(data['generations'], output / BLOCKS[2] / 'fitness-by-seed.png')
    plots.rewards(data['checkpoints'], output / BLOCKS[2] / 'reward-components.png')
    fitness_report(data, output)
    log('Block 4: recorded termination categories with population and failure-only denominators.')
    plots.failures(data['generations'], output / BLOCKS[3] / 'termination-curves.png', output / BLOCKS[3] / 'final-outcomes-by-seed.png')
    failure_report(data, output)
    # A second hash pass detects changes to inputs during this execution.
    changed = [p for p in data['input_paths'] if sha(p) != metadata['inputs_sha256'][str(p.relative_to(batch))]]
    if changed: raise RuntimeError(f'Source records changed during analysis: {changed}')
    metadata.update(status='complete', finished_utc=datetime.now(timezone.utc).isoformat(), inputs_unchanged=True)
    dump(output / 'RUN.json', metadata)
    lines = ['# Population analysis', '', 'Original population stage: 3 December 2026. Prose reviewed 14 December; execution timestamps are in RUN.json. Read the blocks in this order:', '']
    lines += [f'{i}. [{title}]({block}/REPORT.md)' for i, (block, title) in enumerate(zip(BLOCKS,
              ['Record reconciliation', 'Completion and progress', 'Fitness and reward accounting', 'Failure modes']), 1)]
    lines += ['', 'The reports contain the methods, figures, computed tables, interpretation and limitations for each block.', '',
              'See [reproducibility details](REPRODUCE.md) for the exact command, code copies, tests and input hashes. '
              'The shared `generations.csv` contains the derived complete-population summaries. `checkpoint-individuals.csv` contains only the agreed checkpoint populations, including the initial population.', '',
              'This execution covers the original four population blocks. The separate December 14 research analysis adds reproduction, species, effective topology and the paired algorithm comparison. Spatial transfer interpretation remains unfinished.']
    lines += ['', '## Population findings', '',
              f'The audit reconciled {sum(r["evaluations"] for r in data["runs"]):,} evaluations and {len(data["generations"]):,} complete populations with no failed checks. '
              'First successful drivers appeared early, but final-generation success remained a minority. The final condition medians of three-lap completion were:', '']
    for c, label in zip(CONDITIONS, LABELS):
        group = condition_rows(data['runs'], c)
        lines.append(f'- {label}: {spread([r["final_success_rate"] for r in group], 100)}%.')
    lines += ['', 'All conditions show a large gap between the population centre and the selected champion. Off-track endings became the dominant recorded failure category. '
              'These results motivate examining species and genetic diversity before attributing the pattern to any particular NEAT operator.']
    (output / 'REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    log(f'Complete: {output / "REPORT.md"}')


if __name__ == '__main__':
    main()
