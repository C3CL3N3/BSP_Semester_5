# Threshold and lap count comparison

This development experiment compares fresh seed-matched populations on the same 12 m Spielberg road. The main study and active development config are unchanged.

| Condition | Threshold | Target laps | Population | Generations | Evaluation quota |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 3.0 | 3 | 50 | 50 | 2500 |
| Modified | 2.0 | 2 | 50 | 50 | 2500 |

Both use seed 143, the original pilot's 2400 simulated-second episode cap, unchanged physics/reward coefficients and a 72-hour maximum training allowance per run. Keeping the same episode cap avoids introducing a third setting change. The lap target still changes target-distance normalisation, the completion event and the averaging of lap time. Fitness values are therefore not equivalent performance scales across conditions.

The initial population's weights, biases and connections are verified identical. All other NEAT settings are identical, including mutation, parent selection and elitism. Speciation assignments can differ immediately. Genomes are evaluated serially inside each process, with two independent training processes running concurrently. Each uses one numerical-library thread. Snapshots are saved every ten generations. Finalisation and analysis are additional to the training budget.

Run from the project root:

```sh
.venv/bin/python experiments/threshold_laps/run.py
```

The launcher creates a new timestamped folder in `outputs/experiments/`. It saves its own source copy, configs, track and provenance, per-condition logs, normal training artifacts and a comparison report after both jobs finish. `--prepare-only` creates and verifies the setup without training. Existing output folders are never overwritten.

## Diversity diagnosis

One species does not mean genetically identical individuals. The threshold is a clustering cutoff, not a mutation/diversity target. Every initial genome has the same 48-connection graph, while initial numerical parameters differ. Distances include node/connection differences and numerical gene differences, normalised by gene counts. Threshold 3 can therefore keep substantial variation inside one species.

With one species of 50, the top 20% gives about ten eligible parents. Parents are sampled with replacement, so self-crossing is possible. Two elites are copied unchanged per surviving species. The best two species are protected from stagnation removal; with one species, stagnation does not force a population restart. These choices apply selection pressure without injecting random immigrants.

Structural mutation rates are not low, but additions can fail when an edge already exists or would create a cycle. Deleting a hidden node removes its attached connections. In the earlier long pilot, mean enabled connections fell from 48 to 11.3 while performance improved. Pruning alone is not evidence of insufficient useful variation.

For the verified seed-143 starting population, mean pairwise distance is 1.148 and the maximum is 2.316. All 1225 pairs are below 3.0; 99.35% are below 2.0. Both thresholds initially produce one species. This demonstrates why 2.0 is a candidate cutoff, not a guarantee of several species.

The new records include all pairwise genetic-distance summaries per generation and each evaluated genome's distance to its actual current species representative. They do not use the generation best as a substitute representative and do not consume the evolutionary random stream.

## Questions and limits

Threshold 2.0 should make species separation easier than 3.0, but it is not known to improve driving. Two laps reduce work for completing episodes and retain one lap after the standing-start lap. Early failures may cost the same, and changed selection can affect learning in either direction.

Compare species development, pairwise spread, representative distance, failures, time to first one-lap success, completed-evaluation counts and per-generation runtime. Report target completion with its lap target explicitly. Mean lap times include different proportions of standing-start acceleration. Do not compare raw fitness as though it were the same objective.

The two conditions change threshold and target laps together. One seed and two simultaneous changes do not isolate either effect. A later four-condition design (3/3, 2/3, 3/2, 2/2) with repeated seeds would be needed to separate the effects and their interaction. These runs are development data, not main-study results.

## Overnight extension

`overnight.py` completes the missing full-NEAT conditions (threshold 2 with three laps, threshold 3 with two laps) and adds fixed topology at threshold 2 with two laps. It reuses the frozen runtime source, track and initial numerical population from the completed two-condition experiment. All three new jobs use seed 143, population 50, a 50-generation / 2500-evaluation maximum, the same 2400 s episode cap and an eight-hour training limit each. Finalisation is additional.

The three jobs run concurrently with one numerical thread each. Fixed topology is checked at every evaluated generation for zero hidden nodes and all 48 enabled direct connections. The final report combines all five conditions, uses shared complete generations, and keeps the difference in concurrency between old and new timing measurements explicit. It does not alter the main study or claim repeated-seed evidence.

```sh
.venv/bin/python experiments/threshold_laps/overnight.py
```

Use `--prepare-only` to verify the matched setup without launching. Each invocation creates a new output folder. The prepared source snapshot and reference-experiment path must remain available until final analysis finishes.
