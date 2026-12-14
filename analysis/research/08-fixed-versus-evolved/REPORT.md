# Block 8 Fixed topology versus topology evolution

14 December 2026.

The [execution record](../EVIDENCE.json) identifies the inputs, saved code and command. Each condition has five training seeds. Individuals, repeated elites and laps are related measurements.

## Question and comparison

I compared the five matched Spielberg seeds at 17,500 evaluations. Both original conditions start with sixteen inputs, three sigmoid outputs, no hidden nodes and 48 direct input-to-output connections. The fixed condition disables structural and enabled-state mutations while evolving weights and biases. It therefore tests a stable direct architecture, not a manually designed hidden network.

| Seed | Original champion lap, s | Fixed champion lap, s | Fixed minus original, s | Conservative champion lap, s |
| --- | --- | --- | --- | --- |
| 42 | 288.13 | 248.98 | -39.15 | 250.58 |
| 43 | 313.22 | 266.07 | -47.15 | 264.65 |
| 44 | 271.35 | 263.59 | -7.77 | not reached |
| 45 | 230.17 | 273.49 | 43.31 | 214.18 |
| 46 | 261.60 | 148.85 | -112.75 | 173.65 |

The fixed champion is faster in 4/5 seed pairs. The median paired difference is -39.15 s per lap. Seed 45 favours original full NEAT. Five pairs are a small sample; I report the differences without claiming a universal architecture advantage.

The median selected-champion mean lap is 271.35 s for original full NEAT and 263.59 s for fixed topology. The last-twenty-generation population completion medians are 12.1% and 16.6%. The median of paired differences and the difference between condition medians summarise different quantities.

All four successful conservative champions are faster than their matched original full-NEAT champion. The fifth conservative seed failed. Its omission from the conditional time comparison is why I report seed success alongside pace.

![Pace by seed and final-population range](../figures/pace-comparison.png)

## Why a direct fixed network can work

The inputs already describe heading error, lateral offset, vehicle motion, boundary distances and map headings thirty and one hundred metres ahead. They provide useful geometry without requiring the network to infer it from images. Each output is a sigmoid of a weighted sum. Such a controller can form useful steering and pedal responses without hidden nodes or memory. The successful zero-hidden-node champions demonstrate that a hidden layer is not necessary to complete this deterministic task.

Fixed topology preserves all sensor-to-output routes while weights are optimised. The topology-evolving condition also spends mutations adding, disabling and deleting genes. Those changes can disrupt a useful combination before weights adapt. This is a plausible search-cost explanation under this budget, not an isolated causal measurement.

## Why did full NEAT not find the fixed solution?

It already starts in the same architecture class. The missing result is a particular set of weights and biases, not an unavailable topology. Allowing more architectures does not guarantee that a finite stochastic search finds the best weight configuration from a restricted search. Original full-NEAT champions usually become sparse direct networks, so this study shows pruning much more clearly than progressive growth.

The fixed condition also freezes enabled states, and the conservative condition changes both parameter and structural mutation rates. These are comparisons of configured search procedures. They do not isolate one structural operator or establish that 48 connections are intrinsically optimal. The fixed champions have identical unweighted architectures but markedly different lap times, which directly shows that topology alone cannot explain pace.

The original NEAT paper motivates topology evolution and protection of structural innovation. Its benchmark findings are not a guarantee for this driving task or this configuration: [Stanley and Miikkulainen, 2002](https://nn.cs.utexas.edu/downloads/papers/stanley.ec02.pdf).
