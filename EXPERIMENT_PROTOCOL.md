# Experiment protocol: NEAT driving and transfer between circuits

Revised 26 November 2026

I want to use the recordings to explain what happens during evolution, then check whether a driver can handle another circuit. I am planning for at least one week of machine availability, with time afterwards to analyse the runs.

Codex helped organise and revise this document.

## 1. Questions

I will focus on three questions:

1. Does the population improve during training, or is improvement mostly limited to a few successful individuals?
2. Can a champion trained on one circuit complete another circuit without further training?
3. Does allowing topology to evolve improve learning compared with evolving weights and biases on the same fixed initial network?

The emphasis is on the evolutionary process: how the population, species and selected controller structures change, as well as whether a champion completes the task. I will replace the planned compatibility-threshold comparison with a fixed-topology comparison. Threshold 2.0 stays fixed in every main-study condition. This was chosen before main training; development runs showed additional species, without establishing a universally better threshold.

## 2. Circuits

I will use **Monza-derived, Spielberg-derived and Budapest-derived tracks**.

| Circuit | Existing asset | Approximate reference-path length |
| --- | --- | ---: |
| Monza-derived | `tracks/monza.json` | 5760 m |
| Spielberg-derived | `outputs/experiments/f1tenth-spielberg-champion28-20261113-162923/spielberg.json` | 3433 m |
| Budapest-derived | `tracks/budapest.json` | 4026 m |

Monza is based on a recorded position trace buffered into a road. Spielberg and Budapest come from scaled [F1TENTH centerlines](https://github.com/f1tenth/f1tenth_racetracks), pinned to revision `b95c4eff766f6367d66b310ea20cd2c9563712c0`. I chose Budapest before main training as a third layout to extend the transfer comparison. Its value as a different training condition will be assessed from the results, not assumed from the circuit name. These are the simulation's track representations, so their lap times cannot be compared directly with Formula 1 records or miniature-car results.

I will prepare separate study copies with a common **12 m road width** and **25 m requested checkpoint spacing**, without changing the path coordinates. The simulator distributes gates around each closed path, so their actual spacing may differ slightly from 25 m. The current Spielberg asset is 22 m wide and Monza requests 100 m spacing. Standardising these settings avoids changing road width and progress validation along with the circuit.

This gives a **3 × 3 transfer comparison**. The synthetic technical circuit is excluded. Each circuit has its own independently trained populations; training on all three in one batch does not mean that each agent trains on multiple circuits.

Before training, I will check the study assets, spawn positions and gates. I will also evaluate the same conservative baseline on all three circuits as a reference measurement. These are preparation and reference checks, separate from the short development pilot described below. A baseline failure will be reported and inspected; it does not automatically mean that learning is impossible.

## 3. Main training runs

I will train a fresh population separately on each circuit, using the same five evolution seeds: **42, 43, 44, 45 and 46**. That gives fifteen main training runs.

| Setting | Planned value |
| --- | --- |
| Population size | 50 |
| Finished genome evaluations per run | 17,500 |
| Generation ceiling | 350 |
| Wall-clock safety limit | 259,200 s per run, or 72 hours |
| Compatibility threshold | 2.0 |
| Target per episode | Three laps |
| Episode time limit | Length-based allowance: Monza 2940 s, Spielberg 1740 s, Budapest 2040 s |
| Initial population | Fresh random genomes, not an existing champion |
| Execution | Up to three independent training processes; serial genome evaluation within each |
| Saved intermediate champions | Every 25 generations |

At the maximum planned budget I will stop each run after 350 evaluated generations, corresponding to 17,500 finished evaluations at population 50. For that maximum, the initial population counts as the first generation; the generation tables therefore run from 0 to 349, and snapshot folders end at generation 0350. Both limits describe the same training budget. This extends training beyond the improvement observed at generation 328 in an earlier development run, without claiming that generation 350 guarantees convergence.

I will queue full-NEAT runs circuit first, then seed: Spielberg seeds 42–46, Monza seeds 42–46, then Budapest seeds 42–46. The five fixed-topology Spielberg runs follow. The manager starts the first three jobs and starts the next queued job as soon as any process finishes. There is no seed-wave or circuit-completion barrier, so the end of one circuit can overlap the start of the next. Each process evaluates genomes serially and uses one numerical-library thread. Source files, configs, job order and matched initial-population hashes are frozen before launch.

At the maximum planned budget, the main runs require **262,500 evaluations**. Each run stops at its agreed common evaluation quota, matching generation ceiling or 72 hours of training, whichever comes first. Reload, baseline evaluation, saving and plots happen afterwards and add to elapsed time. If a time-capped run falls short, I will report its actual evaluation count rather than treat it as a full-budget result.

The 15 main jobs are scheduled into three continuously filled slots. For a conservative maximum, five batches of three jobs bound the main queue. If every run takes its full 72-hour budget, main training can take up to **360 hours, or 15 days**, before finalisation overhead. The five fixed-topology comparison jobs need up to two additional batches, with up to **144 hours, or six days**. The complete batch therefore has a scheduling ceiling of **504 hours, or 21 days**, plus finalisation, transfer and interruptions. Summed over all 20 runs, the training allowances total 1440 process-hours. Parallel execution changes the calendar schedule, not the per-run learning budget.

I will reserve at least a week initially and allow the study to extend if needed. These are maximum allocations, not predictions of actual runtime. The completed short pilot can inform an estimate, but early populations often fail quickly and therefore overestimate the throughput of later successful populations. The pilot also ran without three competing training processes. I will record actual runtimes and will not assume a threefold speedup.

Three hundred and fifty generations remains the maximum planned target, not an unconditional commitment. The seed-143 pilot reached only 2955 evaluations in three hours. Its overall mean of 3.655 s per evaluation would give about 17.8 hours for 17,500 evaluations in isolation. This is a rough extrapolation: longer successful episodes, different circuits and concurrent execution can change the cost substantially.

Before launching the main batch, I will measure complete-generation throughput at three-process concurrency using development-only jobs. I will use those timings, the available calendar time and any confirmed HPC allocation to choose one common budget from 100, 200 or 350 generations (5000, 10,000 or 17,500 evaluations). I will record this choice before any main results are collected. The tables here show the maximum design. If resources are insufficient, I will reduce the common quota first, rather than selectively shorten difficult conditions or discard seeds. A run that later hits its 72-hour cap stays incomplete at its actual budget.

If even the reduced design is not feasible, I will document a scope amendment before launch. The priority is repeated-seed evolutionary analysis, cross-circuit transfer and the fixed-topology comparison, rather than a broad hyperparameter search.

## 4. Fixed-topology comparison

I will compare full NEAT with a fixed-topology condition on Spielberg, using the same five seeds and evaluation budget. The five full-NEAT reference runs already belong to the three-circuit experiment. Only five additional training runs are needed. This replaces the five threshold-1.5 runs, so the maximum design remains **20 unique training runs and 350,000 evaluations**, with a 72-hour maximum per run.

Both conditions start with 16 inputs, three sigmoid outputs, no hidden nodes and the same 48 direct connections. In the fixed condition I will set:

```text
node_add_prob = 0
node_delete_prob = 0
conn_add_prob = 0
conn_delete_prob = 0
enabled_mutate_rate = 0
enabled_rate_to_true_add = 0
enabled_rate_to_false_add = 0
```

Disabling only node and connection additions/deletions would leave enabled-state mutation available, which could still change the active topology. I will verify at each generation that every fixed-condition genome retains all 48 enabled direct connections and zero hidden nodes. The weights and output biases evolve with the same mutation settings as full NEAT. Response and activation settings remain fixed as before. Selection, crossover, speciation, fitness and simulation settings stay the same.

I will use identical initial weights and biases for each seed-matched pair and verify their initial-population fingerprints before evolution. The later random-number streams can diverge because the algorithms perform different mutation operations; matching seeds does not make later offspring equivalent.

The primary comparison will report completed evaluation count to first three-lap success, population completion rates, progress and the selected champion's completed-run mean lap time. I will show all five paired seed results at shared budgets, including unsuccessful runs. Network-size curves will show what structure full NEAT actually uses.

This compares topology evolution with weight/bias optimisation on the original direct architecture. It does not prove that full NEAT outperforms every possible fixed network. If full NEAT wins, the result concerns the combined structural operators, not node addition alone. If it does not win, that does not establish that topology evolution never helps on other tasks or budgets.

The comparison is limited to Spielberg to keep the workload manageable. I will not generalise its outcome to all three training circuits. I will keep the primary transfer condition unchanged regardless of these results.

### Why the episode limits differ

The earlier common 2400 s limit was a generous allowance, not an empirically calibrated requirement. Because the circuits differ in length, it gave short circuits more time per metre. I will instead use the same distance-based rule on every target circuit:

```text
nominal_three_lap_time = 3 * path_length_m / 12
max_episode_s = round_up_to_next_60_seconds(2 * nominal_three_lap_time)
```

The 12 m/s value is the conservative baseline's configured target speed, not its measured mean speed. The factor of two provides an explicit allowance for acceleration, corners and slower learners. This is a design choice rather than a demonstrated optimum, and it does not claim to equalise geometric difficulty.

| Circuit | Nominal three-lap time at 12 m/s | Episode cap |
| --- | ---: | ---: |
| Monza | 1440.04 s | 2940 s |
| Spielberg | 858.31 s | 1740 s |
| Budapest | 1006.46 s | 2040 s |

The baseline already failed on the narrowed Spielberg road, so I will not derive a limit from its failed-attempt duration. Each target circuit uses its listed cap for both training and transfer, independently of the source circuit or algorithm. Own-circuit checks therefore retain identical timing settings. Time-limit terminations will be reported explicitly. This revision changes the task relative to the earlier pilots, which remain development data only.

## 5. What stays fixed

I will build the study configs from the current root `config.json` and `neat.cfg`. Existing alternative configs have different defaults, so I will not use them unchanged.

The vehicle uses `dynamic_slip`: a planar bicycle model with axle wheel rotation, longitudinal slip, longitudinal load transfer, combined tyre-force saturation, drag and downforce. The car mass remains 760 kg and the speed cap 80 m/s. These are simplified demonstration parameters, not a calibrated real car.

Controller decisions occur every 0.05 s, environment updates every 0.01 s and internal integration every 0.001 s. The car starts stationary at a fixed pose on each circuit. The whole vehicle footprint must stay on the road and progress must cross the gates in order.

The network keeps the same 16 inputs: body velocities and yaw rate, heading error and path offset, nine boundary rays with 150 m range, and relative path headings 30 m and 100 m ahead. All normalisation scales remain fixed. These include ideal map information; this is not a camera-perception experiment.

There are three sigmoid outputs for steering, throttle and braking. Initial genomes have no hidden nodes and all 48 direct input-output connections. Full NEAT changes weights, biases and structure between episodes; the comparison condition changes weights and biases only. Network weights stay fixed while the car drives.

Apart from the structural-mutation and enabled-state settings in the fixed-topology comparison, all NEAT settings remain fixed: two elites per surviving species, a 20% parent pool within each species, ten-generation stagnation, and the existing mutation settings. Fitness-threshold stopping remains disabled.

## 6. Fitness

I will keep the current objective throughout the experiment. Let `D` be the target distance of three laps, `P` the maximum validated progress and `C` indicate completion of all three laps:

```text
progress_score = P / D
completion_bonus = 2 * C
time_bonus = 2 * 150 / (150 + mean_lap_time) if completed, otherwise 0
speed_bonus = 0.25 / D * sum(delta_P * clip(forward_path_speed / 40, 0, 1))
overlap_penalty = 0.05 / D * sum(delta_P * throttle * brake)

fitness = progress_score + completion_bonus + time_bonus
          + speed_bonus - overlap_penalty
```

The speed and pedal-overlap terms apply only to new validated progress. Waiting or repeating the same section does not earn extra distance reward. The time reference is fixed and does not come from the baseline. The first lap includes acceleration from rest.

I will use fitness to select a champion within a run. Between circuits, I will compare completion and normalised progress, then lap times within each target circuit. Raw fitness and seconds are not directly interchangeable between tracks of different lengths.

## 7. Population analysis

For every finished genome evaluation, I will keep fitness and its components, progress, completed laps, termination reason, stored network size, species and genetic distance to the generation best. Failed driving episodes are part of the data. An interrupted episode receives no fitness.

I will analyse:

| Measurement | What I want to understand |
| --- | --- |
| Best, mean and median fitness, with quartiles | Whether the population improves beyond its champion |
| Progress, completion, time and speed rewards, and overlap penalty | Why the score changes |
| One-lap and three-lap completion rates | Improvement before the full task is solved |
| Failure reasons | Where the population still struggles |
| Stored hidden nodes and enabled connections | How network size develops alongside performance |
| Species sizes, fitness and completion rates | Whether species persist and contain successful drivers |
| Distance to the generation best and nearest neighbours | Whether genetically nearby individuals also have similar fitness |

Population statistics will come from complete generations and will be aligned by finished evaluation count. I will compare seed curves at **1000, 2500, 5000, 10,000, 15,000 and 17,500 evaluations**, when those budgets are reached. Partial generations will be labelled and will not be treated as full populations.

For the nearest-neighbour table I will use the recorded `best_genome_id`, show the reference itself and list up to ten neighbours with distance, fitness difference and shared-species status. Fitness ties will retain the actual recorded reference. Genetic similarity does not mean that the drivers follow the same line.

I will show selected network diagrams from the saved snapshots at generations 50, 100, 200 and 350, where available. The generation tables number these as 49, 99, 199 and 349. Stored gene counts include unused structure, so I will not call them effective network size or claim that larger networks caused better performance.

### Evolution and final controller structures

The population is the main object of analysis. I will examine changes in its fitness distribution and completion rate, rather than treat the champion curve as a description of everyone. For species I will show size, age, evaluated-member success, fitness and persistence over generations. A species ID is local to its run and cannot be matched by number across seeds.

For each run I will compare the initial structure, scheduled champion snapshots and final selected champion. I will distinguish stored nodes/connections from the effective subgraph on input-to-output paths. Disconnected or disabled genes will be reported separately. Effective structure is a planned derived analysis, not a field already present in all recordings.

Among the successful selected champions across seeds I will compare hidden-node count, enabled and effective connection count, longest input-to-output path, direct versus hidden routes to each control output, and which observations can reach each output. I will show labelled diagrams and include unsuccessful champions rather than silently omit failed runs.

Hidden-node IDs are historical labels, so different IDs do not establish different structures. Similarity summaries will keep input/output identities fixed and ignore arbitrary hidden-node numbering. Matching counts alone do not establish identical graphs. An exact topology-match claim will require graph isomorphism with input/output labels preserved. Equal topology does not imply equal weights or driving behaviour.

This describes selected controllers, not every successful individual in the population: full genomes are saved for champions and scheduled snapshots, while other evaluated genomes currently have counts and fitness records only. I will keep that sampling limit explicit.

Across seeds I will show individual curves and descriptive medians and ranges. Five seeds show run-to-run variation but still give limited precision; they do not establish an optimal setting or reliable transfer probability. Repeated elites, neighbouring generations and laps will not be counted as extra independent repeats.

## 8. Champion selection and transfer

For each of the fifteen main runs, I will freeze the all-time highest-fitness fully evaluated genome. An exact tie retains the first encountered champion. Selection uses training results only. Even if no genome completes the training circuit, I will keep and test that run's best genome and label its training outcome.

Each champion will then drive all three study circuits once. This produces **45 evaluation episodes**: fifteen own-circuit checks and thirty cross-circuit transfers. There will be no mutation, fine-tuning, input rescaling or choice of another champion after seeing transfer results. I will additionally evaluate the five fixed-topology Spielberg champions on all three targets, giving 15 comparison episodes and **60 frozen-champion episodes overall**. Their own-track and transfer outcomes will be shown separately from the primary 3 × 3 matrix.

The own-circuit evaluation must reproduce the selected training metrics. A mismatch is an implementation or reconstruction issue to investigate, not another performance sample. The environment is deterministic, so repeating the same episode does not increase the experimental sample size.

The main result will be a 3 × 3 table:

| Training circuit | Evaluate on Monza | Evaluate on Spielberg | Evaluate on Budapest |
| --- | --- | --- | --- |
| Monza | Own-circuit result | Transfer result | Transfer result |
| Spielberg | Transfer result | Own-circuit result | Transfer result |
| Budapest | Transfer result | Transfer result | Own-circuit result |

Each cell will show full-target completion as a count out of five and normalised progress across all five. A separate table will give completed-run mean lap times, together with the number of successful episodes. If no agent finishes, the lap-time entry stays `n/a`. Failed-attempt duration is not a lap time.

I will save trajectories for these episodes and compare first-lap speed, path offset and acceleration/braking zones at matching positions. Plots will stop at failure. Empty track sections remain missing rather than being filled with zero speed. These plots help explain outcomes; they are not additional statistical repeats or a measurement of an optimal racing line.

### Circuit geometry and interpretation of transfer

Before interpreting transfer outcomes, I will describe the frozen geometry of each circuit. I will sample the reference path every metre and estimate signed curvature from the wrapped heading change across a 20 m window, divided by 20 m. This avoids treating every polyline vertex as an independent physical corner.

I will report length, the distribution of absolute curvature, left/right turning distance and the fraction of path classified as straight or curved. For a reproducible corner summary, a corner is a contiguous region with absolute estimated curvature at least 0.005 per metre, with gaps up to 10 m merged and total length at least 20 m. These are analysis definitions, not official circuit corners. I will retain the continuous curvature plots and repeat summaries with a 40 m window to show sensitivity to smoothing.

I will align failure locations, speed and steering with this geometry and the next 30 m and 100 m of track. This can show whether a controller struggles near a sharper bend, a change in turning direction or a long straight followed by a corner. The reference paths have different data origins, so curvature also reflects their processing. With only three circuits, such relationships are descriptive explanations, not evidence that curvature alone caused a transfer failure.

## 9. Records, stopping and incomplete results

Each run will save its effective config, NEAT settings, seed, dependency versions, code hashes, Git revision and dirty flag, basic hardware information and stopping status. The study manifest will identify the track copies and hashes, run order, settings and output folders. The saved transfer records will also identify the source champion and target circuit.

The evolutionary budget counts finished evaluations, including failures and repeated elites. Snapshot re-evaluations, baseline episodes and transfer episodes do not count towards it. Full trajectories will be kept for scheduled snapshots, the final champion and transfer episodes, not for every population member.

If a run reaches its time limit before 17,500 evaluations, I will retain it with its actual budget. It will not enter the 17,500-evaluation comparison as if it had finished. Earlier shared-budget results can still be compared. If some runs never reach a scheduled comparison point, I will show their endpoints and explain the missing comparison.

I will not restart a seed because it performs badly. A code crash or external interruption is different from a driving failure and will stay in the execution log. Since full-population resume is unavailable, a necessary restart uses the same original seed and settings, with both attempts archived.

Any change to the task, code, budget or conditions after launch needs a dated amendment. Affected runs must be repeated consistently or kept as a separate version. I will not silently pool results produced by different code or reward settings.

## 10. Scope and final report

All three layouts have been inspected before main training; Budapest was added during preparation. A transfer circuit is new to a particular trained population, but not unseen by me. Earlier champions, hand-designed braking networks and fine-tuning experiments will remain development results and will not be pooled with these fresh training runs.

I will report population development first, the fixed-topology comparison second and cross-circuit transfer third. The baseline will provide context, not an optimised performance target. Figures will identify source runs, seeds and budgets, and the report will include unsuccessful and incomplete runs.

The conclusions will be limited to these three track representations, this physics model and the chosen budget. If learning fails within that budget, that is the observed result. It does not establish that NEAT could never learn the task. If transfer succeeds, it does not establish general driving ability.

## 11. Separate development pilot

I ran a short development pilot on the standardised Spielberg track. It used fresh populations with seed **142**, separate from the five main-study seeds. Compatibility thresholds **3.0 and 1.5** ran sequentially, each for at most **1000 finished evaluations, 21 generations or 15 minutes of training**, whichever limit is reached first. Reload, baseline evaluation, saving and analysis add time afterwards.

The pilot checks geometry and spawn, recording, species behaviour and approximate runtime. Its two jobs may finish different numbers of evaluations, so only shared budgets can be compared. One seed and a short training period cannot establish which threshold is better or how often training succeeds.

All pilot outputs are labelled development data and stay outside the main results. I will not use the pilot champion to initialise main populations. Its purpose is to identify execution or scheduling issues before freezing the study, not to select a parameter based on attractive transfer results. Pilot findings and any resulting protocol amendments will be recorded separately.

## 12. Execution and remaining preparation

The simulator, per-evaluation recording, evaluation-count limit, provenance and individual transfer tool exist. Before launch I still need to:

- Confirm the final common quota and the frozen manifest prepared by `manage_runs.py`; track geometry and episode limits are already embedded in its per-run configs.
- Use the implemented fixed-topology config and per-generation invariant checks; numerical initial populations are verified identical for each seed during preparation.
- Measure representative throughput under three-process concurrency and record the resulting budget decision.
- Add the planned population, species, nearest-neighbour and effective-network analyses, including topology diagrams and final-champion comparisons.
- Prepare curvature summaries, frozen-agent transfer aggregation and seed summaries.

The older prepared batch at `outputs/experiments/three-circuit-study-20261119-153149/` still contains the previous common episode cap and threshold-comparison configs. It is superseded and must not be launched as the revised study. Its files are retained for traceability. A revised manifest and configs must implement this version before main training starts.

### HPC option

I will check access to the university cluster before committing to the final calendar schedule. I still need the cluster documentation, account/partition access, permitted job durations and resource limits. No particular scheduler or available allocation is assumed here.

Each training run is already an independent serial CPU task, so the natural HPC layout is one training run per job, with a job array or equivalent scheduler feature for the circuit/seed/algorithm combinations. This needs no change to NEAT's evaluation algorithm. I will request CPU and memory resources based on measured usage, limit numerical thread pools, save one log/output folder per run and leave time for finalisation before the scheduler kills a job. If a queue's maximum wall time is shorter than the requested training budget, the common budget must be adjusted or proper full-population checkpoint/resume added before launch; a champion pickle cannot resume a population.

I will archive the source revision, track assets and tested dependency environment. Results will record the machine, OS and package versions. If MacBook and cluster results are both used, I will show their provenance and hardware allocation, keep algorithm conditions balanced across hardware, and not interpret raw wall time as a fair algorithm-speed comparison. Changing hardware does not justify changing the evaluation quota for one condition.

## Revision record

21 November 2026: replaced the five threshold-sensitivity jobs with five fixed-topology Spielberg jobs; retained 400 generations as an upper target pending a pre-launch feasibility decision; replaced the arbitrary common episode cap with a stated length-based rule; expanded evolutionary/topology and circuit-geometry analysis; added HPC preparation. No main-study results were used to choose these revisions. Earlier pilots remain separate, and the earlier prepared batch is superseded.


24 November 2026: reduced the maximum from 400 to **350 evaluated generations**, corresponding to **17,500 finished evaluations per run**, **262,500 for the 15 full-NEAT runs**, and **350,000 including the five fixed-topology runs**. The 72-hour per-run safety limit is unchanged. This lowers the evaluation target but does not change the worst-case calendar ceiling when every job reaches its time cap.

## Coverage and implementation status

| Topic | How the protocol addresses it | What is still needed |
| --- | --- | --- |
| Computational feasibility | Maximum 350 generations; equal evaluation quotas; measured pilot cost; concurrency timing before launch; explicit fallback budget and capped-run handling | Representative three-process timing and final resource decision |
| Episode time limit | A stated length-based formula, circuit-specific caps and the same target-circuit cap in training and transfer | Materialise the revised configs and validate their timing settings |
| Evolutionary process | Population distributions, success rates, hidden nodes, stored/effective connections, species development and final selected-controller topology comparisons | Complete the planned derived analyses and diagrams |
| Fixed-topology comparison | Five seed-matched Spielberg runs; structural and enabled-state mutations disabled; initial populations matched; invariants checked | Implement and verify the comparison configuration and its checks |
| Cross-circuit transfer and geometry | Three-circuit matrix, separate fixed-controller results, curvature/corner summaries and failure-location analysis | Geometry analysis and automated transfer aggregation |
| HPC | Independent run-per-job design, environment/provenance records and scheduler finalisation allowance | Confirm access, documentation and allocation; HPC is an option, not a requirement |

The design covers these points. That does not mean all analyses and execution checks are already implemented or that feasibility has been demonstrated. The older prepared batch remains blocked until revised files match this protocol.


26 November 2026: confirmed three laps and threshold 2.0, and added `manage_runs.py`. The queue is circuit-first and work-conserving with at most three active training processes. Defaults remain five seeds, population 50, maximum 350 generations and 72 training hours per run. Preparing a queue does not launch it. The manager supports restarting a queue of verified finished/pending jobs, not resuming an interrupted NEAT population. No main batch was started during implementation.

To prepare on the training machine:

```sh
.venv/bin/python manage_runs.py --plan
```

Inspect the printed queue and manifest, then use the printed `--start` command. `--full-only` omits the fixed-topology comparison. A failed or interrupted job stops the manager for inspection; completed and capped results are retained. The older prepared batch remains superseded.
