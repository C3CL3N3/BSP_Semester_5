# Population analysis meeting keywords

The current figures and checked tables are in the [research notes](research/README.md). Paths under `analysis/reports/` below refer to locally generated reports, which are not committed. The population-stage command in the [analysis code guide](main_study/README.md#run-the-population-stage) regenerates those reports in a new folder. Original training and transfer recordings are available from the [outputs index](../outputs/README.md).

14 December 2026. Quick prompts for the original population study and conservative follow-up.

## New findings to explain first

- **25 runs / 437,500 evaluations:** original 20 plus five conservative Spielberg seeds.
- **All reached 350 generations:** computational completion, not necessarily driving success.
- **Conservative champions:** four of five solve three laps; seed 44 never completes one lap.
- **Spielberg last-20 population completion:** original 12.1%, fixed 16.6%, conservative 29.9%, medians of five run means.
- **New-offspring completion:** original 4.46%, fixed 9.35%, conservative 26.98%, using the same endpoint summary.
- **Elite copies:** conservative keeps two individuals, so the improvement is not caused by extra elite retention.
- **Discovery trade-off:** conservative seed 43 first succeeds at evaluation 15,940; seed 44 never succeeds.
- **Diversity:** all conservative runs stay in one species. The original full-NEAT Spielberg runs reach four or five.
- **Fixed topology:** faster champion in four of five original seed pairs. Full NEAT already starts in that architecture class.
- **Topology and weights:** identical fixed graphs give different pace. Stored gene counts can overstate the network actually evaluated.
- **Times:** conditional on success; failed attempts have no completed-race lap time.

Say: “The conservative settings improve how often offspring succeed in several runs, but reduce genetic spread and fail to discover a solution in one seed. Preserving a useful policy and finding one are different problems.”

The [research article and reports](research/README.md) contain the new evidence. The reminders below refer to the original twenty-run population stage.

## Main message

**Successful individuals appeared early. Population improvement stayed uneven. Most final individuals still failed.**

## Work completed

- **Population first:** analysed all evaluated individuals, alongside the champion.
- **20 runs:** five seeds per condition.
- **50 individuals × 350 generations:** 17,500 evaluations per run.
- **350,000 evaluations / 7,000 complete populations.**
- **Four blocks:** record checks; completion/progress; fitness/rewards; failure modes.
- **Reproducibility:** commented scripts, exact commands, input hashes, tables and figures saved.

## Block 1 Record checks

- **Reconciliation:** individual rows ↔ generation, species and champion summaries.
- **Checked:** identities, counts, laps, timing, rewards, fixed-network counts.
- **Result:** no inconsistencies found.
- **Meaning:** records support the analysis; physical realism is a separate question.

Say: “I checked that the population measurements agree with the saved summaries before interpreting them.”

## Block 2 Completion and progress

- **First three-lap success:** evaluation **255 to 2,424**, depending on the run.
- **Final budget:** 17,500 evaluations per run.
- **Final population completion:** **8% to 28%** across individual runs.
- **Final condition medians:**

| Condition | Three-lap completion | Median progress towards three laps |
| --- | ---: | ---: |
| Spielberg, full NEAT | 10% | 1.3% |
| Monza, full NEAT | 18% | 4.9% |
| Budapest, full NEAT | 12% | 0.6% |
| Spielberg, fixed topology | 20% | 3.5% |

- **Reading:** each cell summarises five runs; progress is the median of their population medians.
- **10% completion:** five successful evaluations out of fifty.
- **One lap:** approximately 33.3% of the full target distance.
- **Last twenty generations:** still minority success; supports the broad finding beyond one final snapshot.
- **Interpretation:** centre improved from near zero; typical final performance remained weak.

Say: “Finding a successful driver happened early, but successful behaviour did not become widespread in the evaluated populations.”

## Block 3 Fitness and rewards

- **Large best–median gap:** successful minority far ahead of population centre.
- **Example, Spielberg full NEAT:** final median fitness **0.015**; generation-best fitness **3.793**, both medians across five runs.
- **Mean fitness:** can rise because a few individuals score highly.
- **Median fitness:** describes the population centre.
- **Completion contribution:** about **49% to 53%** of final population mean fitness.
- **Explicit speed contribution:** about **2% to 3%**; speed also affects the time bonus.
- **Interpretation:** reward accounting explains the score composition; it does not isolate a causal effect of a reward weight.

Say: “The mean and champion curves would hide part of the picture, so I examined the median, quartiles and reward components as well.”

## Block 4 Failure modes

- **Initially:** stalled episodes averaged **76%** of each condition's population.
- **Finally:** off-track endings averaged about **half of the population** in every condition.
- **Among failures:** off-track endings averaged about **58% to 65%**, depending on condition.
- **Shift:** initial inactivity → driving attempts that often leave the road.
- **Separate categories:** stalled, off track, invalid progress, wrong way, time limit.
- **Limit:** terminal reason identifies the ending, not its physical cause.
- **Missing for most individuals:** full trajectories and failure coordinates.

Say: “The type of failure changed during learning. I can describe that shift, but I cannot yet attribute it to steering, braking or grip.”

## Figure prompts

| Open this figure | Point to explain |
| --- | --- |
| Completion curves (`reports/main-study-20261203-population/02-completion-and-progress/completion.png`) | Five seed curves; black pointwise median; success remains a minority |
| Progress curves (`reports/main-study-20261203-population/02-completion-and-progress/progress.png`) | Population centre stays far below the three-lap target |
| Fitness panels (`reports/main-study-20261203-population/03-fitness-and-rewards/fitness-by-seed.png`) | Best, mean and median differ; shaded band is within-population quartiles |
| Final outcome bars (`reports/main-study-20261203-population/04-failure-modes/final-outcomes-by-seed.png`) | Off-track and stalled outcomes remain common; all seeds visible |

## Interpretation reminders

- **Five independent seeds per condition.** Individuals, repeated elites and generations are related observations.
- **Descriptive findings:** medians and ranges; no significance claim from the evaluation count.
- **Champion:** strongest result encountered so far; current population is a different measurement.
- **Quartile band:** middle half of one population; not a confidence interval across seeds.
- **Poor population performance:** does not establish low genetic diversity or excessive mutation.
- **More generations:** no demonstrated guarantee of broader competence.
- **Now checked:** reproduction, parent outcomes where recorded, species, effective topology and paired pace.
- **Still open:** geometric and spatial interpretation of the original transfer results; transfer of conservative champions has not been tested.

## Closing sentence

“The original search found good individuals without a broadly reliable population. The follow-up improves offspring reliability in several seeds, but also reveals weaker exploration. Fixed topology is a strong baseline for the information-rich task I implemented.”

For the full explanation, see the [population synthesis](RESULTS_SYNTHESIS.md).
