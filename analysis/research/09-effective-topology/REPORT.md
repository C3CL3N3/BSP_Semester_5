# Block 9 Effective controller topology

14 December 2026.

The [execution record](../EVIDENCE.json) identifies the inputs, saved code and command. Each condition has five training seeds. Individuals, repeated elites and laps are related measurements.

## What I reconstructed

I loaded each trusted saved champion and used the pinned library's actual feed-forward builder. I counted the evaluated nodes and links, including bias-only nodes. Stored hidden nodes and enabled connections are separate counts: unused genes can remain in the genome. I also inspected generation winners at generations 50, 100, 200 and 350. Those snapshots are generation winners, not necessarily the final all-time champion.

| Run | Stored hidden | Effective hidden | Stored links | Enabled links | Evaluated links | Used inputs | Depth | Three laps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| main/spielberg-s42-full | 0 | 0 | 41 | 21 | 21 | 12 | 1 | yes |
| main/spielberg-s43-full | 0 | 0 | 39 | 20 | 20 | 14 | 1 | yes |
| main/spielberg-s44-full | 0 | 0 | 43 | 26 | 26 | 14 | 1 | yes |
| main/spielberg-s45-full | 0 | 0 | 40 | 11 | 11 | 10 | 1 | yes |
| main/spielberg-s46-full | 2 | 2 | 45 | 19 | 19 | 12 | 2 | yes |
| main/monza-s42-full | 1 | 1 | 39 | 14 | 14 | 11 | 2 | yes |
| main/monza-s43-full | 1 | 1 | 42 | 18 | 18 | 12 | 2 | yes |
| main/monza-s44-full | 0 | 0 | 36 | 10 | 10 | 10 | 1 | yes |
| main/monza-s45-full | 1 | 1 | 41 | 24 | 24 | 15 | 2 | yes |
| main/monza-s46-full | 0 | 0 | 36 | 14 | 14 | 10 | 1 | yes |
| main/budapest-s42-full | 0 | 0 | 28 | 9 | 9 | 7 | 1 | yes |
| main/budapest-s43-full | 0 | 0 | 33 | 17 | 17 | 12 | 1 | yes |
| main/budapest-s44-full | 1 | 1 | 42 | 23 | 23 | 14 | 2 | yes |
| main/budapest-s45-full | 4 | 2 | 42 | 20 | 17 | 11 | 2 | yes |
| main/budapest-s46-full | 1 | 0 | 35 | 11 | 9 | 8 | 1 | yes |
| main/spielberg-s42-fixed | 0 | 0 | 48 | 48 | 48 | 16 | 1 | yes |
| main/spielberg-s43-fixed | 0 | 0 | 48 | 48 | 48 | 16 | 1 | yes |
| main/spielberg-s44-fixed | 0 | 0 | 48 | 48 | 48 | 16 | 1 | yes |
| main/spielberg-s45-fixed | 0 | 0 | 48 | 48 | 48 | 16 | 1 | yes |
| main/spielberg-s46-fixed | 0 | 0 | 48 | 48 | 48 | 16 | 1 | yes |
| conservative/spielberg-s42-full | 1 | 1 | 49 | 39 | 39 | 16 | 2 | yes |
| conservative/spielberg-s43-full | 5 | 4 | 61 | 24 | 24 | 12 | 2 | yes |
| conservative/spielberg-s44-full | 2 | 1 | 55 | 26 | 24 | 15 | 2 | no |
| conservative/spielberg-s45-full | 0 | 0 | 44 | 20 | 20 | 13 | 1 | yes |
| conservative/spielberg-s46-full | 0 | 0 | 48 | 42 | 42 | 16 | 1 | yes |

![Population network sizes](../figures/network-evolution.png)

## Compare the successful controllers

Four of the five original Spielberg champions have no effective hidden nodes; the fifth has two. All fixed champions have the same direct 48-link architecture. The conservative champions range from zero to four effective hidden nodes. Their effective connection counts also vary. Successful controllers therefore do not converge to one stored size or one common depth.

![Effective champion graphs](../figures/champion-topologies.png)

Blue and red edges indicate the sign of the saved weight. Unused inputs are omitted to keep the graph legible. The middle-ranked graph is an actual controller: for the four successful conservative seeds it is the lower-middle order statistic, not the numerical median of their times. Full-size diagrams for all twenty-five champions are in `../topologies/`.

## Compare success with failure

Conservative seed 44 is a saved failed best controller, so its complete effective graph is available. It has two stored hidden nodes but only one evaluated hidden node, with 26 enabled links but 24 evaluated links. Its 3.60% progress and off-track ending show that a moderately connected network with map inputs can still fail badly. It is one failed controller, not a representative sample of all failed genotypes.

![A successful and a failed selected controller](../figures/success-failure-topologies.png)

![Failed and successful population sizes](../figures/success-failure-structure.png)

For other failed population members I have stored hidden/link counts and outcomes, but no complete genome. I compare their size distributions with successful members within each seed; I cannot reconstruct their exact networks or identify a missing critical edge. These size associations cannot separate architecture, weights and selection.

## Similarity across seeds

I compare the presence of direct edges whose sensor and output labels have the same meaning in every run. I do not match hidden nodes by their numerical IDs across independent runs. The Jaccard index compares direct-edge sets, while depth and effective counts describe the remaining structure.

| Condition | Direct-edge Jaccard, median (range) across ten seed pairs |
| --- | --- |
| Original full NEAT | 0.256 (0.148 to 0.394) |
| Fixed topology | 1.000 (1.000 to 1.000) |
| Conservative NEAT | 0.321 (0.222 to 0.717) |

![Shared direct connections](../figures/direct-edge-frequency.png)

The ten within-condition pairs share champions and are not ten independent experimental replicates. The heatmap includes the failed conservative champion and labels all five seeds as champions selected by fitness. An edge can have near-zero weight or be cancelled by other inputs. Edge presence is not feature importance, causal attribution or behavioural equivalence. I have not performed hidden-node graph-isomorphism testing or sensor ablations.
