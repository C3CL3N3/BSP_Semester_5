# Population, reproduction and topology: research findings

14 December 2026. This analysis extends the four population blocks from 3 December. The new conservative condition is exploratory.

## What I did

I reconciled the five uploaded conservative runs with the twenty completed main-study runs, aligned their evaluation budgets, separated new offspring from retained elites, inspected actual creating parents where recorded, reconstructed effective champion networks and compared pace at three levels. The analysis covers 437,500 evaluations and 8,750 complete populations. It starts no new training or simulator episodes.

## 1. Did the population gain knowledge?

Yes, but the improvement was uneven. The original search found successful controllers on every circuit, while most newly created individuals still failed. The original low population median should be read as limited spread of reliable behaviour, not absence of inheritance or absence of learning.

On Spielberg, median completion over the last twenty generations rises from 12.1% under original full NEAT to 29.9% under conservative evolution. The new-offspring median rises from 4.46% to 26.98%. This is achieved with two retained individuals in every conservative generation, rather than extra elite copies.

The cost is less reliable discovery: conservative seed 44 never solves the task, seed 43 succeeds only near the end, and all five conservative runs remain in one species. The evidence supports better retention in several runs and weaker exploration in at least one. It does not establish an optimal evolution strategy.

## 2. Why was fixed topology competitive?

The fixed champion is faster in 4/5 matched Spielberg pairs. The available geometry inputs allow useful direct feedback control. Fixing the architecture keeps all direct sensor routes available while weights adapt. The broader topology search may spend part of its budget disrupting and rebuilding useful routes. This is a plausible explanation, not a measured per-operator causal effect.

Full NEAT starts with the fixed architecture, so it did not fail to discover that class. It followed different stochastic weight and structure trajectories. The fixed champions share a graph but have very different pace. Network weights, biases and resulting driving behaviour matter alongside topology.

## 3. What do the topology and time comparisons show?

| Circuit / condition | Successful selected champions | Fastest mean lap, s | Median mean lap, s | Slowest mean lap, s |
| --- | --- | --- | --- | --- |
| spielberg / full | 5/5 | 230.17 | 271.35 | 313.22 |
| monza / full | 5/5 | 190.81 | 266.03 | 333.65 |
| budapest / full | 5/5 | 182.01 | 243.17 | 290.65 |
| spielberg / fixed | 5/5 | 148.85 | 263.59 | 273.49 |
| spielberg / conservative | 4/5 | 173.65 | 232.38 | 264.65 |

Most original Spielberg champions are sparse networks without hidden nodes. More hidden nodes do not consistently imply better performance, and a failed conservative controller has an effective size overlapping successful controllers. Stored genes can overstate the network actually evaluated.

I report best, median and worst times across successful champions, within each champion's three laps, and within successful final-population members. These have different denominators. Failed attempts retain their progress and termination reason, with no fabricated lap time.

## What I would say in the meeting

> I found successful drivers in the original experiment, but successful behaviour did not spread reliably to new individuals. The conservative settings improve offspring completion in several seeds without increasing elitism. They also reduce genetic spread, and one seed never solves the circuit. Fixed topology remains a strong baseline because this task can be solved with direct geometry-based control. The results point to a balance between preserving useful policies and exploring new ones; they do not justify simply adding nodes or training longer.

## Evidence and limits

The independent repeats are the five seeds per condition. The conservative condition was chosen after inspecting the original results, so it is exploratory. Several mutation settings change together. Original parent IDs and complete failed-population genomes are unavailable. Successful-time summaries are conditional and do not replace seed success rates. Generalisation of the conservative controllers has not been tested.

The original frozen transfer batch remains separate: twenty own-circuit checks and forty cross-circuit episodes were completed. This execution does not add conservative transfer results or complete the remaining geometric explanation of transfer failures.

## Reports

- [Input checks and design](05-integrity-and-design/REPORT.md)

- [Reproduction](06-reproduction/REPORT.md)

- [Species and diversity](07-species-and-diversity/REPORT.md)

- [Fixed versus evolved topology](08-fixed-versus-evolved/REPORT.md)

- [Effective networks](09-effective-topology/REPORT.md)

- [Pace and failures](10-pace-and-failures/REPORT.md)



## Reproduce



See [REPRODUCE.md](REPRODUCE.md), `EVIDENCE.json` and the compact CSV tables; the full local execution also retains `RUN.json` and exact code copies. The LaTeX version is [RESEARCH_ANALYSIS.tex](RESEARCH_ANALYSIS.tex).
