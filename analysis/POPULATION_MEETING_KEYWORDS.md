# Population analysis meeting keywords

8 December 2026. Quick prompts for discussing the four completed population-analysis blocks.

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
| [Completion curves](reports/main-study-20261203-population/02-completion-and-progress/completion.png) | Five seed curves; black pointwise median; success remains a minority |
| [Progress curves](reports/main-study-20261203-population/02-completion-and-progress/progress.png) | Population centre stays far below the three-lap target |
| [Fitness panels](reports/main-study-20261203-population/03-fitness-and-rewards/fitness-by-seed.png) | Best, mean and median differ; shaded band is within-population quartiles |
| [Final outcome bars](reports/main-study-20261203-population/04-failure-modes/final-outcomes-by-seed.png) | Off-track and stalled outcomes remain common; all seeds visible |

## Interpretation reminders

- **Five independent seeds per condition.** Individuals, repeated elites and generations are related observations.
- **Descriptive findings:** medians and ranges; no significance claim from the evaluation count.
- **Champion:** strongest result encountered so far; current population is a different measurement.
- **Quartile band:** middle half of one population; not a confidence interval across seeds.
- **Poor population performance:** does not establish low genetic diversity or excessive mutation.
- **More generations:** no demonstrated guarantee of broader competence.
- **Next:** species sizes and persistence, successful members by species, genetic-distance trends.

## Closing sentence

“The population analysis shows early discovery of successful controllers, but a persistent gap between the best individuals and the population centre. My next step is to connect that pattern to species and genetic diversity.”

For the full explanation, see the [population synthesis](RESULTS_SYNTHESIS.md).
