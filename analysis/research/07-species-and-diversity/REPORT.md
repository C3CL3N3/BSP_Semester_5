# Block 7 Species and genetic diversity

14 December 2026.

The [execution record](../EVIDENCE.json) identifies the inputs, saved code and command. Each condition has five training seeds. Individuals, repeated elites and laps are related measurements.

## Method

I used recorded species memberships, sizes and pairwise genome-distance summaries. Species IDs are local to a run. The 1,225 unordered pairs in a population of fifty are dependent measurements, so I summarise each population and keep the five seeds visible. Genetic distance measures genotype differences under the configured metric; it is not distance between driving lines.

| Condition | Seed | Species observed, min to max | Final mean pairwise distance | Final pairs below threshold, % |
| --- | --- | --- | --- | --- |
| Original full NEAT | 42 | 1 to 4 | 1.473 | 80.9 |
| Original full NEAT | 43 | 1 to 5 | 1.457 | 90.5 |
| Original full NEAT | 44 | 1 to 4 | 1.312 | 97.8 |
| Original full NEAT | 45 | 1 to 5 | 1.492 | 85.4 |
| Original full NEAT | 46 | 1 to 4 | 1.455 | 91.1 |
| Fixed topology | 42 | 1 to 3 | 1.355 | 92.6 |
| Fixed topology | 43 | 1 to 3 | 1.325 | 90.4 |
| Fixed topology | 44 | 1 to 5 | 1.386 | 89.4 |
| Fixed topology | 45 | 1 to 4 | 1.315 | 95.9 |
| Fixed topology | 46 | 1 to 3 | 1.369 | 88.7 |
| Conservative NEAT | 42 | 1 to 1 | 0.258 | 100.0 |
| Conservative NEAT | 43 | 1 to 1 | 0.219 | 100.0 |
| Conservative NEAT | 44 | 1 to 1 | 0.256 | 100.0 |
| Conservative NEAT | 45 | 1 to 1 | 0.236 | 100.0 |
| Conservative NEAT | 46 | 1 to 1 | 0.395 | 100.0 |

![Species and distance histories](../figures/species-diversity.png)

## What changed

All five conservative runs remain in one species for all 350 generations. The original Spielberg full-NEAT runs reach four or five species; fixed topology reaches three to five. In the conservative final populations every recorded pair is below threshold 2.0. The final mean distance is much lower than under either original condition.

One species does not imply identical networks or identical behaviour. The conservative populations still contain successes and failures with different weights and structures. But there is less separation under this particular genetic metric. Higher offspring completion therefore coexists with reduced genetic spread.

## Why seed 44 can remain stuck

The stagnation rule protects the best two species. With only one species, that group cannot be removed through stagnation. Two elites continue to retain the best available policy, even when that policy does not solve the task. Smaller mutations and the single-species history are consistent with limited exploration in seed 44. The data do not establish that the threshold alone caused its failure or that lowering it would solve the problem.

The figure uses the threshold as a reference, but mean pairwise distance does not reproduce the species-assignment rule. Speciation compares genomes with representatives and is history-dependent; a mean below two can coexist with several species in the original runs.

## What remains uncertain

This experiment does not vary the threshold or stagnation protection. I cannot identify an optimal threshold from these histories. The conservative condition shows a retention-versus-exploration trade-off; it does not establish a healthy long-term diversity target.
