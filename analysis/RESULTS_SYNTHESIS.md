# Population analysis synthesis

The current figures and checked tables are in the [research notes](research/README.md). Paths under `analysis/reports/` below refer to locally generated reports, which are not committed. The population-stage command in the [analysis code guide](main_study/README.md#run-the-population-stage) regenerates those reports in a new folder. Original training and transfer recordings are available from the [outputs index](../outputs/README.md).

Updated 14 December 2026. The original population findings and the later conservative follow-up are kept separate below.

## What the new analysis adds

I extended the population analysis to reproduction, species, effective network structure and pace, using the five conservative Spielberg runs uploaded after the original study. All 25 runs reached 350 generations and 17,500 evaluations. The combined records contain 437,500 evaluations and 8,750 complete populations.

The conservative follow-up improves how often new individuals complete the task in several seeds, but it does not solve the exploration problem. Four of its five champions complete three laps. Seed 44 never completes even one lap, and all five populations stay in one species. A finished training job is therefore different from a solved driving task.

| Spielberg measurement | Original full NEAT | Fixed topology | Conservative NEAT |
| --- | ---: | ---: | ---: |
| Successful selected champions | 5/5 | 5/5 | 4/5 |
| Last-20-generation population completion, median across seeds | 12.1% | 16.6% | 29.9% |
| Last-20-generation new-offspring completion, median across seeds | 4.46% | 9.35% | 26.98% |
| Final population completion, median across seeds | 10% | 20% | 26% |
| Successful champion mean lap, median | 271.35 s | 263.59 s | 232.38 s, among four successes |

These are different endpoint summaries. The last-twenty-generation values average each run's final twenty populations, then take the median across five runs. The final-generation values use one population per run. Conditional lap times exclude failed attempts while keeping the success denominator visible.

**Did the population gain knowledge?** The original search did find successful controllers and improve median progress. Its weakness was that most new individuals still failed. The conservative runs provide direct parent IDs, so I can check parent outcomes rather than infer an entire family tree from species. Offspring completion improves without extra elite copies, but successful parents still often produce failed children. Several mutation settings change together, so I cannot assign that difference to one operator.

**Why was fixed topology competitive?** Its champion is faster in four of five original matched Spielberg pairs. Heading error, offset, rays and map lookahead already provide useful control information, and many successful controllers need no hidden nodes. Full NEAT starts with the same direct architecture. It did not lack access to that class; it followed a different search through weights and structures. The fixed champions all share a graph but have very different times, so topology alone cannot explain pace.

**What do the topology and failure comparisons show?** I rebuilt the actual feed-forward networks, separating stored genes from evaluated nodes and links. The failed conservative seed 44 has one effective hidden node and 24 evaluated links, a size that overlaps successful networks. For other failed members, only size and outcome records are available. I cannot reconstruct an arbitrary failed genome or identify a critical missing edge from counts alone.

The [research notes](research/README.md) contain the current explanation, graphs, PDF and LaTeX source. They include best, median and worst times across successful champions, within each champion's three laps, and among successful members of the final population. Those are three separate comparisons. The new conservative champions have not been tested for transfer.

## Original population findings, reviewed

The main finding is that evolution produced successful drivers early, while most evaluated individuals continued to fail. The centre of the population improved from its initial near-zero performance, but final-population completion remained between 8% and 28%. Fitness distributions show a large gap between the population centre and its best individuals. The dominant failure also changed: initially most individuals stalled, whereas final populations more often went off track.

This establishes that learning occurred, but successful driving remained concentrated in a minority of evaluated individuals. The later reproduction and species analysis above now tests part of the explanation.

## The question and the data

The population analysis asks whether improvement spreads through the evaluated population or mainly appears in a few successful individuals. A best-so-far curve alone cannot answer this, because it retains the strongest result encountered during a run.

The analysis covers twenty training runs: five full-NEAT seeds on each of Spielberg, Monza and Budapest, plus five fixed-topology seeds on Spielberg. Every run used fifty individuals and reached 350 evaluated generations, giving 17,500 evaluations per run. In total, the analysis examined **350,000 evaluations and 7,000 complete populations**. The driving target was three laps from a stationary start.

The same five seeds were used within each condition. Comparisons are aligned by finished evaluation count. The first generation is recorded as generation 0 and ends at fifty evaluations; the last is generation 349 and ends at 17,500.

## How to read the population measurements

| Measurement | What it tells me |
| --- | --- |
| Population completion | The fraction of the fifty evaluated individuals that finish all three laps |
| Median progress | How far the centre of that population gets towards the full three-lap distance |
| Median fitness | The score at the centre of the evaluated population |
| Mean fitness | The average score, which can rise when a successful minority receives large rewards |
| Generation best | The highest score in that particular evaluated population |
| Best so far | The highest score encountered anywhere earlier in the run, including the current generation |
| Population quartiles | The boundaries of the middle half of the fifty evaluated scores |

For example, 10% population completion means five successful evaluations out of fifty. Progress uses a different denominator: one lap represents approximately 33.3% of the full three-lap target. A population median progress of 1% therefore describes limited partial progress, even if its champion finishes the task.

The independent repeats are the five evolution seeds within each condition. Individuals, repeated elites and neighbouring generations are related observations. The analysis does not treat the 350,000 rows as 350,000 independent experimental repeats.

## Block 1 The records were internally consistent

Before interpreting learning, I reconciled the individual evaluation rows with the generation, species and champion summaries. The checks covered evaluation identity and order, population sizes, completion and lap timing, reward accounting, species membership, fixed-topology invariants and champion selection.

No inconsistencies were found in those checks. This supports using the saved records for the population analysis. It verifies the consistency of the measurements and their summaries; it does not validate the realism of the physics or establish that the reward is optimal.

**What I can say:** the population findings are based on complete, reconciled records. Block 1 report (`reports/main-study-20261203-population/01-record-audit/REPORT.md`).

## Block 2 Successful driving remained a minority outcome

### First success appeared early

Across all twenty runs, the first fully successful evaluation appeared between evaluation 255 and evaluation 2,424. Every run continued to 17,500 evaluations. Finding a first driver capable of completing three laps therefore happened well before the final budget in every run.

First success is an event for one individual. The population curves show how common success becomes afterwards, which is a separate question.

### Final population completion stayed low

| Condition | Final three-lap completion, median and range across seeds | Final population median progress, median across seeds |
| --- | --- | ---: |
| Spielberg, full NEAT | 10% (8% to 18%) | 1.3% |
| Monza, full NEAT | 18% (12% to 28%) | 4.9% |
| Budapest, full NEAT | 12% (10% to 24%) | 0.6% |
| Spielberg, fixed topology | 20% (12% to 26%) | 3.5% |

Each row summarises five runs. In the progress column, I first calculated the median within each population, then took the median of those five values.

The final population median progress exceeded its initial value in every run. Improvement therefore reached the centre to some extent. But the condition medians remained far below one complete lap, and most final-population members did not finish the full task.

The fixed-topology condition also retained minority success, despite its higher median final completion on Spielberg. These population endpoints describe the observed conditions; the detailed paired algorithm comparison remains a separate analysis.

### The final snapshot is not the whole learning history

Completion fluctuates between generations. To check whether the final generation alone gave a misleading impression, I also calculated mean completion across the last twenty complete generations of each run.

| Condition | Median final-generation completion | Median of the last-twenty-generation mean completion |
| --- | ---: | ---: |
| Spielberg, full NEAT | 10% | 12.1% |
| Monza, full NEAT | 18% | 19.3% |
| Budapest, full NEAT | 12% | 18.7% |
| Spielberg, fixed topology | 20% | 16.6% |

The window changes the precise percentages, especially on Budapest, but still shows minority success. It is an exploratory summary of recent populations, not a convergence test or a set of additional independent repeats.

**What I can say:** evolution discovered successful individuals, while broad population competence remained limited. Block 2 report (`reports/main-study-20261203-population/02-completion-and-progress/REPORT.md`).

## Block 3 The best individuals were far ahead of the population centre

### The median and mean tell different parts of the story

The fitness distributions support the completion result. The following values summarise the final generation:

| Condition | Population median fitness, median across seeds | Generation-best fitness, median across seeds |
| --- | ---: | ---: |
| Spielberg, full NEAT | 0.015 | 3.793 |
| Monza, full NEAT | 0.055 | 3.861 |
| Budapest, full NEAT | 0.006 | 3.867 |
| Spielberg, fixed topology | 0.038 | 3.809 |

There is a large gap in every condition. The best column refers to the current generation's winner. The best-so-far curve additionally retains earlier winners.

A rising population mean can coexist with a low median because successful individuals receive much higher scores. The median is less affected by that high-scoring minority. Looking at the mean, median, quartiles and best together shows how unevenly performance is distributed.

### Completion contributes strongly to mean fitness

The objective adds validated progress, a completion contribution of 2, a time bonus and a speed bonus, then subtracts the pedal-overlap penalty. The completion contribution is derived from the recorded success flag; the audit checked that all components reconstruct total fitness.

In the final populations, the completion contribution accounts for roughly 49% to 53% of mean fitness across conditions. The explicit speed contribution accounts for about 2% to 3%. This helps explain why a successful minority can lift the population mean substantially.

These are arithmetic contributions under the existing objective. They do not establish that a reward weight caused the population pattern. Speed also affects completion time and therefore the time bonus. A small explicit speed contribution alone is insufficient evidence that the speed reward should be increased.

### Successful members also differ in pace

Completing the task does not imply matching the selected champion's speed. For example, in Monza seed 43, twelve of the final fifty individuals completed three laps. Their median mean lap time was 529.91 s, compared with 333.65 s for the selected champion.

Population pace summaries include only individuals that completed the full task and retain the successful count. Failed-attempt duration is not a lap time. The reported mean lap times include the standing-start lap, and comparisons stay within the same circuit.

**What I can say:** the best individuals and the population centre have very different performance. Mean fitness alone would hide part of that gap. Block 3 report (`reports/main-study-20261203-population/03-fitness-and-rewards/REPORT.md`).

## Block 4 The kind of failure changed during evolution

Initially, stalled episodes accounted for an average of 76% of each condition's evaluated population. By the final generation, off-track endings were the dominant failure category.

| Condition | Final off-track fraction of the whole population, mean across seeds | Off-track fraction among failures, mean across seeds |
| --- | ---: | ---: |
| Spielberg, full NEAT | 51.2% | 57.7% |
| Monza, full NEAT | 50.4% | 62.3% |
| Budapest, full NEAT | 50.8% | 60.1% |
| Spielberg, fixed topology | 52.4% | 64.9% |

The first percentage includes successes in its denominator. The second excludes successful individuals. For example, Spielberg full NEAT has off-track endings in about half of the final population and in about 58% of its failures, when the run-level fractions are averaged across seeds.

The pattern supports a shift away from widespread initial inactivity towards driving attempts that often leave the road. Stalling remains present, and invalid-progress and time-limit outcomes also occur. Invalid progress is a recorded gate/progress validation failure; it is kept as a separate category.

The terminal reason identifies how an episode ended. It does not show whether an off-track departure was caused by steering, braking, excessive speed or a grip limitation. Full trajectories were not saved for every population member, so this block cannot map every failure to a corner or reconstruct its physical cause.

**What I can say:** the failure profile changed during learning, with road departure becoming a common terminal outcome. The causes still need investigation. Block 4 report (`reports/main-study-20261203-population/04-failure-modes/REPORT.md`).

## What the population analysis establishes

Taken together, the four blocks show internally consistent records, early discovery of successful controllers, modest improvement at the population centre and a persistent high-scoring minority. At the final budget, most evaluated individuals still fail, often by leaving the road.

Low population completion does not by itself mean that evolution failed as an optimiser: it did find successful controllers. It does answer the broader population question by showing that competence was unevenly distributed. It also gives a reason to investigate why successful behaviour is not more widespread among the evaluated individuals.

The original population records alone cannot attribute that pattern to a particular mutation rate, selection rule or structural operator. The conservative follow-up supports a change in offspring reliability, but still varies several settings together. Neither analysis establishes that more generations would solve the remaining failures.

## How to explain the figures

1. Open the completion curves (`reports/main-study-20261203-population/02-completion-and-progress/completion.png`). Each coloured curve is one seed; the black line is their pointwise median. It describes current-population completion rather than cumulative success over the whole run.
2. Use the progress curves (`reports/main-study-20261203-population/02-completion-and-progress/progress.png`) to show how the population centre changes. The vertical scale refers to the three-lap distance. A low value can coexist with a successful champion.
3. Show the fitness panels (`reports/main-study-20261203-population/03-fitness-and-rewards/fitness-by-seed.png`). Each panel is one run. The shaded band contains the middle half of that population's scores; it is not a confidence interval across seeds.
4. Finish with the final outcome bars (`reports/main-study-20261203-population/04-failure-modes/final-outcomes-by-seed.png`). They show the outcome composition for every seed, making the unsuccessful majority and the variation between runs visible.

## A short version to say in the meeting

> I started by checking the whole population rather than only the champion. The analysis covers 350,000 evaluations across 7,000 complete populations, and the individual records agree with their saved summaries.
>
> The first successful drivers appeared relatively early, between 255 and 2,424 evaluations. But success stayed concentrated in a minority. At the final generation, only 8% to 28% of each population completed all three laps, and median progress remained low. The last-twenty-generation summary supports the same broad picture.
>
> Fitness is also strongly uneven. The best individuals are far ahead of the median, and the completion contribution helps a successful minority raise the population mean. That is why I analysed the distributions and reward components together.
>
> Failure modes changed as well. Initially most individuals stalled; by the end, about half of each population went off track on average. I can describe that shift, but the terminal records alone do not identify its physical cause.
>
> I have now checked reproduction and species as well. Conservative mutation improves offspring completion in several seeds, with fewer retained elites, but every run stays in one species and one never solves the task. That shows a trade-off between preserving useful behaviour and finding a solution.

## Questions to be ready for

**Did the whole population improve?**

Median progress improved from its initial near-zero value in every run, so improvement reached the centre to some extent. The final centre still performed poorly, and most individuals failed the full task. The result is partial and uneven population improvement.

**Why does the champion look good while most individuals fail?**

The champion retains the strongest result found during the run. The current population contains a broader set of evaluated individuals, including offspring with changed parameters or structure. Those individuals are not guaranteed to reproduce the champion's behaviour. Explaining the observed size of the gap requires the remaining evolutionary analysis.

**Does this prove that diversity is too low or mutation is too aggressive?**

No. Fitness spread and completion rates describe performance. They do not directly measure genetic diversity or isolate the effect of mutation. Species and genetic-distance histories are the next evidence to examine.

**Should training just continue for longer?**

First success already happened early, and population completion continued to fluctuate. These results do not guarantee that extra generations would spread successful behaviour through the population. The current learning histories should be understood before proposing a new training condition.

**How many independent repeats are there?**

Five seeds per condition. Population members, repeated elites, neighbouring generations and laps are not independent repeats. The tables report descriptive medians and ranges rather than treating every evaluation as a separate statistical sample.

## Evidence and next step

The population report index (`reports/main-study-20261203-population/REPORT.md`) links the four detailed blocks. The reproducibility record (`reports/main-study-20261203-population/REPRODUCE.md`) retains the exact command, code copies, software versions and input hashes. The [code guide](main_study/README.md) explains what the calculations do and why. Reviewed executions produced identical derived numerical tables, and the training recordings were left unchanged.

Reproduction, species, effective topology and pace are covered by the [December 14 research analysis](research/README.md). The remaining original-study work is the geometric and spatial interpretation of the completed transfer tests. Testing transfer of the conservative controllers would be a separate follow-up.
