# Project progress and preparation for the supervisor meeting

Status checked on 10 November 2026.

This document summarises what I have implemented, how it addresses the points from our discussion, and what I still need to test. Codex assisted with implementation and documentation revisions, including organising this briefing.

## How I would introduce the work

Since our discussion, I extended the prototype to study the evolving population rather than only the best driver. Each training run now records individual results, generation statistics, network size and species information. I added analysis tools that produce CSV tables and plots from those recordings.

The main recording features are implemented. The parameter-sensitivity study and systematic testing across circuits are still planned. I can already run a frozen champion on another track, but one transfer test is not a generalisation study.

## 1. What the prototype does

A neural network drives a simulated car by choosing steering, throttle and braking. NEAT evaluates a population of networks, assigns fitness from the driving episodes, and produces the next generation through selection, crossover and mutation.

Each genome starts an independent episode from the same stationary pose. The network weights do not change while it drives. Learning happens between episodes through evolution, without backpropagation.

The active Mac version uses:

| Item | Current setting |
| --- | --- |
| Track | Synthetic technical circuit, about 3030.46 m long and 12 m wide |
| Target | Three laps, with 122 ordered gates per lap |
| Vehicle | Dynamic bicycle model with tyre-force saturation, drag and downforce |
| Population | 50 genomes |
| Training limit | 500 generations or 7200 wall-clock seconds |
| Episode limit | 1200 simulated seconds |
| Seed | 42 by default |
| Controller interval | 0.05 s |
| Environment update | 0.01 s |
| Internal dynamic integration | 0.001 s substeps |
| Evaluation | Serial, one genome at a time |

These are the current root settings. A previous run must be interpreted using its saved `config.json` and `neat.cfg`, since the defaults have changed during development.

## 2. Which supervisor requests are implemented?

| Request from the discussion | Implementation | Remaining work |
| --- | --- | --- |
| Count how many genomes succeed | Full-target completion counts and rates per generation | Compare rates across several independent seeds |
| Record fitness each generation | Individual scores, best/mean/median, standard deviation and quartiles | Plot the reward components separately |
| Record topology | Hidden-node and connection counts for every evaluated genome; nodes/enabled edges for the generation best | Draw selected networks and count effective, connected structure |
| Compare the best with similar individuals | Compatibility distance to the generation best, nearest-neighbour CSV and a fitness scatter plot | Add a labelled reference-best row, clear tie handling and fitness differences |
| Record species each generation | Membership, size, age, fitness and successful evaluation counts before reproduction | Study species behaviour across settings and seeds |
| Parameter sensitivity | A written experiment plan in `TODO.md` | Run controlled parameter comparisons |
| Test performance on other tracks | A transfer command with live view and saved results | Automate a repeated-seed, cross-track experiment |

So the recording and inspection tools are available. Some analysis details still need improvement, and the larger experiments have not been completed.

## 3. What I implemented around NEAT

I use `neat-python` for the evolutionary algorithm. It supplies genome representation, genetic distance, speciation, reproduction and mutation. The project code connects it to the car simulation, observations, fitness, recording and replay. I did not write a replacement NEAT algorithm.

The starting network has 16 inputs, three sigmoid outputs and no hidden nodes. Every input connects to every output, giving 48 initial connection weights and three output biases. Mutation can change weights and biases, add or delete nodes, and add or delete connections.

### Inputs and actions

| Inputs | Information |
| --- | --- |
| 0–2 | Body longitudinal speed, lateral speed and yaw rate |
| 3–4 | Sine of heading error and signed offset from the reference path |
| 5–13 | Nine boundary rays, from −90° to +90° |
| 14–15 | Relative path headings 30 m and 100 m ahead |

Inputs are normalised using saved scales. They include ideal map-relative information. This is a driving-policy experiment, not a camera perception or localisation system.

The three outputs lie in [0, 1]. Steering is mapped to `2*y0 - 1`, throttle is `y1`, and braking is `y2`. Requested acceleration uses `throttle * (1 - brake)`, so braking reduces throttle demand.

### Selection and species

The current settings copy two elites per surviving species. The parent pool is the best 20% within each species, rounded up, with a minimum of two where available. Parents are not selected from one global top 20% pool.

Species group genetically compatible genomes. The compatibility threshold is 3.0. The stagnation limit is ten generations, with the best two species protected from stagnation removal. Protecting two species does not guarantee that two species exist.

Fitness-threshold stopping is disabled. The generation or wall-clock budget stops training, and an unfinished episode receives no fitness.

## 4. Physics and progress checks

The earlier version used a kinematic bicycle model with no tyre grip limit. The current dynamic model integrates lateral velocity and yaw rate. Front and rear slip angles determine lateral axle forces, clipped by the available grip.

Longitudinal and lateral forces share a friction circle. The implementation gives lateral force priority, leaving less force available for acceleration or braking in a heavily loaded corner. Quadratic aerodynamic drag opposes motion, while downforce increases normal load and available grip.

The hard speed cap is 80 m/s. It is a ceiling, not a target speed or a guarantee that the car can reach it. The parameters are demonstration assumptions, not a calibrated physical car. The model does not include wheel rotation, longitudinal tyre slip, load transfer, temperature or wear.

The whole car rectangle must remain on the road. Progress requires forward crossings of ordered gates. Reversing and repeating a section do not add the same progress again. Episodes also stop for invalid states/actions/progress, stalling, sustained wrong-way travel or time limit.

## 5. Fitness and its changes

The basic version already rewarded progress, three-lap completion and lower mean lap time. I added a speed term that can reward faster progress before a genome finishes all target laps.

With the current defaults:

```text
D = track length * target laps
progress_score = maximum_validated_progress / D
completion_bonus = 2 if completed, otherwise 0
time_bonus = 45 / (45 + mean_lap_time) if completed, otherwise 0
speed_bonus = 0.5 / D * sum(delta_progress * clip(forward_path_speed / 50, 0, 1))

fitness = progress_score + completion_bonus + time_bonus + speed_bonus
```

The speed bonus credits only new maximum validated progress. Waiting cannot earn it, and returning over already credited distance cannot earn it again. It uses forward velocity along the path rather than total speed alone. Off-track and invalid-progress updates are rejected before reward is added.

At these settings, incomplete runs score below 1.5. Completed runs receive 1 for full progress and 2 for completion before their time and speed bonuses. Completion therefore remains the main priority.

The 45 s time reference is fixed, not calculated from the baseline. The first lap includes acceleration from rest. There is no separate steering-smoothness reward.

I record the reward components separately because total fitness alone does not explain why a genome improved. Scores from different reward settings should not be compared directly.

## 6. What the population records let me study

I record measurements before reproduction. This keeps each genome's fitness aligned with its topology and species, rather than accidentally comparing evaluated parents with unevaluated offspring.

- **Success:** whether every target lap finished, plus counts and rates for the generation.
- **Fitness distribution:** whether the population centre improves or only the champion does.
- **Partial progress:** distance, completed laps and failure reasons before full success is reached.
- **Complexity:** how stored node and connection counts change alongside fitness.
- **Species:** whether diversity persists, how large species become and which contain successful genomes.
- **Similarity:** whether genomes genetically close to the generation best also have similar fitness.

Stored gene counts can include structure disconnected from the outputs. They are not effective network-size measurements. Genetic distance is not similarity between racing lines.

For a partial generation, rates use only finished evaluations. Unevaluated genomes are not counted as failures. The figure marks partial generations, but the selected subset may not represent the full population.

## 7. Files and commands I can show

| Location | Purpose |
| --- | --- |
| `train.py`, `population_stats.py` | Evaluate genomes and record population/species statistics |
| `environment.py`, `physics/vehicle.py`, `track.py` | Episodes, physics, geometry and validated progress |
| `analysis/study.py` | Read training outputs and generate CSVs, plots and a report |
| `analysis/README.md` | Full reference for recorded fields, units, locations and interpretation |
| `transfer.py` | Evaluate a saved champion on another track without training |
| `replay.py` | View a saved episode or export its trajectory |
| `TODO.md` | Prioritised remaining work and experiment plan |
| `tests/` | Automated checks of the implementation |

From the project root, with the environment activated:

```sh
# Start training with an experiment label
python train.py --name population-study

# Inspect one existing run
python analysis/study.py outputs/<run-folder>

# Inspect a selected generation (0 = initial population)
python analysis/study.py outputs/<run-folder> --generation 10

# Compare existing runs
python analysis/study.py outputs

# Transfer a trusted saved champion to Monza and watch it
python transfer.py outputs/<source-run> --track tracks/monza.json --live

# Replay a saved episode
python replay.py outputs/<episode-folder>

# Run the tests
python -m unittest discover -s tests -q
```

The placeholders need actual folder names. Generated training results stay in `outputs/`; generated analysis reports stay in `analysis/reports/`. Both are ignored by Git, so recordings must be shared separately from the source repository.

Analysis exports include `evaluations.csv`, `generations.csv`, optional `species.csv`, optional `nearest_to_best.csv`, a six-panel population figure, a run-summary CSV and comparison figures. The original JSON remains the source record.

## 8. Observations so far

### Recent population recording

I inspected `outputs/technical-dynamic-s42-20261110-115526-206498Z`. At the time of writing, the latest available generation record was generation 17. A final `summary.json` was not present, so these are intermediate records, not a claim that training had finished.

| Measurement | Initial population, generation 0 | Generation 17 |
| --- | ---: | ---: |
| Evaluated genomes | 50 | 50 |
| Full-target successes | 0 | 8 |
| Success rate | 0% | 16% |
| Best fitness | 0.0958 | 3.3920 |
| Mean fitness | 0.0064 | 0.6594 |

Both records are marked as complete generations. This shows improvement within that run and the difference between a successful champion and a population where many individuals still fail. It does not estimate performance across independent seeds. If training continues, later records will supersede this snapshot.

### Why the inspected run had one species

The first twelve inspected generations contained only species 1. With compatibility threshold 3.0, recorded distances to the generation best averaged roughly 1.0–1.45 and stayed below 2.0 at their maxima.

These are distances to the best, not to the species representative used for assignment, so they are supporting evidence rather than a full reconstruction of speciation. The population started with identical connectivity and showed limited structural divergence. I plan to test lower thresholds under controlled conditions rather than assume that more species would improve learning.

### Preliminary transfer to Monza

I tested the saved champion from `training-20261018T173254651701Z` on Monza. It had previously completed three laps on its technical training circuit. The transfer kept its saved physics, observation scales, network and simulation settings, replacing only the track.

| Outcome | Recorded value |
| --- | --- |
| Genome ID | 14337 |
| Target | Three Monza laps |
| Elapsed simulated time | 49.08 s |
| Maximum validated progress | 932.74 m |
| Laps completed | 0 |
| Termination | Off-track |

The headless and live tests produced the same terminal measurements. They are repeated executions of one deterministic test, not independent experimental repeats.

The result is saved in `outputs/transfer-training-20261018T173254651701Z-monza-20261110-120802-862325Z/champion_episode.json`; the live execution also has its own transfer folder. This shows that this particular champion failed to transfer in this test. It does not show that all evolved drivers fail on unseen tracks.

## 9. What has been verified

The current implementation passed 73 automated tests, including physics, geometry, progress, reproducibility, recording statistics, partial generations, analysis exports and transfer behaviour. Tests also check that analysis leaves its source recordings unchanged.

The same suite passed on an exported source copy without the local training recordings. This used the existing interpreter and dependencies, so it was not a fresh installation test. Details are in [VALIDATION.md](VALIDATION.md).

Tests establish specific implementation behaviour. They do not validate the model against a real vehicle, prove that evolution always succeeds, or demonstrate generalisation.

## 10. What I still need to do

My immediate priorities are:

1. Plot the fitness components separately and improve the nearest-neighbour table by including its reference best and fitness differences.
2. Default similarity views to a complete generation, with explicit handling of partial generations and tied best fitness.
3. Add effective-network measurements and selected topology diagrams.
4. Add an evaluation-count budget and a batch runner for several seeds.
5. Run a compatibility-threshold pilot with fixed conditions, then choose the main settings.
6. Train separate populations on three circuits and evaluate their frozen champions on all three.

The proposed transfer study would use the same seed list and training evaluation budget for each circuit. Champion selection would be based only on training performance. A 3 × 3 train-circuit versus test-circuit table would report completion, progress and completed-run lap time across seeds.

For parameter sensitivity, I would initially change one factor at a time. Candidate compatibility thresholds are 3.0, 1.5 and 1.0, but these are experimental choices, not known optimal values. Reward changes must be compared using completion and timing measures, since they change the fitness scale.

Separate seeded runs are the experimental repeats. Repeated elites and neighbouring generations are not independent replicates. Final comparisons need equal evaluation budgets and must include unsuccessful seeds, not just lap times from successful champions.

## 11. Questions I should be ready to answer

**Did I implement the requested recording?**

Yes, the main population, fitness, topology-count, similarity and species recordings are implemented. Full network diagrams and several analysis refinements remain.

**Did I implement NEAT itself?**

No. I use `neat-python` for the genetic algorithm and connect it to the driving task through the environment, observations, fitness and evaluation loop. Codex assisted with implementation and documentation revisions.

**Does the champion's fitness depend on the baseline?**

No. The reward uses fixed configured references. The baseline is a separate, conservative driveability comparison, targeting 12 m/s.

**Is the best genome always representative of the population?**

No. A champion can finish while most of the population fails. This is why I added completion rates and fitness distributions.

**Can a champion resume training?**

The champion can be reloaded and evaluated. The full population and continuation state are not saved, so this is not a resume checkpoint.

**Is one run enough to draw conclusions?**

It can demonstrate the workflow and describe that run. Claims about reliable learning or parameter effects need several independent seeds and controlled budgets.

**Have I shown generalisation?**

No. I implemented the transfer tool and observed a failed transfer for one champion. The systematic cross-track study is still to be run.

**What should I show during the meeting?**

Start with the request/status table, then a population figure and its completion rates. Show how an individual row links to its fitness, species and topology. Use the Monza transfer as a preliminary result, and finish by agreeing the seed budget, circuit selection and next experiment.
