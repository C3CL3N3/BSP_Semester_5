# Block 10 Champion pace, population pace and failed attempts

14 December 2026.

The [execution record](../EVIDENCE.json) identifies the inputs, saved code and command. Each condition has five training seeds. Individuals, repeated elites and laps are related measurements.

## Three different time comparisons

I keep three questions separate: how the five selected champions differ, how the three laps of one champion differ, and how successful members of the final population differ. Failed-attempt duration is never used as a completed lap time.

## Across selected champions

| Circuit / condition | Successful selected champions | Fastest mean lap, s | Median mean lap, s | Slowest mean lap, s |
| --- | --- | --- | --- | --- |
| spielberg / full | 5/5 | 230.17 | 271.35 | 313.22 |
| monza / full | 5/5 | 190.81 | 266.03 | 333.65 |
| budapest / full | 5/5 | 182.01 | 243.17 | 290.65 |
| spielberg / fixed | 5/5 | 148.85 | 263.59 | 273.49 |
| spielberg / conservative | 4/5 | 173.65 | 232.38 | 264.65 |

These medians are conditional on success. The conservative median uses four champions; its failed fifth seed remains in the adjacent success denominator. There is no finite slowest completed-race time for all five conservative seeds. Comparing only the four successful times would hide that search failure.

## Within each selected champion

| Run | Mean lap, s | Best of three, s | Median of three, s | Worst of three, s | Mean laps 2 and 3, s |
| --- | --- | --- | --- | --- | --- |
| main/spielberg-s42-full | 288.13 | 285.84 | 287.10 | 291.44 | 286.47 |
| main/spielberg-s43-full | 313.22 | 295.61 | 296.05 | 348.01 | 295.83 |
| main/spielberg-s44-full | 271.35 | 267.55 | 267.76 | 278.75 | 267.66 |
| main/spielberg-s45-full | 230.17 | 228.59 | 228.64 | 233.29 | 228.62 |
| main/spielberg-s46-full | 261.60 | 258.88 | 258.88 | 267.05 | 258.88 |
| main/monza-s42-full | 294.40 | 293.15 | 293.15 | 296.89 | 293.15 |
| main/monza-s43-full | 333.65 | 332.25 | 332.30 | 336.41 | 332.27 |
| main/monza-s44-full | 190.81 | 188.63 | 189.11 | 194.69 | 188.87 |
| main/monza-s45-full | 205.93 | 203.30 | 203.79 | 210.70 | 203.54 |
| main/monza-s46-full | 266.03 | 264.45 | 264.45 | 269.19 | 264.45 |
| main/budapest-s42-full | 254.29 | 252.52 | 252.86 | 257.48 | 252.69 |
| main/budapest-s43-full | 290.65 | 288.00 | 290.52 | 293.42 | 289.26 |
| main/budapest-s44-full | 240.35 | 237.42 | 237.43 | 246.21 | 237.43 |
| main/budapest-s45-full | 182.01 | 179.75 | 179.83 | 186.44 | 179.79 |
| main/budapest-s46-full | 243.17 | 240.59 | 240.89 | 248.03 | 240.74 |
| main/spielberg-s42-fixed | 248.98 | 248.09 | 248.33 | 250.52 | 248.21 |
| main/spielberg-s43-fixed | 266.07 | 264.40 | 265.72 | 268.09 | 265.06 |
| main/spielberg-s44-fixed | 263.59 | 261.19 | 263.74 | 265.83 | 262.47 |
| main/spielberg-s45-fixed | 273.49 | 270.49 | 270.59 | 279.38 | 270.54 |
| main/spielberg-s46-fixed | 148.85 | 146.76 | 147.18 | 152.61 | 146.97 |
| conservative/spielberg-s42-full | 250.58 | 247.37 | 247.62 | 256.76 | 247.50 |
| conservative/spielberg-s43-full | 264.65 | 250.03 | 250.63 | 293.28 | 250.33 |
| conservative/spielberg-s44-full | not reached | not reached | not reached | not reached | not reached |
| conservative/spielberg-s45-full | 214.18 | 211.98 | 212.52 | 218.04 | 212.25 |
| conservative/spielberg-s46-full | 173.65 | 170.40 | 170.70 | 179.86 | 170.55 |

The primary mean includes the standing-start lap. Laps two and three provide a secondary pace description. The three laps share a controller and episode, so they are not independent repeats. Each champion is selected by total fitness, not by an independent lap-time test.

## Within the final population

| Run | Three-lap successes / 50 | Fastest successful mean, s | Median successful mean, s | Slowest successful mean, s | Failed members |
| --- | --- | --- | --- | --- | --- |
| main/spielberg-s42-full | 4/50 | 288.13 | 295.33 | 305.99 | 46 |
| main/spielberg-s43-full | 5/50 | 313.22 | 315.07 | 410.96 | 45 |
| main/spielberg-s44-full | 5/50 | 271.35 | 280.06 | 374.78 | 45 |
| main/spielberg-s45-full | 9/50 | 230.17 | 258.13 | 516.37 | 41 |
| main/spielberg-s46-full | 5/50 | 261.60 | 277.67 | 365.46 | 45 |
| main/monza-s42-full | 14/50 | 294.40 | 504.72 | 780.30 | 36 |
| main/monza-s43-full | 12/50 | 333.65 | 529.91 | 790.63 | 38 |
| main/monza-s44-full | 6/50 | 190.81 | 213.48 | 672.51 | 44 |
| main/monza-s45-full | 7/50 | 205.93 | 347.92 | 468.02 | 43 |
| main/monza-s46-full | 9/50 | 266.03 | 354.22 | 795.43 | 41 |
| main/budapest-s42-full | 12/50 | 254.29 | 306.57 | 577.95 | 38 |
| main/budapest-s43-full | 5/50 | 290.65 | 302.45 | 471.37 | 45 |
| main/budapest-s44-full | 6/50 | 240.35 | 280.88 | 320.89 | 44 |
| main/budapest-s45-full | 8/50 | 182.01 | 210.75 | 402.96 | 42 |
| main/budapest-s46-full | 6/50 | 243.17 | 257.00 | 609.10 | 44 |
| main/spielberg-s42-fixed | 10/50 | 248.98 | 391.01 | 569.25 | 40 |
| main/spielberg-s43-fixed | 6/50 | 266.07 | 292.65 | 554.35 | 44 |
| main/spielberg-s44-fixed | 12/50 | 263.59 | 333.77 | 498.70 | 38 |
| main/spielberg-s45-fixed | 7/50 | 273.49 | 287.67 | 375.86 | 43 |
| main/spielberg-s46-fixed | 13/50 | 148.84 | 323.47 | 497.28 | 37 |
| conservative/spielberg-s42-full | 21/50 | 250.58 | 290.97 | 401.04 | 29 |
| conservative/spielberg-s43-full | 4/50 | 264.65 | 265.09 | 315.90 | 46 |
| conservative/spielberg-s44-full | 0/50 | not reached | not reached | not reached | 50 |
| conservative/spielberg-s45-full | 13/50 | 214.18 | 256.21 | 296.80 | 37 |
| conservative/spielberg-s46-full | 15/50 | 173.65 | 217.24 | 244.50 | 35 |

![Pace comparison](../figures/pace-comparison.png)

A successful final member can be much slower than the selected champion. A fast champion and a reliable population therefore answer different questions. Raw seconds are compared within a circuit; Monza and Budapest have different lengths and geometry.

## What the saved controls add

The trajectory record also contains the three action commands at every controller update. I export mean throttle/brake commands and fractions of action samples above 0.95 throttle or 0.10 brake in `../champions.csv`. These are command samples, not tyre force or measured acceleration.

Fixed Spielberg seed 46, the fastest selected Spielberg champion, has mean throttle 0.807 and uses brake above 0.10 in about 48.2% of action samples. The failed conservative seed 44 uses mean throttle 0.875 and almost no braking, but leaves the road. High throttle by itself is therefore not evidence of good performance. This comparison does not locate the failure cause or establish that a braking intervention would fix it.

## Remaining limits

Only selected-controller trajectories were saved. I cannot map every failed member to a corner or recover its tyre-load history. A physical explanation of an individual departure would require a separately identified replay diagnostic. This analysis does not silently rerun failed individuals.
