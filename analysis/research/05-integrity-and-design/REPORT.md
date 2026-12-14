# Block 5 Uploaded results and comparison design

14 December 2026.

The [execution record](../EVIDENCE.json) identifies the inputs, saved code and command. Each condition has five training seeds. Individuals, repeated elites and laps are related measurements.

## What I checked

I reused the original record checks for the five uploaded conservative runs and repeated them for the twenty main-study runs. I then checked retained IDs, creating-parent IDs where recorded, champion pickle identities and saved generation-winner snapshots. I read the source files without changing them and hashed them before and after the analysis.

The combined data contain 25 runs, 437,500 finished evaluations and 8,750 complete populations. All runs reached 350 generations with population 50. The audit made 6,260,308 checks and found no discrepancies. Passing these checks establishes record consistency, not physical realism.

## What is held constant

The fifteen Spielberg runs have identical car, physics, observation, reward, track geometry and episode settings. The budget is 17,500 evaluations, the target is three laps and the episode cap is 1,740 simulated seconds. The first fifty recorded outcomes match exactly for each shared seed across the three conditions. The recorded Python and numerical-package versions also match between the main and conservative batches. The conservative source differs in mutation configuration and ancestry recording; it is a later exploratory condition.

## Training finished does not mean the circuit was solved

The original twenty champions all finished three laps. The conservative condition produced 4/5 successful champions. Seed 44 completed the computational budget without completing even one lap. Its best fitness is 0.04285 and its validated progress is 3.60% of the three-lap target. I keep that run in every population and seed-success comparison. It has no completed-race lap time.

## Comparison rules

Five training seeds are the repeats within a condition. I compare equal evaluation budgets and show the seed pairs. Wall time is a computational outcome: early failures are cheaper to simulate than successful three-lap episodes. A fast failed run therefore does not imply a better search method. The conservative runs used 54.52 summed training process-hours, ranging from 0.85 to 25.60 hours per seed. This total is not the elapsed duration of the three-slot queue. Replay finalisation is outside the recorded training time.

The full checks are in `../checks.json`; seed endpoints are in `../runs.csv`.
