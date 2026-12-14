# NEAT driving prototype

I use this prototype to study whether NEAT can evolve a driver on a simulated track. Each network controls steering, throttle and braking. Its weights stay fixed during an episode; evolution changes the network between episodes.

I started with an oval and a kinematic bicycle model. This Mac version uses a longer technical track, wheel-slip tyre forces, longitudinal load transfer and aerodynamic loads. Genome evaluation remains serial. The model is still a simplified experiment with demonstration parameters.

This branch uses the experimental conservative mutation profile in `neat.cfg`. The completed study's original profile is preserved in `configs/neat_reference.cfg`. See the [evolution experiment notes](analysis/evolution/README.md) for the changes, validation and comparison commands.

The [research notes](analysis/research/README.md) contain the current explanation, figures, PDF and LaTeX source. The five-seed conservative Spielberg follow-up is complete. It improves offspring completion in several seeds, but one seed never solves the circuit, so I keep it as an exploratory condition. The [recorded outputs](outputs/README.md) are available through the repository's data release.

To prepare another five-seed conservative Spielberg queue without starting it:

```sh
python manage_runs.py --plan --tracks spielberg --seeds 42 43 44 45 46 --population 50 --generations 350 --hours 72 --full-only
```

Then use the printed `--start` command with `--workers 3`. The manager freezes the source and settings. This branch's `neat.cfg` supplies the conservative profile. Running `train.py` directly still uses the technical demonstration task in `config.json`.

## Setup and first run

Use Python 3.11 or newer. Create a fresh environment on each machine:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -q
python train.py --generations 2 --budget-seconds 120 --render-every 0
```

For the exact dependency snapshot tested on the development Mac, use `python -m pip install -r requirements-lock.txt` with the Python version listed at the top of that file. Other Python/platform combinations have not been checked with those pins. The broader `requirements.txt` remains available for compatible installations.

On Debian/Ubuntu, you may need `python3-venv` to create the environment. For normal training, run `python train.py`. That uses the full limits below. The short command above is a smoke run, not enough training to establish learning performance.

Training recordings stay outside Git history and are shared through the [recordings release](outputs/README.md). Generated scratch reports remain local. New runs go inside `outputs/`, named by track, vehicle model, seed and UTC time, for example `technical-dynamic-s42-20261110-143205-123456Z`. Add `--name grip-study` to prefix an experiment label. `--output PATH` still selects an exact new folder. Existing runs are never renamed or overwritten.

```sh
python baseline.py
python replay.py outputs/<training-folder>
python replay.py outputs/<training-folder> --export outputs/champion.png
python train.py --reload outputs/<training-folder>
python track.py --plot outputs/track.png
```

Replace `<training-folder>` with the folder printed by training. Use a new filename for exports. Replay opens in a close follow view with a smooth world-up camera and a corner minimap. Space pauses, arrows seek five seconds, R restarts and Escape closes it. F switches between follow and whole-track views; +/- or the mouse wheel changes the follow zoom. Replay animates recorded samples; `--reload` drives a fresh episode with the saved network. Only load trusted pickle genomes. Reloading a champion does not resume evolution: the full population is not saved.

## Evaluation and evolution

Each genome starts from the same stationary pose. Every 0.05 s, its feed-forward network reads 16 inputs and chooses an action. The environment runs five 0.01 s updates per decision. Dynamic integration uses smaller 0.001 s substeps. The full car rectangle must stay on the road, and gates must be crossed forwards in order.

The input order is:

- 0–2: body longitudinal speed, lateral speed and yaw rate.
- 3–4: sine of heading error and signed path offset.
- 5–13: nine boundary rays, from −90° to +90° relative to the car.
- 14–15: relative path headings 30 m and 100 m ahead.

Inputs are normalised using `observations` in `config.json`. Rays have a 150 m range. The current speed scales are 80 m/s longitudinally and 10 m/s laterally, yaw uses 4 rad/s and offset uses 6 m. Lookahead angles are wrapped and divided by pi. These are ideal geometric inputs, including map information, not camera measurements.

Three sigmoid outputs produce steering `2*y0 - 1`, throttle `y1` and brake `y2`. Braking reduces requested acceleration through `throttle * (1 - brake)`.

I use `neat-python` for speciation, reproduction and mutation. The simulator, observations, fitness and evaluation loop connect that library to the driving task. There is no gradient descent.

| Setting in `neat.cfg` | Current value |
| --- | --- |
| Population | 50 genomes |
| Initial network | 16 inputs, 3 outputs, no hidden nodes, all 48 direct connections |
| Activation / aggregation | Sigmoid / sum |
| Elite genomes copied | 2 per surviving species |
| Parent pool | Best 20% within each species, rounded up; at least two where available |
| Compatibility threshold | 2.0 |
| Stagnation limit / protected species | 10 generations / best 2 |
| Weight mutation rate / replacement rate | 0.25 / 0.01 |
| Bias mutation rate / replacement rate | 0.25 / 0.01 |
| Mutation standard deviation | 0.15 for weights; 0.10 for biases |
| Node addition / deletion attempt rates | 0.03 / 0.01 |
| Connection addition / deletion attempt rates | 0.08 / 0.02 |
| Structural mutation | At most one add/delete operator attempted per child |
| Enabled-state mutation rate | 0.002 |

The parent pool belongs to each species, not a single global ranking. Mutation can change the network structure. Some structural attempts fail, for example if a connection would create a feed-forward cycle. Fitness-threshold stopping is disabled.

## Physics and tracks

The active `dynamic_slip` bicycle model integrates body velocity, yaw rate and axle wheel rotation. It adds front/rear longitudinal load transfer and longitudinal slip. The implementation is in `physics/vehicle.py` and `physics/slip_dynamics.py`; parameters remain demonstration assumptions.

The previous `dynamic` model remains available and uses the following lateral-priority axle equations:

```text
alpha_front = steering - atan2(vy + lf * yaw_rate, vx)
alpha_rear = -atan2(vy - lr * yaw_rate, vx)
Fy = clip(cornering_stiffness * alpha, -mu * Fz, mu * Fz)
abs(Fx) <= sqrt((mu * Fz)^2 - Fy^2)
```

That legacy model gives lateral forces priority. The new model scales longitudinal and lateral forces together at the grip limit and shifts normal load between axles during acceleration/braking. Both models include aerodynamic loads:

```text
drag = 0.5 * air_density * drag_area * speed^2
downforce = 0.5 * air_density * downforce_area * speed^2
```

Drag opposes motion. Downforce increases available tyre load, with 45% applied at the front. Slip calculations are regularised at low speed. The kinematic model remains available with `vehicle.model = "kinematic"`.

| Setting in `config.json` | Current value |
| --- | --- |
| Car mass / yaw inertia | 760 kg / 1900 kg m² |
| Body / wheelbase | 5.2 × 1.9 m / 3.4 m |
| Front / rear cornering stiffness | 55,000 / 60,000 N/rad |
| Friction coefficient | 1.0 |
| Steering angle / rate limits | ±0.35 rad / 0.8 rad/s |
| Acceleration / braking limits | 4 / 8 m/s² before force allocation |
| Hard speed cap | 80 m/s, or 288 km/h |
| Air density | 1.225 kg/m³ |
| Drag / downforce areas | 1.1 / 3.0 m² |
| Track | `tracks/technical.json`, about 3030.46 m, 12 m wide |
| Target / episode limit | 3 laps / 1200 simulated seconds |
| Seed | 42 |
| Training limit | 500 generations or 7200 wall-clock seconds |
| Evaluation | One genome at a time in the main process |

These are demonstration parameters. The new tyre law is regularised linear with combined-force saturation. There is no lateral load transfer, suspension, engine/gear map, ABS, tyre temperature or wear. The car is not calibrated against measurements. An 80 m/s cap does not mean the car can reach that speed or take every corner at it.

`configs/oval.json` selects the original oval. `configs/monza.json` selects the supplied `tracks/monza.json` asset, which is not the active track. Asset lengths describe the supplied geometry, not official circuit accuracy. File tracks must have a simple closed reference path in metres. Saved run settings embed the loaded points.

## Fitness and termination

Let `D` be track length times target laps. Fitness is:

```text
progress = maximum_validated_progress / D
completion = 2 if all target laps finish, otherwise 0
time_bonus = 2 * 150 / (150 + mean_lap_time) if completed, otherwise 0
speed_bonus = 0.25 / D * sum(new_progress * clip(forward_path_speed / 40, 0, 1))
overlap_penalty = 0.05 / D * sum(new_progress * throttle * brake)
fitness = progress + completion + time_bonus + speed_bonus - overlap_penalty
```

The constants come from `fitness` in `config.json`. The speed reward uses 40 m/s as its reference, independently of the 80 m/s cap. It credits only new maximum validated progress. Reversing or repeating a section cannot earn it again. The time reference is fixed, not derived from the baseline. Completion dominates incomplete runs. The first lap includes acceleration from rest. The small overlap penalty discourages simultaneous throttle and brake; braking alone is not penalised.

Episodes stop on completion, leaving the road, invalid actions/states/progress, time limit, stalling or sustained wrong-way travel. Stalling means less than 1 m of new progress within 5 s. Wrong-way travel below −1 m/s for 1 s also stops the episode. Config validation and these runtime checks remain in place.

## Saving and replay

Each training run evaluates genomes serially. `manage_runs.py` can run up to three independent training processes concurrently. GPU evaluation is not implemented.

`training.render_every_generations` accepts `"auto"`, a positive interval, or 0. Auto saves every strict improvement in all-time fitness, including multiple improvements in a generation. Numeric intervals save the best driver in that generation. PNG is the default; `window` also plays the recording.

Each run keeps a small set of records with a separate purpose:

| Output | Why it is kept |
| --- | --- |
| `config.json`, `neat.cfg`, `versions.json` | Reproduce the environment, evolution settings and software versions |
| `evaluations.json` | One row per evaluated genome: fitness components, completion, progress, timing, termination, topology counts, species ID and genetic distance to the generation best |
| `generation_metrics.json` | Success counts/rates, one-lap count, fitness mean/median/std/quartiles, network size means and the generation best's nodes/enabled edges |
| `species_history.json` | Species size, age, evaluated count, best/mean fitness and success count before reproduction |
| `population.png` | Four panels: fitness and its middle 50%, completion rate, mean network size and species sizes |
| `summary.json` | Stop reason, budget, champion reload verification and baseline metrics |
| `champion.pkl`, `champion_episode.json` | Reload and replay the final best driver |
| `generation_champions/` | Selected standalone snapshots, each with one trajectory PNG, genome, recording and settings |

The duplicate `champion_laps/` PNG gallery and separate fitness PNG/SVG are no longer created. Baseline metrics stay in the summary; add `--save-baseline-trajectory` (or `training.save_baseline_trajectory: true`) if its replay is needed. Full population trajectories and pickle checkpoints are not saved. Selected snapshots repeat settings so that each folder remains independently replayable.

Population JSON records are refreshed after each evaluated generation, including a partial generation. Success means completing all target laps. Its rate uses evaluated genomes as the denominator; compare it with the saved population size when a budget expires. Partial generations have `complete: false` and red dotted markers in the figure. An unfinished episode is excluded, rather than counted as a failure.

Topology counts describe stored genes, including genes disconnected from outputs, not just the effective network used during activation. Only each generation's evaluated best has its node IDs and enabled edges saved; other genomes have counts. Genetic distance uses NEAT's configured compatibility metric against that generation's best, not the final all-time champion. It is not a measure of driving-line similarity. All comparisons use the population before reproduction. Species size includes unevaluated members in partial generations, while species fitness summaries use evaluated members only. Species age is the current generation minus its creation generation.

Final artifact saving, population plotting and champion reload checks happen after the training budget, so total command time can exceed it. The completed study uses five seeds and equal evaluation budgets per condition.

Trajectory colour runs from light yellow for slow segments to dark blue for fast segments. The display scale is 30 m/s, so faster values share the darkest colour. This does not limit physics. Min/max speed excludes the first lap. PNG exports default to 4400 × 3040 pixels.

## Files and limits of the experiment

| File | Purpose |
| --- | --- |
| `physics/vehicle.py`, `physics/slip_dynamics.py` | Legacy and wheel-slip motion, axle loads/forces, aero and footprint |
| `track.py` | Oval and file geometry, rays, path projection, gates and previews |
| `environment.py` | Episode loop, observations, scoring and termination |
| `baseline.py` | Conservative rule-based driver using the same inputs |
| `train.py` | Serial NEAT evaluation, naming, saving and champion reload |
| `manage_runs.py` | Frozen circuit/seed queue, up to three concurrent runs and per-job logs |
| `population_stats.py` | Evaluated-population and species summaries |
| `replay.py`, `replay_effects.py` | Recorded playback, follow-camera drawing and PNG export |
| `transfer.py` | Evaluate a saved champion on another track, with an optional live view |
| `config.json`, `neat.cfg` | Simulation/training settings and NEAT settings |
| `configs/`, `tracks/` | Alternative configs and required track assets |
| `tools/import_f1tenth.py` | Convert a local F1TENTH centerline CSV into a separate track asset |
| `tests/` | Physics, geometry, environment, training and replay checks |

I use the baseline at a target speed of 12 m/s to check that the track is driveable. Beating its time does not establish superiority over an optimised controller. The main study now has repeated seeds and frozen cross-circuit tests; the conservative follow-up has only been evaluated on its training circuit. Earlier oval scores are not directly comparable because the track, physics and fitness changed.

## Analyse completed runs

The scripts in [analysis/](analysis/README.md) turn the JSON records into CSV tables and plots without changing the training folders:

```sh
python analysis/study.py outputs/<run-folder>
python analysis/study.py outputs --output analysis/reports/comparison
```

Use a new output path for each report. The analysis guide explains the figures, missing fields in older runs and the limits of cross-run comparisons.

## Repository layout

```text
prototype/
├── README.md
├── EXPERIMENT_PROTOCOL.md
├── requirements.txt
├── config.json             # active simulation and training settings
├── neat.cfg                # NEAT settings
├── physics/                # vehicle models, tyre forces and integration
├── track.py
├── environment.py
├── baseline.py
├── train.py
├── manage_runs.py
├── population_stats.py
├── replay.py
├── replay_effects.py
├── transfer.py
├── tools/                  # optional track importer
├── configs/                # alternative oval and Monza settings
├── tracks/                 # technical, Monza, Spielberg and Budapest geometry
├── analysis/               # study script and recording reference
└── tests/
```

Training creates `outputs/`; analysis creates `analysis/reports/`. Both are ignored by Git, along with archives, environments and machine-specific files. Saved champions are therefore not included in a fresh clone. Run training first or obtain a trusted recording separately before trying replay or transfer.

## Follow-camera replay

```sh
python replay.py outputs/<training-folder>
python replay.py outputs/<training-folder> --camera-span 100
python replay.py outputs/<training-folder> --view overview
```

The span is the visible width in metres (40–1000; default 140). Smaller values bring the car closer. The camera keeps the world orientation fixed, smooths its position and looks slightly ahead. The minimap marks the car's current position and heading. Front wheels show the recorded actual steering angle. The follow view shows the last eight simulated seconds of trail; overview and static exports show the full available trajectory.

Changing view or seeking resets the camera so it does not fly across the circuit. The camera is visual only: it does not smooth or alter the recorded driving line, speed or steering. Static PNG exports remain whole-track plots. Live transfer tests also use the follow view, with F and zoom controls available.

The close view draws a generic Formula-style car with open wheels, front/rear wings, sidepods and a cockpit. Its front wheels follow the actual recorded steering angle. A larger km/h display shows speed. The styling does not change the simulated rectangle used for collision checks. Static exports and overview keep their simpler car marker for readability.

Continuous red/white kerbs now follow both track edges, with slab joints, bevels and a subtle speed-dependent blur. The follow camera eases slightly outward under acceleration and inward under braking, using the recorded speed change. The adjustment is bounded to -6% / +7.5% of the base camera span. V toggles the camera response and kerb blur; `--plain-camera` starts with both off. Kerbs and asphalt texture stay visible. The car, minimap, HUD and road outline stay sharp.

The replay does not change physical motion or timing. Decorative kerbs do not extend the simulator's legal road limits.

## Repeatable experiments

The planned study is described in [EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md). It uses Monza, Spielberg and Budapest, five evolution seeds, a fixed-topology comparison and a 3 × 3 transfer table. The technical circuit is excluded. The revised protocol makes the final common evaluation budget conditional on feasibility, explains length-based episode limits, and separates development pilots from the main study. The older prepared batch is superseded and needs revised configs before launch.

For comparisons, fix an evaluation budget as well as the task and seed list:

```sh
python train.py --name pilot --seed 42 --generations 500 --max-evaluations 1000 --budget-seconds 259200 --render-every 0
```

Training stops at the first limit: generations, finished evaluations or wall time. Set generous generation/time limits if evaluation count is the comparison budget. A partial episode receives no fitness. The same seed and unchanged source/settings should reproduce serial evolution when the evaluation budget is reached; wall-time stopping alone need not stop at the same genome.

Each run saves `provenance.json` with the Git revision, dirty flag, runtime source hashes, recording version and basic hardware information. `status.json` distinguishes training, finalising, completion and failure. A single Ctrl+C during evolution stops training and saves completed evaluations and the best available champion. Final reload, baseline evaluation and plotting can take additional time. A second interrupt or a forced process kill can prevent finalisation. JSON documents are replaced atomically; separate files are not one transaction, and an abrupt kill can lose work since the last generation save.

This is ready for controlled pilot experiments, not a validated vehicle simulator. Tyre parameters remain illustrative, transfer can fail, and analysis defaults can select a partial generation. Choose a complete generation explicitly for population comparisons. Research still needs repeated seeds, carefully separated training/test conditions and uncertainty estimates; see `EXPERIMENT_PROTOCOL.md`.

## Tracked source and local files

The repository keeps simulator code, physics, the run manager, tests, reusable analysis/import tools, configs, track assets with their attribution, dependencies and the experiment protocol. `outputs/`, `analysis/reports/`, `docs/`, private benchmark/experiment helpers, archives, packages, environments, checkpoints and caches remain local and are ignored. Ignoring these files does not delete them. The old private helpers are not required for the core training queue.

Prepare the queue without starting training:

```sh
python manage_runs.py --plan
```

The command prints the queue and the exact `--start` command. Settings and runtime code are frozen inside the generated batch. Failed or interrupted jobs require inspection; restarting the queue is not a full-population training resume. Run `python manage_runs.py --help` for circuit, seed and resource options.
