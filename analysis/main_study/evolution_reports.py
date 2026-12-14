"""Write methods, results and limits from the same tables used for the figures.

Reports use run-level summaries. They do not turn related genome evaluations
into independent replicates or convert a failed attempt into a fast lap.
"""
from itertools import combinations
import json
import statistics as st

from analysis.study import write_csv
from analysis.main_study.evolution_plots import CONDITIONS, LABELS, select

BLOCKS = ('05-integrity-and-design', '06-reproduction', '07-species-and-diversity',
          '08-fixed-versus-evolved', '09-effective-topology', '10-pace-and-failures')


def fmt(value, digits=2):
    return 'not reached' if value is None else f'{value:.{digits}f}'


def spread(values, scale=1, digits=1):
    values = [v * scale for v in values if v is not None]
    return 'not defined' if not values else f'{st.median(values):.{digits}f} ({min(values):.{digits}f} to {max(values):.{digits}f})'


def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |'] +
                     ['| ' + ' | '.join(str(v) for v in row) + ' |' for row in rows])


def write(output, index, title, paragraphs):
    folder = output / BLOCKS[index]
    folder.mkdir(exist_ok=True)
    intro = [f'# {title}', '14 December 2026.',
             'The [execution record](../REPRODUCE.md) identifies the inputs, saved code and command. '
             'Each condition has five training seeds. Individuals, repeated elites and laps are related measurements.']
    (folder / 'REPORT.md').write_text('\n\n'.join(intro + paragraphs) + '\n')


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
    by_condition = {r['condition']: r for r in metrics if r['track'] == 'spielberg'}
    orig, fixed, cons = (by_condition[k] for k in CONDITIONS)
    failed = [r for r in data['champions'] if not r['completed']]
    comparisons = sum(data['audits'].checked.values())
    write(output, 0, 'Block 5 Uploaded results and comparison design', [
        '## What I checked',
        'I reused the original record checks for the five uploaded conservative runs and repeated them for the twenty main-study runs. '
        'I then checked retained IDs, creating-parent IDs where recorded, champion pickle identities and saved generation-winner snapshots. '
        'I read the source files without changing them and hashed them before and after the analysis.',
        f'The combined data contain 25 runs, 437,500 finished evaluations and 8,750 complete populations. '
        f'All runs reached 350 generations with population 50. The audit made {comparisons:,} checks and found no discrepancies. '
        'Passing these checks establishes record consistency, not physical realism.',
        '## What is held constant',
        'The fifteen Spielberg runs have identical car, physics, observation, reward, track geometry and episode settings. '
        'The budget is 17,500 evaluations, the target is three laps and the episode cap is 1,740 simulated seconds. '
        'The first fifty recorded outcomes match exactly for each shared seed across the three conditions. '
        'The recorded Python and numerical-package versions also match between the main and conservative batches. '
        'The conservative source differs in mutation configuration and ancestry recording; it is a later exploratory condition.',
        '## Training finished does not mean the circuit was solved',
        f'The original twenty champions all finished three laps. The conservative condition produced {cons["successful_champions"]}/5 successful champions. '
        'Seed 44 completed the computational budget without completing even one lap. Its best fitness is 0.04285 and its validated progress is 3.60% of the three-lap target. '
        'I keep that run in every population and seed-success comparison. It has no completed-race lap time.',
        '## Comparison rules',
        'Five training seeds are the repeats within a condition. I compare equal evaluation budgets and show the seed pairs. '
        'Wall time is a computational outcome: early failures are cheaper to simulate than successful three-lap episodes. '
        'A fast failed run therefore does not imply a better search method. The conservative runs used '
        f'{cons["process_hours"]:.2f} summed training process-hours, ranging from '
        f'{min(r["hours"] for r in select(data["runs"], "conservative")):.2f} to '
        f'{max(r["hours"] for r in select(data["runs"], "conservative")):.2f} hours per seed. '
        'This total is not the elapsed duration of the three-slot queue. Replay finalisation is outside the recorded training time.',
        'The full checks are in `../checks.json`; seed endpoints are in `../runs.csv`.'])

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
    origin_table = table(['Condition', 'Last-20 population completion, %', 'Last-20 offspring completion, %', 'Retained individuals / 50'],
                         [[LABELS[c], spread([r['last20_success'] for r in select(data['runs'], c)], 100),
                           spread([r['last20_offspring_success'] for r in select(data['runs'], c)], 100),
                           spread([r['last20_retained_count'] for r in select(data['runs'], c)])] for c in CONDITIONS])
    write(output, 1, 'Block 6 Reproduction and inherited driving behaviour', [
        '## Question', 'Did evolution fail to pass on useful behaviour, or did the population improve in a way that the champion alone hides?',
        '## How reproduction actually works',
        'I inspected the installed `neat-python==2.0.0` implementation and saved the relevant source with the analysis. '
        'Each surviving species copies its two best members unchanged. Its parent pool contains the best 20%, rounded up, with at least two members where available. '
        'Parent selection is uniform within that pool, with replacement. Each new child receives crossover genes and then mutation. '
        'A parent can occupy both parent slots. The algorithm optimises fitness; it does not explicitly maximise the fraction of reliable drivers.',
        'With one species of fifty, ten individuals are eligible parents, two are retained and forty-eight are new offspring. '
        'With several species, those counts are species-specific. Species offspring allocation uses normalised mean fitness, while stagnation uses the configured species maximum. '
        'The top two species are protected from stagnation removal. These are separate rules, not a global ten-parent tournament.',
        'I classified an ID found in the immediately previous generation as retained. A new ID is offspring. '
        'For the conservative runs I also checked every recorded creating parent against the preceding population and its species-local parent pool. '
        'For retained individuals, recorded parent IDs still refer to their original creation; I did not treat them as new reproduction events.',
        '## What the population shows', origin_table,
        'These are medians and ranges of five run-level last-twenty-generation means. They are descriptive summaries, not confidence intervals.',
        f'The original Spielberg offspring median is {100*orig["last20_offspring_median"]:.2f}%, compared with '
        f'{100*cons["last20_offspring_median"]:.2f}% under conservative evolution. '
        f'The corresponding population medians are {100*orig["last20_success_median"]:.1f}% and {100*cons["last20_success_median"]:.1f}%. '
        'The conservative condition retains fewer individuals, because it stays in one species. Its higher offspring completion therefore cannot be explained by copying more elites.',
        '![Population and offspring learning](../figures/population-learning.png)',
        '![Retention and reproduction](../figures/reproduction-retention.png)',
        '## Do successful parents produce successful offspring?',
        table(['Seed', 'Offspring from two successful parent slots', 'Successful children', 'Completion, %'],
              [[r['seed'], r['offspring'], r['successful_offspring'], fmt(100*r['success_rate']) if r['success_rate'] is not None else 'not defined']
               for r in parent_rows if r['successful_parent_slots'] == 2]),
        'The denominator is the number of new children with both creating-parent slots occupied by successful individuals. '
        'It covers all post-initial generations, rather than only the last twenty. '
        'It includes self-crosses. Seed 44 has no such category because it never produced a successful parent. '
        'The rows are related reproduction events within one run; I do not pool them into thousands of independent trials.',
        '![Creating-parent outcomes](../figures/parent-offspring.png)',
        '## Why the original population stayed weak',
        'The original population did gain some useful behaviour: all twenty champions completed their own circuit and population medians improved from their initial values. '
        'What remained weak was the typical new individual. Many successful evaluations were unchanged retained members, while new offspring often failed. '
        'The original parameter settings perturb or replace an expected 43.2 of the initial 48 connection weights per mutation, compared with 12.48 under the conservative settings. '
        'These expectations describe the configured mutation distribution, not observed mutation counts. Structural changes and crossover can also change the policy.',
        'This is a plausible explanation for losing coordinated steering, throttle and braking behaviour. '
        'The fresh conservative condition supports better behaviour retention in several seeds, but it changes several mutation settings together. '
        'It does not isolate weight mutation, topology mutation and crossover. The earlier parent-mutation diagnostic is consistent with the explanation: '
        '2/24 reference children and 11/24 conservative children completed, across three selected parents. Those selected related children are not five independent training seeds.',
        'The new profile also exposes the cost of smaller changes. Seed 43 first succeeds at evaluation 15,940, seed 45 at 5,882, and seed 44 never succeeds. '
        'Preserving inherited behaviour and discovering a new successful policy are different requirements. This profile improves retention for several runs but is not a generally reliable replacement.',
        '## Limits',
        'The original study has no creating-parent log, so its parent-specific success probabilities cannot be reconstructed. '
        'I can measure original retained-versus-new outcomes, not assign each original failure to crossover or mutation. '
        'No checkpoint contains the full population. The present analysis neither retrains controllers nor claims that extra generations would fix seed 44.',
        'Implementation reference: [DefaultReproduction, version 2.0.0](https://github.com/CodeReclaimers/neat-python/blob/v2.0.0/neat/reproduction.py). '
        'The exact installed files and hashes are retained under `../reproduce/neat-2.0.0/`.'])

    species_rows = []
    for condition in CONDITIONS:
        for r in select(data['runs'], condition):
            species_rows.append([LABELS[condition], r['seed'], f'{r["min_species"]} to {r["max_species"]}',
                                 fmt(r['final_distance'], 3), fmt(100*r['final_below_threshold'], 1)])
    write(output, 2, 'Block 7 Species and genetic diversity', [
        '## Method',
        'I used recorded species memberships, sizes and pairwise genome-distance summaries. Species IDs are local to a run. '
        'The 1,225 unordered pairs in a population of fifty are dependent measurements, so I summarise each population and keep the five seeds visible. '
        'Genetic distance measures genotype differences under the configured metric; it is not distance between driving lines.',
        table(['Condition', 'Seed', 'Species observed, min to max', 'Final mean pairwise distance', 'Final pairs below threshold, %'], species_rows),
        '![Species and distance histories](../figures/species-diversity.png)',
        '## What changed',
        'All five conservative runs remain in one species for all 350 generations. The original Spielberg full-NEAT runs reach four or five species; '
        'fixed topology reaches three to five. In the conservative final populations every recorded pair is below threshold 2.0. '
        'The final mean distance is much lower than under either original condition.',
        'One species does not imply identical networks or identical behaviour. The conservative populations still contain successes and failures with different weights and structures. '
        'But there is less separation under this particular genetic metric. Higher offspring completion therefore coexists with reduced genetic spread.',
        '## Why seed 44 can remain stuck',
        'The stagnation rule protects the best two species. With only one species, that group cannot be removed through stagnation. '
        'Two elites continue to retain the best available policy, even when that policy does not solve the task. '
        'Smaller mutations and the single-species history are consistent with limited exploration in seed 44. '
        'The data do not establish that the threshold alone caused its failure or that lowering it would solve the problem.',
        'The figure uses the threshold as a reference, but mean pairwise distance does not reproduce the species-assignment rule. '
        'Speciation compares genomes with representatives and is history-dependent; a mean below two can coexist with several species in the original runs.',
        '## What remains uncertain',
        'This experiment does not vary the threshold or stagnation protection. I cannot identify an optimal threshold from these histories. '
        'The conservative condition shows a retention-versus-exploration trade-off; it does not establish a healthy long-term diversity target.'])

    pair_table = table(['Seed', 'Original champion lap, s', 'Fixed champion lap, s', 'Fixed minus original, s', 'Conservative champion lap, s'],
                       [[seed, fmt(next(r for r in pairs if r['seed'] == seed and r['comparison'] == 'fixed')['reference_lap_s']),
                         fmt(next(r for r in pairs if r['seed'] == seed and r['comparison'] == 'fixed')['compared_lap_s']),
                         fmt(next(r for r in pairs if r['seed'] == seed and r['comparison'] == 'fixed')['lap_delta_s']),
                         fmt(next(r for r in pairs if r['seed'] == seed and r['comparison'] == 'conservative')['compared_lap_s'])]
                        for seed in range(42, 47)])
    fixed_pairs = [r for r in pairs if r['comparison'] == 'fixed']
    fixed_wins = sum(r['lap_delta_s'] < 0 for r in fixed_pairs)
    write(output, 3, 'Block 8 Fixed topology versus topology evolution', [
        '## Question and comparison',
        'I compared the five matched Spielberg seeds at 17,500 evaluations. Both original conditions start with sixteen inputs, three sigmoid outputs, no hidden nodes and 48 direct input-to-output connections. '
        'The fixed condition disables structural and enabled-state mutations while evolving weights and biases. '
        'It therefore tests a stable direct architecture, not a manually designed hidden network.',
        pair_table,
        f'The fixed champion is faster in {fixed_wins}/5 seed pairs. The median paired difference is '
        f'{st.median(r["lap_delta_s"] for r in fixed_pairs):.2f} s per lap. '
        'Seed 45 favours original full NEAT. Five pairs are a small sample; I report the differences without claiming a universal architecture advantage.',
        f'The median selected-champion mean lap is {orig["lap_median_s"]:.2f} s for original full NEAT and {fixed["lap_median_s"]:.2f} s for fixed topology. '
        f'The last-twenty-generation population completion medians are {100*orig["last20_success_median"]:.1f}% and {100*fixed["last20_success_median"]:.1f}%. '
        'The median of paired differences and the difference between condition medians summarise different quantities.',
        'All four successful conservative champions are faster than their matched original full-NEAT champion. '
        'The fifth conservative seed failed. Its omission from the conditional time comparison is why I report seed success alongside pace.',
        '![Pace by seed and final-population range](../figures/pace-comparison.png)',
        '## Why a direct fixed network can work',
        'The inputs already describe heading error, lateral offset, vehicle motion, boundary distances and map headings thirty and one hundred metres ahead. '
        'They provide useful geometry without requiring the network to infer it from images. Each output is a sigmoid of a weighted sum. '
        'Such a controller can form useful steering and pedal responses without hidden nodes or memory. '
        'The successful zero-hidden-node champions demonstrate that a hidden layer is not necessary to complete this deterministic task.',
        'Fixed topology preserves all sensor-to-output routes while weights are optimised. The topology-evolving condition also spends mutations adding, disabling and deleting genes. '
        'Those changes can disrupt a useful combination before weights adapt. This is a plausible search-cost explanation under this budget, not an isolated causal measurement.',
        '## Why did full NEAT not find the fixed solution?',
        'It already starts in the same architecture class. The missing result is a particular set of weights and biases, not an unavailable topology. '
        'Allowing more architectures does not guarantee that a finite stochastic search finds the best weight configuration from a restricted search. '
        'Original full-NEAT champions usually become sparse direct networks, so this study shows pruning much more clearly than progressive growth.',
        'The fixed condition also freezes enabled states, and the conservative condition changes both parameter and structural mutation rates. '
        'These are comparisons of configured search procedures. They do not isolate one structural operator or establish that 48 connections are intrinsically optimal. '
        'The fixed champions have identical unweighted architectures but markedly different lap times, which directly shows that topology alone cannot explain pace.',
        'The original NEAT paper motivates topology evolution and protection of structural innovation. Its benchmark findings are not a guarantee for this driving task or this configuration: '
        '[Stanley and Miikkulainen, 2002](https://nn.cs.utexas.edu/downloads/papers/stanley.ec02.pdf).'])

    topology_rows = []
    for c in data['champions']:
        topology_rows.append([c['run'], c['stored_hidden'], c['effective_hidden'], c['stored_connections'],
                              c['enabled_connections'], c['effective_edges'], c['used_inputs'], c['depth'],
                              'yes' if c['completed'] else 'no'])
    similarity = []
    for condition in CONDITIONS:
        group = select(data['champions'], condition)
        for a, b in combinations(group, 2):
            ga, gb = data['graphs'][a['run']], data['graphs'][b['run']]
            ea = {(u, v) for u, v, _ in ga['edges'] if u in ga['inputs'] and v in ga['outputs']}
            eb = {(u, v) for u, v, _ in gb['edges'] if u in gb['inputs'] and v in gb['outputs']}
            similarity.append(dict(condition=condition, seed_a=a['seed'], seed_b=b['seed'],
                                   direct_edge_jaccard=len(ea & eb) / len(ea | eb) if ea | eb else 1.0))
    write_csv(output / 'direct-edge-similarity.csv', similarity)
    write(output, 4, 'Block 9 Effective controller topology', [
        '## What I reconstructed',
        'I loaded each trusted saved champion and used the pinned library\'s actual feed-forward builder. '
        'I counted the evaluated nodes and links, including bias-only nodes. Stored hidden nodes and enabled connections are separate counts: unused genes can remain in the genome. '
        'I also inspected generation winners at generations 50, 100, 200 and 350. Those snapshots are generation winners, not necessarily the final all-time champion.',
        table(['Run', 'Stored hidden', 'Effective hidden', 'Stored links', 'Enabled links', 'Evaluated links', 'Used inputs', 'Depth', 'Three laps'], topology_rows),
        '![Population network sizes](../figures/network-evolution.png)',
        '## Compare the successful controllers',
        'Four of the five original Spielberg champions have no effective hidden nodes; the fifth has two. '
        'All fixed champions have the same direct 48-link architecture. The conservative champions range from zero to four effective hidden nodes. '
        'Their effective connection counts also vary. Successful controllers therefore do not converge to one stored size or one common depth.',
        '![Effective champion graphs](../figures/champion-topologies.png)',
        'Blue and red edges indicate the sign of the saved weight. Unused inputs are omitted to keep the graph legible. '
        'The middle-ranked graph is an actual controller: for the four successful conservative seeds it is the lower-middle order statistic, not the numerical median of their times. '
        'Full-size diagrams for all twenty-five champions are in `../topologies/`.',
        '## Compare success with failure',
        'Conservative seed 44 is a saved failed best controller, so its complete effective graph is available. '
        'It has two stored hidden nodes but only one evaluated hidden node, with 26 enabled links but 24 evaluated links. '
        'Its 3.60% progress and off-track ending show that a moderately connected network with map inputs can still fail badly. '
        'It is one failed controller, not a representative sample of all failed genotypes.',
        '![A successful and a failed selected controller](../figures/success-failure-topologies.png)',
        '![Failed and successful population sizes](../figures/success-failure-structure.png)',
        'For other failed population members I have stored hidden/link counts and outcomes, but no complete genome. '
        'I compare their size distributions with successful members within each seed; I cannot reconstruct their exact networks or identify a missing critical edge. '
        'These size associations cannot separate architecture, weights and selection.',
        '## Similarity across seeds',
        'I compare the presence of direct edges whose sensor and output labels have the same meaning in every run. '
        'I do not match hidden nodes by their numerical IDs across independent runs. The Jaccard index compares direct-edge sets, while depth and effective counts describe the remaining structure.',
        table(['Condition', 'Direct-edge Jaccard, median (range) across ten seed pairs'],
              [[LABELS[c], spread([r['direct_edge_jaccard'] for r in similarity if r['condition'] == c], digits=3)] for c in CONDITIONS]),
        '![Shared direct connections](../figures/direct-edge-frequency.png)',
        'The ten within-condition pairs share champions and are not ten independent experimental replicates. '
        'The heatmap includes the failed conservative champion and labels all five seeds as champions selected by fitness. '
        'An edge can have near-zero weight or be cancelled by other inputs. Edge presence is not feature importance, causal attribution or behavioural equivalence. '
        'I have not performed hidden-node graph-isomorphism testing or sensor ablations.'])

    pace_table = table(['Circuit / condition', 'Successful selected champions', 'Fastest mean lap, s', 'Median mean lap, s', 'Slowest mean lap, s'],
                       [[r['track'] + ' / ' + r['condition'], f'{r["successful_champions"]}/{r["seeds"]}', fmt(r['lap_best_s']), fmt(r['lap_median_s']), fmt(r['lap_worst_s'])] for r in metrics])
    write(output, 5, 'Block 10 Champion pace, population pace and failed attempts', [
        '## Three different time comparisons',
        'I keep three questions separate: how the five selected champions differ, how the three laps of one champion differ, '
        'and how successful members of the final population differ. Failed-attempt duration is never used as a completed lap time.',
        '## Across selected champions', pace_table,
        'These medians are conditional on success. The conservative median uses four champions; its failed fifth seed remains in the adjacent success denominator. '
        'There is no finite slowest completed-race time for all five conservative seeds. Comparing only the four successful times would hide that search failure.',
        '## Within each selected champion',
        table(['Run', 'Mean lap, s', 'Best of three, s', 'Median of three, s', 'Worst of three, s', 'Mean laps 2 and 3, s'],
              [[c['run'], fmt(c['mean_lap_s']), fmt(c['best_lap_s']), fmt(c['median_lap_s']), fmt(c['worst_lap_s']), fmt(c['flying_mean_s'])]
               for c in data['champions']]),
        'The primary mean includes the standing-start lap. Laps two and three provide a secondary pace description. '
        'The three laps share a controller and episode, so they are not independent repeats. Each champion is selected by total fitness, not by an independent lap-time test.',
        '## Within the final population',
        table(['Run', 'Three-lap successes / 50', 'Fastest successful mean, s', 'Median successful mean, s', 'Slowest successful mean, s', 'Failed members'],
              [[r['run'], f'{r["successes"]}/50', fmt(r['fastest_s']), fmt(r['median_s']), fmt(r['slowest_s']), r['failed']] for r in data['pace']]),
        '![Pace comparison](../figures/pace-comparison.png)',
        'A successful final member can be much slower than the selected champion. A fast champion and a reliable population therefore answer different questions. '
        'Raw seconds are compared within a circuit; Monza and Budapest have different lengths and geometry.',
        '## What the saved controls add',
        'The trajectory record also contains the three action commands at every controller update. '
        'I export mean throttle/brake commands and fractions of action samples above 0.95 throttle or 0.10 brake in `../champions.csv`. '
        'These are command samples, not tyre force or measured acceleration.',
        'Fixed Spielberg seed 46, the fastest selected Spielberg champion, has mean throttle 0.807 and uses brake above 0.10 in about 48.2% of action samples. '
        'The failed conservative seed 44 uses mean throttle 0.875 and almost no braking, but leaves the road. '
        'High throttle by itself is therefore not evidence of good performance. This comparison does not locate the failure cause or establish that a braking intervention would fix it.',
        '## Remaining limits',
        'Only selected-controller trajectories were saved. I cannot map every failed member to a corner or recover its tyre-load history. '
        'A physical explanation of an individual departure would require a separately identified replay diagnostic. This analysis does not silently rerun failed individuals.'])

    synopsis = [
        '# Population, reproduction and topology: research findings',
        '14 December 2026. This analysis extends the four population blocks from 3 December. The new conservative condition is exploratory.',
        '## What I did',
        'I reconciled the five uploaded conservative runs with the twenty completed main-study runs, aligned their evaluation budgets, '
        'separated new offspring from retained elites, inspected actual creating parents where recorded, reconstructed effective champion networks and compared pace at three levels. '
        'The analysis covers 437,500 evaluations and 8,750 complete populations. It starts no new training or simulator episodes.',
        '## 1. Did the population gain knowledge?',
        'Yes, but the improvement was uneven. The original search found successful controllers on every circuit, while most newly created individuals still failed. '
        'The original low population median should be read as limited spread of reliable behaviour, not absence of inheritance or absence of learning.',
        f'On Spielberg, median completion over the last twenty generations rises from {100*orig["last20_success_median"]:.1f}% under original full NEAT to '
        f'{100*cons["last20_success_median"]:.1f}% under conservative evolution. The new-offspring median rises from '
        f'{100*orig["last20_offspring_median"]:.2f}% to {100*cons["last20_offspring_median"]:.2f}%. '
        'This is achieved with two retained individuals in every conservative generation, rather than extra elite copies.',
        'The cost is less reliable discovery: conservative seed 44 never solves the task, seed 43 succeeds only near the end, and all five conservative runs remain in one species. '
        'The evidence supports better retention in several runs and weaker exploration in at least one. It does not establish an optimal evolution strategy.',
        '## 2. Why was fixed topology competitive?',
        f'The fixed champion is faster in {fixed_wins}/5 matched Spielberg pairs. '
        'The available geometry inputs allow useful direct feedback control. Fixing the architecture keeps all direct sensor routes available while weights adapt. '
        'The broader topology search may spend part of its budget disrupting and rebuilding useful routes. This is a plausible explanation, not a measured per-operator causal effect.',
        'Full NEAT starts with the fixed architecture, so it did not fail to discover that class. It followed different stochastic weight and structure trajectories. '
        'The fixed champions share a graph but have very different pace. Network weights, biases and resulting driving behaviour matter alongside topology.',
        '## 3. What do the topology and time comparisons show?',
        pace_table,
        'Most original Spielberg champions are sparse networks without hidden nodes. More hidden nodes do not consistently imply better performance, and '
        'a failed conservative controller has an effective size overlapping successful controllers. Stored genes can overstate the network actually evaluated.',
        'I report best, median and worst times across successful champions, within each champion\'s three laps, and within successful final-population members. '
        'These have different denominators. Failed attempts retain their progress and termination reason, with no fabricated lap time.',
        '## What I would say in the meeting',
        '> I found successful drivers in the original experiment, but successful behaviour did not spread reliably to new individuals. '
        'The conservative settings improve offspring completion in several seeds without increasing elitism. They also reduce genetic spread, and one seed never solves the circuit. '
        'Fixed topology remains a strong baseline because this task can be solved with direct geometry-based control. '
        'The results point to a balance between preserving useful policies and exploring new ones; they do not justify simply adding nodes or training longer.',
        '## Evidence and limits',
        'The independent repeats are the five seeds per condition. The conservative condition was chosen after inspecting the original results, so it is exploratory. '
        'Several mutation settings change together. Original parent IDs and complete failed-population genomes are unavailable. '
        'Successful-time summaries are conditional and do not replace seed success rates. Generalisation of the conservative controllers has not been tested.',
        'The original frozen transfer batch remains separate: twenty own-circuit checks and forty cross-circuit episodes were completed. '
        'This execution does not add conservative transfer results or complete the remaining geometric explanation of transfer failures.',
        '## Reports',
    ]
    synopsis += [f'- [{title}]({block}/REPORT.md)' for title, block in zip(
        ['Input checks and design', 'Reproduction', 'Species and diversity', 'Fixed versus evolved topology', 'Effective networks', 'Pace and failures'], BLOCKS)]
    synopsis += ['', '## Reproduce', '', 'See [REPRODUCE.md](REPRODUCE.md), `RUN.json`, the saved source copies and CSV tables. '
                 'The LaTeX version is [RESEARCH_ANALYSIS.tex](RESEARCH_ANALYSIS.tex).']
    (output / 'REPORT.md').write_text('\n\n'.join(synopsis) + '\n')
    (output / 'research-metrics.json').write_text(json.dumps(dict(conditions=metrics, pairs=pairs), indent=2) + '\n')
    latex(data, output, metrics, pairs)


def latex(data, output, metrics, pairs):
    """Produce a self-contained article source with relative vector-figure paths."""
    by = {r['condition']: r for r in metrics if r['track'] == 'spielberg'}
    original, fixed, conservative = (by[k] for k in CONDITIONS)
    rows = '\n'.join(f'{r["track"].capitalize()} / {r["condition"]} & {r["successful_champions"]}/{r["seeds"]} & '
                      f'{r["lap_best_s"]:.2f} & {r["lap_median_s"]:.2f} & {r["lap_worst_s"]:.2f} \\\\' for r in metrics)
    pair_rows = '\n'.join(f'{r["seed"]} & {r["reference_lap_s"]:.2f} & {r["compared_lap_s"]:.2f} & {r["lap_delta_s"]:+.2f} \\\\'
                           for r in pairs if r['comparison'] == 'fixed')
    generation_rows = '\n'.join(f'{LABELS[c]} & {100*by[c]["last20_success_median"]:.1f} & '
                                f'{100*by[c]["last20_offspring_median"]:.2f} & {by[c]["last20_retained_median"]:.1f} \\\\' for c in CONDITIONS)
    champion_rows = '\n'.join(f'{c["track"].capitalize()} / {c["condition"]} / {c["seed"]} & '
                              f'{c["stored_hidden"]}/{c["effective_hidden"]} & {c["enabled_connections"]}/{c["effective_edges"]} & '
                              f'{c["used_inputs"]} & {fmt(c["mean_lap_s"])} \\\\' for c in data['champions'])
    # Plain replacement avoids f-string brace escaping in a long LaTeX article.
    text = r'''\documentclass[11pt,a4paper]{article}
\usepackage[margin=24mm]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern}
\usepackage{microtype}
\usepackage{graphicx}
\usepackage{booktabs,longtable,array}
\usepackage{amsmath}
\usepackage[hidelinks]{hyperref}
\usepackage{url}
\setlength{\parindent}{0pt}
\setlength{\parskip}{5pt}
\setlength{\emergencystretch}{2em}
\raggedbottom
\graphicspath{{figures/}}
\title{Population improvement and controller structure in an evolved driving task}
\author{Enzo Curci}
\date{14 December 2026}
\begin{document}
\maketitle
\begin{abstract}
I studied how NEAT populations improve in a deterministic driving simulation, rather than judging learning only from the best controller. The original experiment contains twenty runs on three circuits, including a fixed-topology comparison on Spielberg. I then tested a conservative mutation profile on five new Spielberg runs with the same seed numbers. All runs used fifty individuals, three laps and 17,500 evaluations. The original conditions produced successful champions while most population members still failed. The conservative profile improved offspring completion in several seeds, but one seed never solved the circuit. The results show a trade-off between preserving useful behaviour and discovering new behaviour. They also show that a direct network can solve this task, given the geometric information already supplied to the controller.
\end{abstract}
{\small\setlength{\parskip}{0pt}\tableofcontents}
\newpage

\section{Research questions}
My main question is whether successful driving spreads through an evolving population or stays concentrated in a small set of selected individuals. I also ask why the fixed-topology baseline was competitive, whether successful controllers share a network structure, and how champion pace differs from population pace.

I use ``learning'' to mean selection and inheritance of network parameters and structure across generations. There is no gradient descent and no learning within an episode. A successful champion shows that the search found a solution. It does not establish that the current population usually succeeds.

\section{Task and experimental design}
The vehicle follows a closed circuit from a stationary start. The target is three validated laps. The simulator checks the full vehicle footprint and ordered forward gate crossings. The dynamic bicycle model includes lateral tyre forces, combined grip limits, aerodynamic drag and downforce, longitudinal load transfer and wheel slip. These are model assumptions for this prototype, not a validated reproduction of a specific racing car.

The controller receives sixteen normalised inputs: longitudinal and lateral velocity, yaw rate, heading error, path offset, nine boundary rays and two map-heading lookaheads. A feed-forward network updates every 0.05~s. The environment advances at 0.01~s with 0.001~s dynamic integration substeps. Three sigmoid outputs control steering, throttle and brake. These ideal geometric observations make the task different from learning to drive from camera images.

The original study has five seeds, 42--46, for full NEAT on Spielberg, Monza and Budapest, plus five fixed-topology Spielberg seeds. The later conservative condition adds five Spielberg runs. Each run evaluates 350 complete generations of fifty individuals. Together these data contain 437,500 evaluations and 8,750 complete populations. Recorded generation~0 is the initial evaluated population; generation~349 ends at 17,500 evaluations.

All fifteen Spielberg runs have identical driving settings and a 1,740~s simulated episode cap. The first fifty recorded outcomes match exactly for each shared seed across the conditions. Python and numerical-package versions match between the original and conservative training batches. The conservative condition is exploratory because I selected it after seeing the original population results.

\subsection{Fitness}
The recorded objective is
\begin{equation}
F = p + 2I_{\mathrm{complete}} + B_{\mathrm{time}} + B_{\mathrm{speed}} - P_{\mathrm{overlap}},
\end{equation}
where $p$ is validated progress divided by the full three-lap distance. The time bonus is applied to completed episodes and uses the mean of the three laps, including the standing-start lap. Its saved settings give
\begin{equation}
B_{\mathrm{time}} = I_{\mathrm{complete}}\frac{2\times150}{150+\overline{T}_{\mathrm{lap}}}.
\end{equation}
The explicit speed bonus has weight 0.25 and the pedal-overlap penalty has weight 0.05. I checked the recorded contributions against total fitness. A high score is not a direct measure of smoothness, comfort or generalisation. The large completion contribution can raise the population mean even when only a minority completes the task.

\section{Analysis method and checks}
I read each run separately, recomputed population summaries and reconciled them with the saved generation and species records. Integer counts use exact agreement. Recomputed floating-point aggregates use relative tolerance $10^{-10}$ and absolute tolerance $10^{-12}$. I checked evaluation ordering, unique generation--genome pairs, task identity, reward accounting, lap times, champion identities, fixed-topology invariants and saved generation-winner snapshots. No discrepancies were found in @@CHECKS@@ checks.

The independent repeats are the five training seeds within a condition. Genome evaluations, repeated elites, neighbouring generations and laps are related observations. I show seed-level values and descriptive medians and ranges. I do not treat hundreds of thousands of evaluations as independent statistical replicates. Comparisons use finished evaluation counts. A last-twenty-generation mean is an exploratory endpoint summary, not a convergence test.

Input files were hashed before and after the calculation and remained unchanged. The execution saves input and source hashes, package versions, tables, figure code and copies of the inspected NEAT library implementation. No training or new simulator episodes were started for this analysis.

\section{Population improvement and reproduction}
\subsection{The implementation used here}
I inspected the installed \texttt{neat-python==2.0.0} source. Surviving species copy two elites unchanged. Parents are sampled uniformly, with replacement, from the top 20\% of their species, rounded up, with a minimum of two where available. Children receive crossover followed by mutation. Species allocation uses normalised mean fitness. The stagnation statistic uses the configured species maximum, and the top two species are protected. These are separate parts of reproduction \cite{neatcode}.

With a single species of fifty, this gives ten eligible parents, two retained individuals and forty-eight new children. With several species, the same rules apply separately to each species. Reproduction transmits parameters, but it does not require each child to preserve a parent's driving performance.

\subsection{What I measured}
An individual whose ID appears in the preceding generation is retained; a new ID is offspring. The original study supports this distinction without parent logs. The conservative runs also record the creating parents, so I checked that both parents belonged to the preceding generation and the appropriate species-local parent pool. A retained individual's old parent IDs are not counted as a new birth.

\begin{table}[htbp]
\centering\small
\begin{tabular}{lrrr}
\toprule
Condition & Population completion (\%) & Offspring completion (\%) & Retained / 50 \\
\midrule
@@ORIGIN_ROWS@@
\bottomrule
\end{tabular}
\caption{Spielberg endpoint summaries: medians of five run-level means over the final twenty generations. These are not confidence intervals.}
\end{table}

The original search did gain useful behaviour. All twenty original champions solved their own circuit, and population medians improved from the initial near-zero values. But new individuals were usually much less reliable than the retained winners. The conservative condition raises the last-twenty-generation median offspring completion from @@OLD_OFF@@\% to @@NEW_OFF@@\%, without increasing elite retention. Its population completion median rises from @@OLD_POP@@\% to @@NEW_POP@@\%.

\begin{figure}[htbp]\centering
\includegraphics[width=.94\textwidth]{population-summary.pdf}
\caption{Spielberg population and offspring completion. Each curve is a pointwise median of five run summaries, not an additional run. Individual seed histories remain in the full block report.}
\end{figure}

\subsection{Why successful behaviour does not always survive}
The original weight settings perturb or replace an expected 43.2 of the initial 48 weights per child mutation; the conservative settings reduce this expectation to 12.48. The original independent structural-attempt probabilities imply an 84\% chance of at least one add/delete attempt. The conservative profile selects at most one such operator, with probabilities summing to 0.14. These are configuration expectations. Attempts can fail and they do not count observed causal changes.

Crossover can also recombine separately coordinated parameters. A child can inherit good genes without preserving the full steering and pedal policy. The offspring results are consistent with this explanation. They do not isolate crossover, parameter mutation and structure mutation. The earlier mutation-only diagnostic produced 2/24 completed children under the reference settings and 11/24 under the conservative settings, using three selected parents. Those children are not independent training-seed repeats.

The later five-seed result is mixed. Four conservative seeds found three-lap controllers. Seed~44 never completed a lap, despite reaching all 350 generations. Seed~43 first succeeded at evaluation 15,940 and seed~45 at 5,882. Preserving a discovered policy and discovering a solution are different requirements. Smaller changes improved retention in several runs but did not make discovery uniformly reliable.

All four successful conservative champions are faster than their matched original full-NEAT champion. The fifth seed failed. Conditional pace therefore favours the new profile among its successes, but does not establish a better probability of solving the task.

\begin{figure}[htbp]\centering
\includegraphics[width=\textwidth]{reproduction-retention.pdf}
\caption{Last-twenty-generation completion for the whole population, new offspring and retained individuals. Each dot is one seed; grey lines join the same seed across conditions. Retained successes must not be interpreted as successful new reproduction.}
\end{figure}

\section{Species and diversity}
All five conservative runs stayed in one species throughout training. Original Spielberg full NEAT reached four or five species; fixed topology reached three to five. Every pair in each final conservative population was below compatibility threshold~2.0. Genetic distance nevertheless varies within the species, and behaviour varies from success to failure.

The stagnation rule protects the best two species. With one species, stagnation cannot remove that remaining group. In seed~44 the retained elites therefore preserve the best available failed policy. The smaller mutations, lower measured distances and single-species history are consistent with restricted exploration. This does not establish that compatibility threshold alone caused the failure or that another threshold would solve it.

\begin{figure}[htbp]\centering
\includegraphics[width=\textwidth]{species-diversity.pdf}
\caption{Species counts and mean pairwise genetic distances on Spielberg. Mean distance is a descriptive summary. Speciation uses comparisons with representatives and cannot be reconstructed from this mean alone.}
\end{figure}

\section{Why fixed topology was competitive}
The fixed comparator is a direct sixteen-input, three-output sigmoid network. It freezes structural and enabled-state mutations while evolving weights and biases. Original full NEAT begins with the same 48 direct connections. It already contains this architecture class at initialisation; the search is not missing access to the fixed topology.

\begin{table}[htbp]\centering
\begin{tabular}{rrrr}
\toprule
Seed & Full NEAT lap (s) & Fixed lap (s) & Fixed minus full (s) \\
\midrule
@@PAIR_ROWS@@
\bottomrule
\end{tabular}
\caption{Paired Spielberg champion mean lap times at 17,500 evaluations. The mean includes the standing-start lap. Negative differences favour fixed topology.}
\end{table}

The fixed champion is faster in four of five matched pairs. Seed~45 favours full NEAT. The five pairs support a competitive baseline under these settings; they do not establish that fixed topology is generally superior.

The supplied heading error, offset, boundary rays and lookahead geometry make direct feedback control useful. Hidden nodes are not required to complete this task, as the zero-hidden-node champions demonstrate. Fixed topology keeps all direct routes available while weights adapt. Full NEAT also changes the available routes and may spend evaluations repairing disrupted policies. This is a plausible explanation for the observed search result, not a measured effect of one structural operator.

NEAT was designed to evolve structure alongside parameters and protect new structure through speciation \cite{stanley2002}. This study does not reproduce the original benchmark. A larger search space and a finite stochastic budget do not guarantee finding the best weight configuration available to a restricted search. Here, original full NEAT often prunes the initial direct network rather than growing a deep controller.

\section{Effective topology and the role of weights}
I reconstructed the network with the actual feed-forward builder rather than counting stored genes alone. Enabled connections can belong to unused subgraphs. Required nodes without incoming links can still produce bias-dependent outputs. Links with zero weight remain counted structurally; their presence does not establish causal influence.

Four original Spielberg champions have no effective hidden nodes and the fifth has two. All five fixed champions share the same 48-link graph. Conservative champions have zero to four effective hidden nodes. The failed conservative seed~44 has two stored but only one evaluated hidden node, and 26 enabled but 24 evaluated links. Its moderate size does not prevent failure.

\begin{figure}[htbp]\centering
\includegraphics[width=.94\textwidth]{success-failure-topologies.pdf}
\caption{The fastest selected Spielberg champion and the failed conservative controller. Blue and red edges show positive and negative weights; only used inputs are drawn. A separate nine-panel figure ranks successful champions within each condition. All twenty-five effective graphs remain available with the analysis.}
\end{figure}

The fixed graphs are identical, but their champion mean lap times range from 148.85 to 273.49~s. Weights, biases and the resulting actions therefore matter even when topology is unchanged. For cross-seed structural similarity I compare labelled direct sensor-to-output edges. Hidden-node IDs from independent runs are not comparable labels. I do not claim hidden-node graph isomorphism or sensor importance from edge presence.

Failed population members have saved size and outcome records, but most have no saved complete genome. I can compare their hidden-node and connection-count distributions with successful members within the same seed. I cannot reconstruct an arbitrary failed network or identify a critical missing edge from those counts.

\section{Champion and population pace}
\begin{table}[htbp]\centering\small
\begin{tabular}{lrrrr}
\toprule
Circuit / condition & Solved & Best (s) & Median (s) & Worst (s) \\
\midrule
@@PACE_ROWS@@
\bottomrule
\end{tabular}
\caption{Mean lap times across successful selected champions. The conservative time summaries use four successes; the failed fifth seed remains visible in the solved count. Other conditions use five successes. Raw seconds are compared within a circuit.}
\end{table}

I also report the best, median and worst of each champion's three laps, and the fastest, median and slowest successful member of each final population. These are different denominators. Failed-attempt duration is not a completed-race pace. Laps share a controller and episode, so they are not three independent repeats. Population success counts are reported next to every conditional pace summary.

\begin{figure}[htbp]\centering
\includegraphics[width=\textwidth]{pace-comparison.pdf}
\caption{Selected-champion pace and pace among successful final-population members. On the right, each line covers the fastest to slowest successful mean lap, the dot is the median and the label is the successful count out of fifty. The failed conservative seed has no completed-race time.}
\end{figure}

The saved action samples add a useful distinction. Fixed seed~46, the fastest selected Spielberg champion, has mean throttle 0.807 and brake above 0.10 for about 48.2\% of action samples. Failed conservative seed~44 has mean throttle 0.875 and almost no braking. A large throttle command alone is not good driving. These are commands, not measured tyre forces, and the comparison does not isolate the cause of the road departure.

\section{Scope, limitations and interpretation}
The original transfer batch is separate from this analysis. It completed twenty exact own-circuit checks and forty cross-circuit episodes. I have not tested the new conservative controllers on other circuits, and this analysis does not complete the geometric explanation of transfer outcomes.

There are five independent seeds per condition, the conservative settings were selected after the original results, and several mutation parameters change together. Original parent identities and complete failed-population genomes are unavailable. The environment is deterministic and supplies ideal map geometry. These limits prevent a claim that one operator caused the result or that the controllers have learned generally robust driving.

My conclusion is that the original search found good individuals without producing a broadly reliable evaluated population. The conservative condition improves offspring completion in several seeds, but loses diversity and fails to discover a solution in one seed. Fixed topology remains a strong baseline for this feature-rich task. The next controlled comparison should separate behaviour preservation from exploration, rather than assume that extra nodes, more throttle or more generations will solve both.

\appendix
\section{Champion inventory}
The two numbers in the hidden-node column are stored/effective counts. Link counts are enabled/evaluated links. The failed seed has no completed mean lap time.
\footnotesize
\setlength{\LTpre}{0pt}
\setlength{\LTpost}{4pt}
\begin{longtable}{lrrrr}
\toprule
Circuit / condition / seed & Hidden & Links & Used inputs & Mean lap (s) \\
\midrule\endhead
@@CHAMPION_ROWS@@
\bottomrule
\end{longtable}
\normalsize

\section{Reproducibility}
Run the saved script from the project root, choosing a new analysis output folder:
\begin{verbatim}
.venv/bin/python -m unittest tests.test_evolution_analysis
.venv/bin/python analysis/main_study/evolution.py \
  --output analysis/reports/evolution-rerun
\end{verbatim}
The two training batch paths can be supplied with \texttt{--study} and \texttt{--conservative}. Outputs include six block reports, tables, vector figures, network diagrams, hashes and exact source copies. The curated document retains only the figures needed to read this article; raw recordings and generated per-run tables remain outside Git.

To compile, run \texttt{pdflatex RESEARCH\_ANALYSIS.tex} twice from the document folder, or upload the folder and its \texttt{figures/} directory to a LaTeX editor. The article requires no bibliography processor or shell escape.

\small
\begin{thebibliography}{9}
\bibitem{stanley2002} K. O. Stanley and R. Miikkulainen. Evolving Neural Networks through Augmenting Topologies. \emph{Evolutionary Computation}, 10(2):99--127, 2002. \url{https://nn.cs.utexas.edu/downloads/papers/stanley.ec02.pdf}.
\bibitem{neatcode} CodeReclaimers. \emph{neat-python}, version 2.0.0, reproduction and genome implementation. \url{https://github.com/CodeReclaimers/neat-python/tree/v2.0.0/neat}. The exact installed files inspected for this analysis are saved with the execution and identified by SHA-256 hashes.
\end{thebibliography}
\end{document}
'''
    replacements = {'@@CHECKS@@': f'{sum(data["audits"].checked.values()):,}',
                    '@@ORIGIN_ROWS@@': generation_rows, '@@PAIR_ROWS@@': pair_rows,
                    '@@PACE_ROWS@@': rows, '@@CHAMPION_ROWS@@': champion_rows,
                    '@@OLD_OFF@@': f'{100*original["last20_offspring_median"]:.2f}',
                    '@@NEW_OFF@@': f'{100*conservative["last20_offspring_median"]:.2f}',
                    '@@OLD_POP@@': f'{100*original["last20_success_median"]:.1f}',
                    '@@NEW_POP@@': f'{100*conservative["last20_success_median"]:.1f}'}
    for key, value in replacements.items():
        text = text.replace(key, value)
    if '@@' in text or '\u2014' in text:
        raise ValueError('Unresolved LaTeX placeholder or prose style issue')
    (output / 'RESEARCH_ANALYSIS.tex').write_text(text)
