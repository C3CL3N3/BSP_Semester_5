# Population evolution and circuit transfer analysis plan

The current figures and checked tables are in the [research notes](research/README.md). Paths under `analysis/reports/` below refer to locally generated reports, which are not committed. The population-stage command in the [analysis code guide](main_study/README.md#run-the-population-stage) regenerates those reports in a new folder. Original training and transfer recordings are available from the [outputs index](../outputs/README.md).

Updated 1 December 2026.

Progress update, 14 December: the original four population blocks have been reviewed. The [research analysis](research/README.md) now adds species, reproduction, effective controller graphs, the paired fixed-topology comparison and pace summaries. It includes a separate exploratory five-seed conservative Spielberg follow-up. All 25 training runs reached their evaluation budgets, but conservative seed 44 never solved the circuit. The remaining work is the geometric and spatial interpretation of the original transfer results and any separately planned conservative transfer tests. The future-tense sections below preserve the original analysis plan; they are not a claim that completed blocks are still pending.

I will start with the population: did most individuals improve, or did evolution mainly produce a few good drivers? I will then examine species and controller structure, compare full NEAT with fixed topology, and test the frozen champions on the other circuits.

The main training batch is finished. This plan develops the [experiment protocol](../EXPERIMENT_PROTOCOL.md) into a practical analysis order. The first-look report (`reports/first-look-study-20261126-053354-965748Z/REPORT.md`) has already been inspected, so this is not a new preregistration. Additional summaries defined here will be labelled exploratory.

Execution update, 2 December 2026: all sixty transfer-study episodes finished in `outputs/transfer-study-20261202/`. All twenty own-circuit checks reproduced the saved terminal metrics exactly before the forty cross-circuit tests. The driving code matches the frozen study. Python and NumPy versions differ from the training machine and are recorded explicitly. The transfer results (`../outputs/transfer-study-20261202/RESULTS.md`) contain the initial outcome table; detailed population and transfer interpretation remain to be done. Commands for checking and watching the batch are in the [analysis README](README.md#main-study-transfer-tests).

Analysis update, 3 December 2026: the population stage (`reports/main-study-20261203-population/REPORT.md`) contains separate reports for record reconciliation, completion/progress, fitness/reward accounting and failure modes. The commented scripts, execution commands and copied source are retained with the reports. Species/diversity and the later structural/comparative/transfer blocks remain to be analysed.

## Study data and comparison rules

The source batch is `outputs/study-20261126-053354-965748Z/`. Its `runs/` folder contains the twenty training runs.

| Condition | Circuits | Seeds | Runs |
| --- | --- | --- | ---: |
| Full NEAT | Spielberg, Monza, Budapest | 42 to 46 on each circuit | 15 |
| Fixed topology | Spielberg | 42 to 46 | 5 |

Every run reached 350 complete generations with population 50, or 17,500 finished evaluations. The batch therefore contains 350,000 evaluation records. Training used three laps and compatibility threshold 2.0. These settings will stay unchanged for this analysis.

The independent repeat is a training run, with five seeds per condition. The 50 members of a generation, repeated elites, neighbouring generations and the three laps are not extra independent repeats. Species IDs and genome IDs are local to a run.

I will use finished evaluation count as the main learning-budget axis. Recorded generation 0 is the initial evaluated population and ends at 50 evaluations. Generation 349 ends at 17,500. A generation-best score describes that population; an all-time champion score describes the best result encountered so far. I will label them separately.

The agreed checkpoints are:

| Finished evaluations | Generations evaluated | Recorded generation index |
| ---: | ---: | ---: |
| 1,000 | 20 | 19 |
| 2,500 | 50 | 49 |
| 5,000 | 100 | 99 |
| 10,000 | 200 | 199 |
| 15,000 | 300 | 299 |
| 17,500 | 350 | 349 |

Plots will show individual seed curves, then a clearly labelled median and range across seeds where useful. A within-population interquartile range and a between-seed range describe different things and will never share an ambiguous shaded band. Fitness and lap times will be compared within a circuit. Completion and normalised progress can be displayed across circuits, without assuming equal difficulty.

## Check the records before calculating results

The first-look check found all twenty jobs complete, one runtime source identity, no frozen-file integrity issues and verified champion reloads. Before the full analysis I will also reconcile the individual records with the generation summaries.

For each run I will check:

- Exactly 17,500 evaluations, with unique `(generation, genome_id)` keys and 50 evaluated genomes in each generation. Repeated IDs in different generations are allowed.
- Recomputed fitness summaries, completion counts and termination counts agree with the recorded generation summaries. Counts must agree exactly; recomputed floating-point summaries will use relative tolerance `1e-10` and absolute tolerance `1e-12` to allow for aggregation rounding.
- Species memberships account for all evaluated individuals, and species success counts sum to the generation total.
- Completion agrees with the three-lap target. Missing lap times remain missing; unsuccessful episode duration is not a completed race time.
- The saved final champion agrees with its training evaluation. A snapshot of a generation winner will not be assumed to be the all-time champion.
- Fixed-topology genomes retain zero hidden nodes and 48 enabled connections in every generation. The manifest confirms the matched initial populations for the full/fixed seed pairs.

Source JSON files will remain unchanged. I will keep one run-level inventory with circuit, algorithm, seed, budgets, source identity and any discrepancies. An unresolved inconsistency will be investigated before the affected comparison is interpreted.

## First analysis of population performance

### Completion and partial progress

This is the first result I will work on. For each generation I will calculate the fractions completing at least one lap, at least two laps and all three laps, using all 50 evaluated individuals as the denominator. One-lap and three-lap counts are already in the generation records; two-lap counts come from `evaluations.json`.

I will plot three-lap completion against finished evaluations, with separate panels for the three full-NEAT circuits. The Spielberg fixed-topology curves will appear in the later algorithm comparison. A second figure will show progress milestones and the median and quartiles of `progress_fraction`, which uses the full three-lap distance as its denominator.

I will report completion and progress at every agreed checkpoint, including the initial population as a reference. This separates several possible outcomes: more individuals reaching the first lap, more completing the full task, or only a small successful minority improving.

For each run I will identify the first fully completed three-lap evaluation. The evaluation list preserves serial evaluation order, so its one-based position gives the finished-evaluation count to first success. I will verify that ordering against the generation boundaries before using it. If that ordering cannot be established, I will report the end of the first successful generation at 50-evaluation resolution instead. A run without success will be labelled as not reaching the event within its budget, rather than assigned a false event at 17,500.

First success can be fragile. As an additional descriptive check, I will report the mean completion fraction across the final 20 complete generations, alongside the final-generation value. This window is a newly defined exploratory summary; it does not replace the agreed checkpoints or demonstrate convergence. It averages population snapshots, including repeated elites, rather than counting independent drivers.

### Fitness distribution and reward components

For each run I will show generation best, median and mean fitness, with the population's 25th to 75th percentiles. The best-so-far curve will be a separate labelled line or panel. At the agreed checkpoints I will show the individual fitness and progress distributions, retaining the run grouping.

The main question is whether the centre and lower part of the population improve with its best individual. I will describe the best-to-median gap together with completion and progress. Fitness spread alone is not useful diversity: a wide spread can simply mean many failed drivers and one successful elite.

I will reconstruct the recorded objective from its saved settings:

```text
fitness = progress_fraction
          + completion_weight * completed
          + time_bonus + speed_bonus - overlap_penalty
```

The completion contribution is derived from `completed` and the saved weight; it is not a separate measured column. I will check this reconstruction against total fitness, then plot population means of the components at the checkpoints. This will show whether score gains mainly reflect reaching more track, completing the task, or driving completed episodes faster.

Champion lap time and the lap times of successful population members will be shown separately. Population lap-time summaries will always include the successful count and total denominator. A faster median among successful individuals can coincide with fewer successful individuals, so I will interpret both together. The main lap metric remains the three-lap mean, including the standing-start lap. Laps two and three can be shown separately as a secondary pace description.

### Failure modes

I will plot termination reasons over the evaluation budget as fractions of the entire evaluated population. The categories come from the recorded reasons, including completion, off-track, stalled, wrong-way and time-limit outcomes where present. At the checkpoints I will also report the composition among failures, with its different denominator stated.

This distinguishes learning to stay on the road from learning to finish in time. I cannot locate every population failure on a map, because full trajectories were not saved for every evaluated genome. Spatial failure analysis will use the saved champion and transfer trajectories only.

**First deliverable:** population learning curves, checkpoint distributions, reward components and failure plots, with a short account of whether improvement reaches the population centre. This can be completed while transfer preparation is underway.

## Species and genetic diversity

I will use `species_history.json`, generation distance summaries and individual species assignments to describe how the population is organised during learning.

| Measurement | Figure or summary | Interpretation |
| --- | --- | --- |
| Number and size of species | Count curves and per-run stacked size plots | Whether several groups coexist or one dominates |
| Observed persistence and age | First and last observation, recorded age, final survivors | Which groups persist; species surviving at the final generation have an unfinished observed lifetime |
| Species fitness and completion | Mean/best fitness and `success_count / evaluated` | Whether successful drivers occur in several species |
| Population genetic distances | Recorded pairwise mean, median, maximum and fraction below threshold | Genetic spread beyond the species count |
| Distance to the generation best | Checkpoint scatter plots against fitness and completion | Whether nearby genotypes have similar measured outcomes |

Species comparisons will stay within each run. Species 2 on Spielberg seed 42 is not the same group as species 2 in another run. I will show all five runs in compact panels rather than select the most interesting species history.

A population of 50 has 1,225 unordered genome pairs. Those distances are dependent measurements, not 1,225 independent observations. I will use the summaries already recorded and compare run-level trends. Distance to the generation best also changes its reference when the winner changes, so a change in that curve does not directly measure movement towards the final champion.

I will retain the protocol's nearest-neighbour view at the agreed checkpoints, using the recorded `best_genome_id` to preserve the actual reference in a fitness tie. It will show that reference and up to ten nearest evaluated neighbours, with fitness difference, completion, network counts and shared-species status. It will not be interpreted as similarity of driving lines.

Threshold 2.0 remains part of the frozen design. The existing study can describe diversity under that threshold; it cannot establish that threshold 2.0 is optimal. Parent choices and complete ancestry are not recorded, so I will not claim to reconstruct family trees, mutation events or reproductive success from species persistence alone.

**Second deliverable:** species histories and genetic-diversity trends connected to the population completion curves.

## Controller structure and the fixed topology comparison

### How network size develops

For the full population I will plot the mean, median and quartiles of stored hidden nodes, enabled connections and total connections over the evaluation budget. Individual counts in `evaluations.json` support these distributions; the generation summaries alone contain only some means.

At the agreed checkpoints I will compare network size with fitness and completion within each run. These are descriptive associations. Selection, weights and structure evolve together, so a larger or smaller network performing well does not establish a causal effect of size.

The first look found sparse selected champions, often with few hidden nodes. I will therefore examine both reduction and growth. A change in the population's connection count cannot by itself identify a deletion event: selection can also change the population average.

### Saved network diagrams and structural similarity

I will reconstruct the initial direct architecture and inspect the saved generation winners at snapshot generations 50, 100, 200 and 350, where available. Their recorded generation indices are 49, 99, 199 and 349. I will also inspect each final all-time champion, which may have originated earlier than generation 350.

For each saved controller I will report:

- Stored hidden nodes, total connections and enabled connections.
- The graph actually retained for evaluation by the feed-forward network builder, distinguishing unused genes from executed structure.
- Input-to-output paths, direct and hidden routes to steering, throttle and braking, and longest input-to-output path.
- Which observations can reach each control output, with bias-only contributions distinguished from paths carrying observation inputs.

Connectivity does not prove a numerical influence: zero weights, saturation and particular driving states can change what matters during an episode. I will keep structural reachability separate from claims about input importance.

The final diagrams will include all five seeds per condition, with inputs and outputs in a consistent order. Hidden-node identifiers are historical labels. Any claim of identical topology will require an exact graph comparison that preserves input/output identities and allows hidden-node relabelling. Matching node and edge counts alone is insufficient. Weights and biases will be treated separately from unweighted topology.

Full numeric genomes are available for champions and saved snapshots, not for every successful population member. Structural conclusions based on those genomes therefore concern selected controllers. The generation-best connectivity records provide a wider view of winner structure, but not every individual's weights or ancestry.

### Full NEAT versus fixed topology on Spielberg

I will pair seeds 42 to 46 using the verified matched starting populations and compare equal evaluation budgets. The main outcomes are first success, population completion, population progress and selected champion mean lap time. Network size explains what structure was used rather than serving as a performance score.

For each checkpoint I will show paired values and differences for population completion, median progress and median fitness. Final champion pace will be compared only with completion status shown. The first-success comparison will use the full learning history. The final-20-generation completion summary will remain exploratory.

The direction of a difference will be explicit: positive percentage points for `fixed minus full` means more population completion; positive seconds for `full minus fixed` means the fixed champion is faster. I will show every seed, not only the median or number of wins.

This tests topology evolution against weight/bias evolution on the original direct architecture on Spielberg. It does not compare NEAT with every possible fixed architecture. If full NEAT does not outperform this comparator, that is still informative. I will not change the transfer sample or tune the design in response to that result.

**Third deliverable:** population complexity curves, labelled saved-network diagrams and a paired Spielberg comparison. Effect sizes and seed variation will be the main evidence. With five pairs and several related outcomes, I will avoid a broad search for significant p-values. Any later inferential test will be exploratory, state its assumptions and account for repeated comparisons.

## Frozen champion transfer experiment

### Sample and selection

I will keep the all-time highest-fitness fully evaluated champion already selected by training for every run. Exact ties follow the training recorder's first-encountered rule. There will be no selection using target-circuit results, fine-tuning, weight changes, input rescaling or extra training.

| Source controllers | Targets per controller | Own-circuit checks | Cross-circuit episodes | Total |
| --- | ---: | ---: | ---: | ---: |
| 15 full-NEAT champions | 3 | 15 | 30 | 45 |
| 5 fixed-topology Spielberg champions | 3 | 5 | 10 | 15 |
| All selected champions | 3 | 20 | 40 | 60 |

One deterministic episode per controller and target is sufficient for the planned condition. Repeating an identical episode is a reconstruction check, not an additional experimental repeat. The three target outcomes from one controller remain related measurements.

### Exact reconstruction before launch

The targets will use the **embedded frozen track configurations from the study runs**, including reference points, start orientation, 12 m road width, checkpoint layout and boundary-contact rule. Raw track assets can have different width or gate settings and must not silently replace these study copies.

The car, physics, observation normalisation, control mapping, time steps, three-lap target and fitness will remain those of the frozen study. Only target geometry and its prescribed episode limit change:

| Target | Simulated episode limit |
| --- | ---: |
| Spielberg | 1,740 s |
| Monza | 2,940 s |
| Budapest | 2,040 s |

The limit belongs to the target, regardless of the controller's training circuit or algorithm. Each episode starts from the target's standard stationary pose, with fresh vehicle and progress state.

The present `transfer.py` takes the source config, replaces its track using `--track`, and keeps the source episode limit unless `--max-seconds` is supplied. It does not automatically build the study matrix or select the target's frozen study settings. Before launching the batch I will add a small study runner that uses those embedded target settings explicitly, or extend the transfer entry point to accept them. I will not run the matrix by pointing unchanged commands at the raw `tracks/` assets.

I will record the evaluator's code and dependency versions and compare the simulation, physics, network-action mapping and NEAT loader with the frozen source. A difference must be resolved or documented as a separate version before evaluation. The wrapper and derived analysis code may be new; the driving semantics must match the study.

### Execution and validity checks

1. Prepare a manifest listing all sixty source-controller/target pairs. Include source batch/run, algorithm, seed, genome ID, champion file hash, target configuration hash, episode cap and evaluator identity.
2. Run each controller's own-circuit reconstruction before its cross-circuit episodes. Across the batch this gives twenty own-circuit checks. Require the same terminal metrics as the saved champion episode, including completion, termination reason, progress, lap times and fitness. The training reload check uses exact metric equality, so that is the starting requirement here too. The tolerance for recomputing aggregate statistics does not relax this reconstruction check.
3. If an own-circuit check differs, pause that controller's transfer tests and investigate reconstruction. Keep the failed check in the execution record. Do not treat it as another performance sample or choose another champion.
4. Run the remaining forty episodes without a live display. Start with one validated job to measure actual compute time, then use at most three independent processes if useful. Estimate the remaining wall time from measured execution, rather than confusing the simulated time caps with computer runtime.
5. Write each episode to a new folder. Mark pending, running, complete, interrupted or error status. A queue restart can skip verified completed episodes; an interrupted episode is rerun from its standard start and its earlier attempt is retained.
6. Verify sixty unique completed episode records before aggregation. A controller going off track or reaching the episode cap is a valid completed evaluation with driving failure. A crash or user interruption is not.

Each episode will save its effective config, identity/provenance, completion, normalised progress, laps, termination reason, total and lap times, fitness components, speed extrema where available, and trajectory with actions. The existing episode format provides most of these; the study runner must add the batch identity, hashes and status. Derived acceleration and spatial summaries will be labelled as derived.

Transfer results will live separately under `outputs/transfer-study-<timestamp>/`, with one folder per source run and target. Training outputs will remain unchanged. The manifest and final aggregate table will make the sixty expected results auditable.

### Main transfer results

The primary result will be a three-by-three matrix for full NEAT: training circuit in rows, target circuit in columns. Each cell contains five source champions.

I will show three complementary matrices or tables:

1. Three-lap completion as a count out of five, with the own-circuit diagonal identified.
2. Median and range of normalised progress across **all five** episodes, including failures.
3. Completed-episode mean lap time, median and range, with its successful count. An empty set of successes is `n/a`.

The five fixed Spielberg champions will have a separate target-by-target table and paired full/fixed seed comparison. They will not be added to the primary matrix as five extra full-NEAT repeats.

Time comparisons will stay within the same target. The five target-trained champions provide a useful reference for transferred pace, but they are not an optimal-driving benchmark. Failed-attempt duration and incomplete-lap averages will never be ranked as completed three-lap pace.

## Circuit geometry and explanation of transfer

I will calculate geometry from the same frozen reference paths used during evaluation. This can be prepared while transfer runs, but it does not require more training.

Following the protocol, I will sample each path every metre, use periodic wrapping at the finish line, and estimate signed curvature from the wrapped heading change over a 20 m window divided by 20 m. I will retain the continuous curvature profiles and repeat the summaries with a 40 m window to show smoothing sensitivity.

The circuit table will contain path length, absolute-curvature distribution, left/right turning distance and straight/curved path fractions. For the corner summary, contiguous regions with absolute curvature at least 0.005 per metre are merged across gaps of up to 10 m and retained if at least 20 m long. Those are reproducible analysis regions, not official named corners. The straight/curved classification will use the stated curvature threshold; merged corner regions will be reported separately.

For transfer trajectories I will plot first-lap speed, path offset, steering and throttle/brake against distance along the target path, together with curvature. Acceleration and braking will be described both through pedal commands and through speed change, since a throttle command does not guarantee acceleration. I will state any binning or smoothing applied and retain the underlying values.

Plots will end at failure. Missing sections will stay missing rather than become zero speed. Where projection wraps around the finish line, ordered validated progress will be used to distinguish laps and prevent artificial jumps. Path offset is relative to the reference line, which is not an established optimal racing line.

I will report each unsuccessful episode's final position, progress and nearby curvature, including the next 30 m and 100 m used by the controller's look-ahead inputs. This can suggest whether failure occurs around a sharp bend, direction change or straight-to-corner transition. With three circuits, such explanations remain descriptive; there is no basis for attributing transfer success to curvature alone.

All sixty episodes will appear in the outcome tables. Detailed driving plots will follow a stated rule rather than choosing an attractive example: show all seed traces in small panels where readable, or use one fixed seed across conditions for the main illustration and retain the other seeds in the supporting figures.

**Fourth deliverable:** validated transfer records, full-NEAT matrices, the separate fixed-topology comparison, a geometry table and spatial driving/failure plots.

## Files and reproducibility

I will reuse `analysis/study.py` for the exports it already supports. Its CSV generation summaries omit some fields from the original generation JSON, so the new analysis must read the source records for pairwise diversity, termination mappings and generation-best graphs.

Additional Python code will stay together in `analysis/main_study/`. It will be organised around the work actually needed: population summaries, saved-controller structure, transfer execution and transfer/geometry aggregation. I will add only scripts needed for those steps, rather than build a general experiment framework. No scripts or extra experiments are launched by this plan.

Generated outputs will go under `analysis/reports/main-study-<timestamp>/`. I will keep the run inventory, checkpoint and paired-difference tables, transfer aggregates, figure files and one written report. Tables and figures will retain circuit, algorithm, seed and budget. Large episode trajectories will remain in the dedicated transfer output folder rather than be duplicated into the report.

The final report will follow the same order as the work:

1. Population completion, progress, fitness distributions and failure modes.
2. Species, genetic diversity and changes in network structure.
3. Full NEAT versus the fixed direct architecture on Spielberg.
4. Cross-circuit transfer, geometry and observed driving behaviour.

The population, reproduction, species, topology and pace stages are now complete for the available records. The next unfinished stage is the circuit-geometry and spatial transfer analysis. No additional training is required to interpret the existing transfer batch. Any new transfer test for the conservative controllers must be labelled as a follow-up.
