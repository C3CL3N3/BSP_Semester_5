# Conservative evolution experiment

Updated 14 December 2026. Branch: `experiment/conservative-evolution`.

## Five-seed result

The Mac mini follow-up is complete: Spielberg, seeds 42–46, three laps, population 50 and 350 generations per run. All five reached 17,500 evaluations. Four produced successful champions; seed 44 never completed a lap.

The median completion over the final twenty generations is 29.9%, compared with 12.1% for original Spielberg full NEAT. For new offspring it is 26.98%, compared with 4.46%. This improvement comes with two retained individuals, rather than a larger elite quota. But every conservative run stays in one species. Seed 43 first succeeds at evaluation 15,940, seed 45 at 5,882 and seed 44 never succeeds. The profile improves retention in several seeds without providing reliable discovery in all five.

The [research document](../research/README.md) contains the reproduction, species, effective topology and pace analysis. The earlier diagnostic and one-seed comparison below explain why I tested this profile; their encouraging results are not a substitute for the five-seed result.

The population analysis found successful champions alongside low completion in the evaluated populations. This branch tests whether smaller, less frequent mutations preserve useful control behaviour in offspring. It is a development experiment, separate from the completed main study.

NEAT already transmits learned weights and structure through reproduction. The hypothesis here is that the original mutation settings frequently disrupt that inherited behaviour. The population records alone do not prove this explanation, and the proposed profile is not a demonstrated optimum.

## What changed

| Setting | Main study reference | Conservative profile | Purpose |
| --- | ---: | ---: | --- |
| Weight perturbation probability | 0.80 | 0.25 | Change fewer inherited weights |
| Weight perturbation standard deviation | 0.50 | 0.15 | Use smaller parameter steps |
| Weight replacement probability | 0.10 | 0.01 | Rarely redraw an inherited weight |
| Bias perturbation probability | 0.70 | 0.25 | Preserve more output/hidden-node biases |
| Bias perturbation standard deviation | 0.50 | 0.10 | Reduce abrupt control changes |
| Bias replacement probability | 0.10 | 0.01 | Rarely reset a bias |
| Connection addition / deletion | 0.50 / 0.50 | 0.08 / 0.02 | Explore topology less disruptively |
| Node addition / deletion | 0.20 / 0.20 | 0.03 / 0.01 | Retain structure while allowing growth |
| Single structural operator | False | True | Avoid several add/delete attempts in one child |
| Enabled-state mutation | 0.010 | 0.002 | Reduce changes to inherited active connections |

In the pinned neat-python implementation, a weight is perturbed or replaced using mutually exclusive branches. The original probability of either event is 0.80 + 0.10 = 0.90. Across the initial 48 connections that gives 43.2 expected affected weights per mutation. The new probability is 0.26, or 12.48 expected affected initial weights. These are configuration expectations, not measured behaviour changes; later networks have different gene counts.

With independent structural attempts, the original nominal probability of at least one add/delete attempt is `1 - (1-.5)*(1-.5)*(1-.2)*(1-.2) = .84`. The new single-operator probabilities sum to .14. Attempts can fail, and enabled-state mutations remain separate from these operators. Adding a node can itself change several connections.

Selection and elitism remain the same: two copied elites per surviving species, a top-20% parent pool with the library's minimum-parent rule, population 50 and ten-generation stagnation. Compatibility threshold remains 2.0, matching the completed study. The old root default was 3.0; the study manager had overridden it to 2.0 before main training.

The car, physics, observations, reward and three-lap target are unchanged. The two profiles produce identical numerical initial populations for the same seed. Existing recordings and reports remain the original study results.

## Measure inherited behaviour honestly

New training evaluation rows include:

- `origin`: `initial`, `retained` or `offspring`.
- `parent_ids`: the creating parents from neat-python's reproduction ancestry map. Retained individuals keep their historical creating-parent IDs; initial individuals have an empty list.

Generation summaries include counts and success rates for each origin. A category without evaluated members has an undefined (`null`) success rate. In a partial generation the rates describe only its evaluated members, as do the existing population summaries.

`offspring_success_rate` measures successful newly created individuals. `retained_success_rate` describes copied individuals from the preceding population. This prevents a higher elite count from being mistaken for better offspring, and the elite count has not been increased. The fields describe parentage and retention, not a reconstruction of every mutation event.

The instrumentation does not consume evolution random numbers. Champion selection, scoring and the default neat-python reproduction implementation remain in place.

## Physical inheritance diagnostic

The saved script [check_inheritance.py](check_inheritance.py) compares independent mutations of successful parent copies using both profiles. The initial check uses Spielberg full-NEAT seeds 42, 43 and 45, with eight mutation seeds per parent/profile: 48 child evaluations. Each source champion must reproduce its original metrics exactly first.

```sh
.venv/bin/python analysis/evolution/check_inheritance.py outputs/study-20261126-053354-965748Z --output outputs/evolution-inheritance-20261208 --offspring 8 --workers 3
```

Use a new output directory to repeat. The script saves the exact profiles, code, input/source hashes, versions, command, parent checks, individual offspring results and a report. Results belong to this development diagnostic and are not added to the main study.

This isolates mutation around already successful controllers. It does not test crossover between different parents, fresh-population discovery, multiple generations, speciation or transfer. Improved retention here would support the mechanism but would not establish better long-run evolution. Smaller changes could also slow exploration or reduce genetic diversity.

### Diagnostic findings

The 8 December check finished all 48 child episodes. All three source-parent reconstructions matched the saved metrics exactly.

| Source parent | Reference children completing three laps | Conservative children completing three laps |
| --- | ---: | ---: |
| Spielberg seed 42 | 2/8 | 1/8 |
| Spielberg seed 43 | 0/8 | 5/8 |
| Spielberg seed 45 | 0/8 | 5/8 |
| Descriptive total | 2/24 | 11/24 |

The conservative profile had higher median progress and fitness for each of the three parents, but completion was lower for seed 42. The result supports further testing of behaviour preservation; it is not a universal improvement. The totals combine related children from three selected parents and are not independent training-seed success estimates.

The diagnostic report (`../../outputs/evolution-inheritance-20261208/REPORT.md`), individual CSV records and exact profiles remain in the separate output folder. That folder is included in the [recordings release](../../outputs/README.md).

## Seed 42 training check

The fresh paired comparison finished in `outputs/evolution-pair-s42-20261208/`. Its limits were fifty generations, 2,500 evaluations and a two-hour training cap per profile. Reference finished fifty generations; conservative reached eleven complete generations before the time cap. The largest common complete-generation budget is 550 evaluations. Both runs used the frozen Spielberg task and matched numerical initial populations. Generation 0 also produced identical best and mean fitness.

The saved runner [run_pair.py](run_pair.py) freezes the training source, both configs, seed, versions and initial-population hashes before starting two processes. On completion it automatically writes `REPORT.md`, `comparison.csv` and `comparison.png` in that output folder. If a run is time-capped, comparisons use the largest shared complete-generation evaluation budget. A run error or interruption is retained for inspection.

Inspect its status without launching anything:

```sh
.venv/bin/python analysis/evolution/run_pair.py outputs/evolution-pair-s42-20261208
```

Follow the two training logs:

```sh
tail -f outputs/evolution-pair-s42-20261208/reference-s42.log outputs/evolution-pair-s42-20261208/conservative-s42.log
```

Reproduce the setup into a new output directory, then add `--start` to execute its prepared pair:

```sh
.venv/bin/python analysis/evolution/run_pair.py outputs/evolution-pair-s42-rerun --config outputs/study-20261126-053354-965748Z/runs/spielberg-s42-full/config.json --seed 42 --generations 50 --hours 2
```

## Fresh training comparison

Use the frozen Spielberg task config to retain its exact study geometry and episode limit. Start fresh populations with the same seed and evaluation budget:

```sh
.venv/bin/python train.py --config outputs/study-20261126-053354-965748Z/runs/spielberg-s42-full/config.json --neat-config configs/neat_reference.cfg --seed 42 --generations 50 --max-evaluations 2500 --budget-seconds 7200 --render-every 25 --name evolution-reference

.venv/bin/python train.py --config outputs/study-20261126-053354-965748Z/runs/spielberg-s42-full/config.json --neat-config neat.cfg --seed 42 --generations 50 --max-evaluations 2500 --budget-seconds 7200 --render-every 25 --name evolution-conservative
```

These commands have a two-hour training cap each. Compare capped runs only at shared completed budgets. They are reproduction examples for the short development check; the completed five-seed follow-up is the current evidence.

Compare first three-lap success, population median progress/fitness, population completion, offspring completion and champion lap time. Keep genetic-distance and species histories visible so improved short-term retention is not confused with healthy long-term exploration. Do not select a winner from a single champion or a larger fraction of retained elites.

## Verification

### Runtime planning on the Mac mini

The earlier four-day queue projection was based on one successful development seed and is superseded by the completed runs. Their training times were 25.60, 2.29, 0.85, 11.93 and 13.85 hours for seeds 42–46, or 54.52 summed process-hours. The queue ran up to three jobs at once; summed process-hours are not elapsed queue time.

Seed 44 was cheap because its episodes failed early. Seed 43 spent most of its budget without success. Compute time therefore depends strongly on the search trajectory and cannot be interpreted as algorithm quality by itself. The 72-hour cap remains per seed, with final replay/baseline work outside the training cap.

### Checks

```sh
.venv/bin/python -m unittest tests.test_evolution_strategy tests.test_train tests.test_population_stats tests.test_manage_runs
```

The tests cover matched initial populations, unchanged selection/elite settings, parent and random-state preservation, separation of retained and offspring success, deterministic training/reload, partial evaluation budgets and the existing run manager.

The pre-change analysis and transfer implementation is preserved in commit `c5dab98` on `private/mac-benchmark`. Switching back to that branch restores the earlier training code and default settings. Generated recordings stay on disk and remain ignored by Git.
