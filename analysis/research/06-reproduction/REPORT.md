# Block 6 Reproduction and inherited driving behaviour

14 December 2026.

The [execution record](../EVIDENCE.json) identifies the inputs, saved code and command. Each condition has five training seeds. Individuals, repeated elites and laps are related measurements.

## Question

Did evolution fail to pass on useful behaviour, or did the population improve in a way that the champion alone hides?

## How reproduction actually works

I inspected the installed `neat-python==2.0.0` implementation and saved the relevant source with the analysis. Each surviving species copies its two best members unchanged. Its parent pool contains the best 20%, rounded up, with at least two members where available. Parent selection is uniform within that pool, with replacement. Each new child receives crossover genes and then mutation. A parent can occupy both parent slots. The algorithm optimises fitness; it does not explicitly maximise the fraction of reliable drivers.

With one species of fifty, ten individuals are eligible parents, two are retained and forty-eight are new offspring. With several species, those counts are species-specific. Species offspring allocation uses normalised mean fitness, while stagnation uses the configured species maximum. The top two species are protected from stagnation removal. These are separate rules, not a global ten-parent tournament.

I classified an ID found in the immediately previous generation as retained. A new ID is offspring. For the conservative runs I also checked every recorded creating parent against the preceding population and its species-local parent pool. For retained individuals, recorded parent IDs still refer to their original creation; I did not treat them as new reproduction events.

## What the population shows

| Condition | Last-20 population completion, % | Last-20 offspring completion, % | Retained individuals / 50 |
| --- | --- | --- | --- |
| Original full NEAT | 12.1 (10.6 to 19.2) | 4.5 (2.8 to 12.2) | 4.0 (4.0 to 4.1) |
| Fixed topology | 16.6 (14.2 to 23.8) | 9.3 (6.7 to 16.6) | 4.4 (4.0 to 6.0) |
| Conservative NEAT | 29.9 (0.0 to 45.8) | 27.0 (0.0 to 43.5) | 2.0 (2.0 to 2.0) |

These are medians and ranges of five run-level last-twenty-generation means. They are descriptive summaries, not confidence intervals.

The original Spielberg offspring median is 4.46%, compared with 26.98% under conservative evolution. The corresponding population medians are 12.1% and 29.9%. The conservative condition retains fewer individuals, because it stays in one species. Its higher offspring completion therefore cannot be explained by copying more elites.

![Population and offspring learning](../figures/population-learning.png)

![Retention and reproduction](../figures/reproduction-retention.png)

## Do successful parents produce successful offspring?

| Seed | Offspring from two successful parent slots | Successful children | Completion, % |
| --- | --- | --- | --- |
| 42 | 16476 | 6594 | 40.02 |
| 43 | 924 | 151 | 16.34 |
| 44 | 0 | 0 | not defined |
| 45 | 10693 | 2847 | 26.62 |
| 46 | 15055 | 3576 | 23.75 |

The denominator is the number of new children with both creating-parent slots occupied by successful individuals. It covers all post-initial generations, rather than only the last twenty. It includes self-crosses. Seed 44 has no such category because it never produced a successful parent. The rows are related reproduction events within one run; I do not pool them into thousands of independent trials.

![Creating-parent outcomes](../figures/parent-offspring.png)

## Why the original population stayed weak

The original population did gain some useful behaviour: all twenty champions completed their own circuit and population medians improved from their initial values. What remained weak was the typical new individual. Many successful evaluations were unchanged retained members, while new offspring often failed. The original parameter settings perturb or replace an expected 43.2 of the initial 48 connection weights per mutation, compared with 12.48 under the conservative settings. These expectations describe the configured mutation distribution, not observed mutation counts. Structural changes and crossover can also change the policy.

This is a plausible explanation for losing coordinated steering, throttle and braking behaviour. The fresh conservative condition supports better behaviour retention in several seeds, but it changes several mutation settings together. It does not isolate weight mutation, topology mutation and crossover. The earlier parent-mutation diagnostic is consistent with the explanation: 2/24 reference children and 11/24 conservative children completed, across three selected parents. Those selected related children are not five independent training seeds.

The new profile also exposes the cost of smaller changes. Seed 43 first succeeds at evaluation 15,940, seed 45 at 5,882, and seed 44 never succeeds. Preserving inherited behaviour and discovering a new successful policy are different requirements. This profile improves retention for several runs but is not a generally reliable replacement.

## Limits

The original study has no creating-parent log, so its parent-specific success probabilities cannot be reconstructed. I can measure original retained-versus-new outcomes, not assign each original failure to crossover or mutation. No checkpoint contains the full population. The present analysis neither retrains controllers nor claims that extra generations would fix seed 44.

Implementation reference: [DefaultReproduction, version 2.0.0](https://github.com/CodeReclaimers/neat-python/blob/v2.0.0/neat/reproduction.py). The exact installed files and hashes are retained under `../reproduce/neat-2.0.0/`.
