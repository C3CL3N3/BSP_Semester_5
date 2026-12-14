"""Build research notes from the checked result tables.

This changes presentation only. It starts no analysis, training or simulation.
The recorded measurements stay unchanged. Publication is a separate Git action.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import os

ROOT = Path(__file__).resolve().parents[2]


def load(path):
    with path.open(newline='') as handle:
        return list(csv.DictReader(handle))


def number(value, digits=2):
    return 'no completed time' if value in ('', None) else f'{float(value):.{digits}f}'


def escape(text):
    chars = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
             '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}'}
    return ''.join(chars.get(c, c) for c in str(text))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'analysis/research')
    parser.add_argument('--output', type=Path, default=ROOT / 'analysis/research')
    parser.add_argument('--compiler', type=Path)
    parser.add_argument('--overwrite', action='store_true', help='Revise this local draft in place')
    args = parser.parse_args(argv)
    source, output = args.source.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=args.overwrite)
    files = ('condition-summary.csv', 'runs.csv', 'champions.csv', 'parent-outcomes.csv',
             'paired-differences.csv', 'pace.csv', 'checks.json')
    hashes = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in files}
    summaries, runs = load(source / files[0]), load(source / files[1])
    champions, parents, pairs, pace = (load(source / name) for name in files[2:6])
    spielberg = {r['condition']: r for r in summaries if r['track'] == 'spielberg'}
    assert len(runs) == 25 and sum(int(r['evaluations']) for r in runs) == 437500
    assert int(spielberg['conservative']['successful_champions']) == 4
    assert not json.loads((source / 'checks.json').read_text())['failed']
    blocks = []
    def heading(value): blocks.append(('heading', value))
    def bullets(*values): blocks.append(('bullets', values))
    def paragraph(value): blocks.append(('paragraph', value))
    def table(headers, values): blocks.append(('table', (headers, values)))
    def figure(name, caption):
        target = output / 'figures'
        target.mkdir(exist_ok=True)
        for suffix in ('.pdf', '.png'):
            original, destination = source / 'figures' / (name + suffix), target / (name + suffix)
            if original.resolve() != destination.resolve():
                shutil.copy2(original, destination)
        blocks.append(('figure', (name, caption)))

    paragraph('14 Dec 2026. Working notes from the recorded results. The conservative runs were added after looking at the original study, so this part is exploratory.')
    heading('numbers first')
    bullets('original study: 20 runs. Full NEAT on Spielberg, Monza, Budapest, five seeds each. Then five fixed-topology Spielberg runs.',
            'new conservative run: Spielberg only, seeds 42 to 46. Fresh populations, no old champion loaded.',
            '50 individuals, 350 evaluated generations, 17,500 evaluations per run. Target = 3 laps.',
            'so 25 runs now, 437,500 evaluations and 8,750 complete populations.',
            'all five conservative jobs finished their budget. But only 4/5 found a driver that finishes the circuit. Seed 44 never completed one lap.')
    paragraph('All training budgets finished. Successful driving was found in 24 of the 25 runs; conservative seed 44 used the full budget without solving the task.')

    heading('what was checked')
    bullets('same Spielberg car, track, observations, physics and reward across the three conditions. Episode cap 1,740 simulated seconds.',
            'the initial population hashes match for the same seeds. First 50 recorded outcomes also match exactly.',
            'checked individual rows against population/species summaries, lap timing, rewards and saved champions. No discrepancies in the checks.',
            'input hashes before and after the analysis match. The raw recordings were not changed.',
            'this checks record consistency. It does not show the car model is physically calibrated.')
    paragraph('Independent repeats = five seeds per condition. Not 437,500 independent samples. Elites repeat, generations are related and three laps of one controller are not three new experiments.')

    heading('reproduction / did the population gain knowledge?')
    paragraph('The population did improve, and the original experiment found a successful champion in every run. The weaker part was how often a new individual could still drive properly after reproduction.')
    bullets('NEAT here: no gradient descent and no learning during the episode. Weights and structure change between generations.',
            'within each surviving species: keep 2 elites unchanged; choose parents from the best 20%, rounded up, at least two where available.',
            'parents sampled uniformly in this pool, with replacement. So the same individual can be both parents.',
            'child = crossover, then mutation. A successful parent does not guarantee a successful child.',
            'if only one species of 50: 10 possible parents, 2 retained individuals, 48 new children. With more species this is done separately per species.',
            'species allocation uses normalised mean fitness. Stagnation uses the species maximum here, with the best two species protected.')
    paragraph('For old runs I can separate retained IDs from new IDs. There is no parent log there. New conservative runs have parent IDs, which is usefull to check actual parent/child outcomes. Old parent IDs on a retained genome still describe its original birth, not a new child.')
    table(['Spielberg condition', 'last-20 population %', 'last-20 offspring %', 'retained / 50'],
          [[label, number(100*float(spielberg[c]['last20_success_median']), 1),
            number(100*float(spielberg[c]['last20_offspring_median'])), number(spielberg[c]['last20_retained_median'], 1)]
           for c, label in [('full', 'original full'), ('fixed', 'fixed'), ('conservative', 'conservative')]])
    paragraph('These numbers: first average the last 20 generations within each seed, then take the median of those five run values. Not the completion rate of just the final generation.')
    paragraph('Conservative has fewer elite copies, not more. So the higher offspring success cannot be explained by just copying more winners. But it is still mostly an unsuccessful population, and one whole seed never solves it.')
    figure('population-summary', 'Spielberg population and offspring completion. Each line = pointwise median across five seeds. The full report keeps the individual seed curves too.')

    heading('parents that already succeed')
    table(['seed', 'children, both parent slots successful', 'children successful', '% successful'],
          [[r['seed'], r['offspring'], r['successful_offspring'],
            number(100*float(r['success_rate'])) if r['success_rate'] else 'not defined']
           for r in parents if r['successful_parent_slots'] == '2'])
    bullets('this uses all post-initial generations, not only the last 20.',
            'includes self-crosses. Children of the same parents are related observations, not independent seed repeats.',
            'seed 44 has no successful parents. Its empty category is not a measured 0% transmission rate.',
            'even with both parents successful, lots of children fail. So inheriting genes and inheriting the full driving behaviour are different things.')
    figure('parent-offspring', 'Offspring completion grouped by the creating parents\' outcomes. Each curve is one conservative seed, using all post-initial generations. Categories without children have no measured rate.')

    heading('mutation and inherited behaviour')
    bullets('original weight mutation: perturb or replace an expected 43.2 of the initial 48 weights per child mutation. Conservative: 12.48.',
            'this is from configuration probabilities. It is not a count of the actual changes in every trained child.',
            'original structural settings give 84% nominal chance of at least one add/delete attempt. New settings choose at most one, probabilities sum to 0.14. An attempt can fail.',
            'possible problem: coordinated steering/throttle/brake behaviour gets disturbed. Crossover can also mix coordinated parameters.',
            'several mutation settings change together, so the comparison measures the combined profile rather than the separate effect of weight mutation, structural mutation or crossover.',
            'earlier mutation-only check: 2/24 reference children completed vs 11/24 conservative, from three selected successful parents. This was a small development diagnostic, not five training repeats.')
    paragraph('Smaller changes preserve useful behaviour more often in several seeds. In seed 44, the search remains around a policy that fails. The two outcomes show the retention and exploration sides of the same strategy.')

    heading('where conservative gets stuck')
    table(['seed', 'first success, evaluation', 'final-20 population completion %', 'training hours'],
          [[r['seed'], r['first_success'] or 'not reached', number(100*float(r['last20_success']), 1), number(r['hours'])]
           for r in runs if r['condition'] == 'conservative'])
    bullets('all five conservative runs stayed in one species for all 350 generations.',
            'original full Spielberg runs reached 4 or 5 species; fixed reached 3 to 5.',
            'every final conservative pair is below compatibility threshold 2. Final mean distances about 0.22 to 0.39.',
            'one species does not mean the networks are identical. There is still different weights, structures and outcomes.',
            'top two species are protected from stagnation removal. With only one, that group cannot be removed by stagnation. Seed 44 keeps the best available policy, even though it fails.',
            'smaller changes and low genetic spread go together with limited exploration in seed 44. Threshold stays at 2 in this follow-up, so its separate effect is not measured.')
    figure('species-diversity', 'Species counts and mean pairwise genetic distances on Spielberg. Thin curves show seeds; the dark curve is their pointwise median. The threshold is a reference for the distance scale, while assignment uses species representatives.')
    paragraph('Compute note: 54.52 summed training process-hours for the five conservative runs. Not calendar queue duration, since up to three jobs ran together. Short failed episodes are cheaper, so a quickly finished seed is not necessarily a good result. Final replay/baseline work is outside the training time.')

    heading('fixed topology - why better here?')
    table(['seed', 'original full lap s', 'fixed lap s', 'conservative lap s'],
          [[seed,
            number(next(r['reference_lap_s'] for r in pairs if r['seed'] == str(seed) and r['comparison'] == 'fixed')),
            number(next(r['compared_lap_s'] for r in pairs if r['seed'] == str(seed) and r['comparison'] == 'fixed')),
            number(next(r['compared_lap_s'] for r in pairs if r['seed'] == str(seed) and r['comparison'] == 'conservative'))]
           for seed in range(42, 47)])
    paragraph('Fixed topology gives a faster champion in four of the five original matched Spielberg pairs. Seed 45 favours full NEAT. For this task and evaluation budget, the direct fixed network is a competitive baseline.')
    bullets('fixed network: 16 inputs, 3 sigmoid outputs, no hidden nodes, all 48 direct input-output links. Only weights/biases evolved; structure and enabled-state mutation disabled.',
            'full NEAT starts with the SAME architecture. So it did not fail to discover that topology. It did not find the same useful parameter combination in its search.',
            'inputs already give heading error, offset, boundary rays, speed/yaw and map lookahead. Direct feedback can work with these features. Not learning from raw camera images.',
            'possible benefit of fixed: keep all direct routes while tuning weights. Full NEAT also changes/disables/deletes them and may spend evaluations repairing behaviour.',
            'this is a possible search-cost explanation, not a causal result for one operator. Fixed also freezes enabled states, not just hidden-node additions.',
            'all four successful conservative champions are faster than their matched original full champion. Conservative seed 44 has no completed time, giving four successful seeds compared with five under original full NEAT.')
    figure('pace-comparison', 'Left: selected-champion mean lap by seed. The missing conservative time belongs to failed seed 44. Right: fastest-to-slowest range and median among successful final-population members, with successful counts out of 50.')

    heading('topology: counts vs what actually runs')
    bullets('stored hidden nodes and enabled links can overstate the network evaluated by the feed-forward builder. Some genes are unused.',
            'checked the actual builder, including bias-only nodes. A zero-weight edge still counts as a structural edge, not proof the sensor matters.',
            'original Spielberg champions: 4/5 have no effective hidden nodes, the fifth has two.',
            'all five fixed champions have the same direct 48-link graph. But lap times still go from 148.85 to 273.49 s. So weights matter a lot, not just topology.',
            'conservative champions have zero to four effective hidden nodes. Successful ones do not all have one common size.',
            'failed seed 44: two stored hidden nodes but one evaluated; 26 enabled links but 24 evaluated. Still only 3.60% validated progress of the three-lap target, ending off track.',
            'for most other failed individuals the saved records contain sizes and outcomes, without the full genome. Their comparisons therefore use size distributions rather than exact topology diagrams.',
            'cross-seed comparison uses labelled direct edges. Hidden node IDs from independent runs are not matching biological labels. No graph-isomorphism or sensor-ablation claim.')
    figure('success-failure-topologies', 'One successful selected controller and the failed conservative seed 44. Blue/red = positive/negative weight. Only used inputs are shown. Two examples only, not a test of the effect of network size.')
    figure('champion-topologies', 'Effective networks ranked by successful champion mean lap within each Spielberg condition. With four conservative successes, the middle-ranked example is the lower-middle actual controller. Blue/red edges show weight sign; unused inputs are omitted.')

    heading('best / median / worst time - three different questions')
    paragraph('1) Across the selected champions from different seeds. Use mean of the three laps for each champion first, then compare those means:')
    table(['condition', 'solved', 'best s', 'median s', 'worst s'],
          [[r['track'] + ' ' + r['condition'], r['successful_champions'] + '/' + r['seeds'],
            number(r['lap_best_s']), number(r['lap_median_s']), number(r['lap_worst_s'])] for r in summaries])
    paragraph('Conservative median time uses the four successful seeds; seed 44 has no completed-race time. I compare raw lap times within the same circuit.')
    paragraph('2) Within one selected champion: best, median and worst of its three laps. Main mean includes the standing start; laps 2 and 3 give a secondary pace description. Those three laps are still one episode.')
    paragraph('3) Within the final population: fastest, median and slowest successful member, with its successful count out of 50 next to it. Failed-attempt duration is not a lap time.')
    table(['Spielberg seed 46', 'successes / 50', 'fastest mean s', 'median mean s', 'slowest mean s'],
          [[r['condition'], str(r['successes']) + '/50', number(r['fastest_s']), number(r['median_s']), number(r['slowest_s'])]
           for r in pace if r['track'] == 'spielberg' and r['seed'] == '46'])
    paragraph('The complete per-run tables remain in the checked analysis: champions.csv has each champion\'s three-lap summaries, pace.csv has final-population ranges. The champion is selected by total fitness, not by a separate fastest-lap test.')

    heading('speed and reward')
    bullets('fitness = validated progress fraction + 2 if completed + time bonus + speed bonus - pedal overlap penalty.',
            'time bonus for completed episodes = 2*150 / (150 + mean lap time). Explicit speed weight 0.25, overlap weight 0.05.',
            'the completion reward lets a successful minority lift the mean while the median remains low. The completion, mean-fitness and median-fitness records describe these different parts of the population.',
            'fastest selected Spielberg champion: fixed seed 46, mean lap 148.85 s. Mean throttle command 0.807; brake above 0.10 in about 48.2% of action samples.',
            'failed conservative seed 44: mean throttle 0.875, almost no braking, off track. More throttle alone clearly is not enough.',
            'these are action commands. Not tyre forces or measured acceleration, and not a proof of the physical cause of failure.')

    heading('what the results show')
    paragraph('The original population gained some useful behaviour, but new children were unreliable. Conservative changes improve retention in several seeds without extra elite copies. At the same time genetic spread gets much lower and one seed never finds a solution. So there is a balance between preserving a policy and exploring for a new one.')
    paragraph('Fixed topology performs well with the supplied geometric features. The fastest fixed controller and the sparse full-NEAT champions both show that useful driving is possible without hidden nodes. Their different weights and driving actions still produce very different times.')

    heading('scope and remaining work')
    bullets('five seeds per condition only. The new settings were chosen after inspecting the original results.',
            'cannot isolate each mutation operator. No original creating-parent log; no whole-population genome checkpoints.',
            'simulation is deterministic and has ideal geometric observations. Car parameters are demonstration assumptions, not a calibrated race car.',
            'the original transfer study did 20 exact own-circuit checks and 40 cross-circuit tests. This draft adds no new transfer episodes.',
            'conservative champions have NOT been tested on other circuits. Geometry/spatial explanation of the original transfer results still remains.',
            'possible next question: separate parameter mutation, structure mutation and crossover. Also consider how to keep exploration after successful behaviour becomes easier to retain. These are ideas, not new experiments already performed.')

    heading('where to find the evidence')
    bullets('main data: outputs/study-20261126-053354-965748Z',
            'new data: outputs/conservative-spielberg-20261210-125759-626255Z',
            'full analysis: analysis/main_study/evolution.py; EVIDENCE.json identifies the published execution, with detailed per-run exports under analysis/reports/',
            'methods/code checks, file hashes and exact source copies are saved with that execution. No new training or simulator episodes were needed for this draft.',
            'NEAT rules checked against the installed neat-python 2.0.0 source. The draft keeps the same results; only presentation changed.')

    markdown = ['# analysis notes - draft', '']
    tex = [r'\documentclass[11pt,a4paper]{article}', r'\usepackage[margin=24mm]{geometry}',
           r'\usepackage[T1]{fontenc}', r'\usepackage{lmodern}', r'\usepackage{graphicx}',
           r'\usepackage{longtable}', r'\usepackage[hidelinks]{hyperref}',
           r'\setlength{\parindent}{0pt}', r'\setlength{\parskip}{4pt}',
           r'\renewcommand{\labelitemi}{-}',
           r'\setlength{\emergencystretch}{3em}', r'\raggedbottom', r'\begin{document}',
           r'{\large analysis notes - draft}\\', 'Enzo Curci', '']
    for kind, value in blocks:
        if kind == 'heading':
            markdown += ['## ' + value, '']
            tex += [r'\subsection*{' + escape(value) + '}', '']
        elif kind == 'bullets':
            markdown += ['- ' + v for v in value] + ['']
            tex += [r'\begin{itemize}'] + [r'\item ' + escape(v) for v in value] + [r'\end{itemize}', '']
        elif kind == 'paragraph':
            markdown += [value, '']
            tex += [escape(value), '']
        elif kind == 'table':
            headers, records = value
            markdown += ['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |']
            markdown += ['| ' + ' | '.join(map(str, row)) + ' |' for row in records] + ['']
            tex += [r'{\small', r'\setlength{\tabcolsep}{4pt}',
                    r'\begin{longtable}{' + 'l' + 'r' * (len(headers) - 1) + '}',
                    ' & '.join(escape(h) for h in headers) + r' \\ \hline\endhead']
            tex += [' & '.join(escape(v) for v in row) + r' \\' for row in records]
            tex += [r'\end{longtable}}', '']
        else:
            name, caption = value
            markdown += [f'![{caption}](figures/{name}.png)', '']
            tex += [r'\begin{figure}[htbp]\centering',
                    r'\includegraphics[width=.86\textwidth,height=.70\textheight,keepaspectratio]{figures/' + name + '.pdf}',
                    r'\caption{' + escape(caption) + '}', r'\end{figure}', '']
    tex += [r'\end{document}', '']
    (output / 'FINDINGS.md').write_text('\n'.join(markdown))
    (output / 'RESEARCH_NOTES.tex').write_text('\n'.join(tex))
    # Keep a lightweight record rather than copying all training artifacts.
    assert all(hashlib.sha256((source / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    metadata = dict(source_tables={str(source.relative_to(ROOT) / name): digest for name, digest in hashes.items()},
                    generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    status='research notes', inputs_unchanged=True)
    (output / 'SOURCES.json').write_text(json.dumps(metadata, indent=2) + '\n')
    if args.compiler:
        env = os.environ.copy()
        env['TECTONIC_CACHE_DIR'] = str(Path(tempfile.gettempdir()) / 'bsp-tectonic-cache')
        with (output / 'compile.log').open('w') as log:
            subprocess.run([str(args.compiler.resolve()), '--keep-logs', str(output / 'RESEARCH_NOTES.tex')],
                           cwd=output, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
        qa = output / 'rendered'
        qa.mkdir(exist_ok=True)
        subprocess.run(['pdftoppm', '-r', '60', '-png', str(output / 'RESEARCH_NOTES.pdf'), str(qa / 'page')], check=True)
        subprocess.run(['pdftotext', '-layout', str(output / 'RESEARCH_NOTES.pdf'), str(qa / 'text.txt')], check=True)
    print(output)


if __name__ == '__main__':
    main()
