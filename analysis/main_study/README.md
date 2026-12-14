# Main study analysis code

The first analysis stage starts with the evaluated population. It produces four reports: record reconciliation, completion and progress, fitness and rewards, and failure modes. The source training folders are read only. The analysis does not load genomes, simulate driving or change the experiment settings.

## Run the population stage

From the project root:

```sh
.venv/bin/python -m unittest tests.test_population_analysis
.venv/bin/python analysis/main_study/population.py outputs/study-20261126-053354-965748Z --output analysis/reports/my-population-analysis
```

The output directory must be new. A previous report is never overwritten. The [analysis README](../README.md) gives the reproduction command and explains the locally generated population reports. The [published research notes](../research/README.md) contain the current figures and comparison tables.

## How the code works

| File | Work performed | Reason |
| --- | --- | --- |
| [population_data.py](population_data.py) | Reads one run at a time, audits records and calculates complete-generation summaries | Keeps memory bounded and checks the measurements before interpreting them |
| [population_plots.py](population_plots.py) | Draws the population, fitness, reward and outcome figures | Keeps individual seeds visible and separates population spread from variation between runs |
| [population.py](population.py) | Executes the blocks, exports tables and writes each report | Saves the command, source copies, hashes and methods with the actual results |
| [test_population_analysis.py](../../tests/test_population_analysis.py) | Checks small hand-calculated cases | Verifies overlapping lap milestones, missing lap times and reward accounting |
| [transfer_study.py](transfer_study.py) | Runs or watches frozen-controller transfer episodes | Keeps transfer evaluation separate from population analysis |

`population_data.collect` first captures input hashes and reuses the first-look frozen-file check. It then groups the original evaluation rows by generation without sorting away their serial order. `check_member` verifies lap, timing and reward identities; `check_generation` reconciles population and species summaries. `aggregate` derives each population's rates, inclusive quartiles, reward means and termination fractions.

The checkpoint table uses 50, 1,000, 2,500, 5,000, 10,000, 15,000 and 17,500 finished evaluations. The first point is the initial evaluated population. First success uses the serial position of the first fully completed three-lap episode. The final-20-generation mean completion is explicitly exploratory.

The plots use all five seeds per condition. A pointwise median across seeds is not a particular run's learning curve. The blue quartile band in the per-seed fitness figure describes that run's evaluated population; it is not a confidence interval. Lap times only describe full successes, and their successful count stays visible.

The completion contribution is derived as `2 * completed`, following the frozen environment. The recorder saves time/speed bonuses and the positive pedal-overlap penalty. The audit checks that their signed sum reconstructs fitness. These are accounting contributions, not evidence that changing a reward weight would cause better learning.

## Reproduce an execution

Each output folder includes:

- `REPORT.md`, linking the four block reports and their figures and tables.
- `REPRODUCE.md`, with the exact executed command and focused test command.
- `RUN.json`, with software versions, source hashes, input hashes, check counts and completion status.
- `RUN.log`, with the execution steps.
- `reproduce/code/`, containing the exact analysis source and tests used for that execution.
- `generations.csv`, with one row per complete evaluated population.
- `checkpoint-individuals.csv`, retaining only the agreed checkpoint populations for later distribution checks.

The script hashes inputs again after calculation and figure export. If an input changed, the execution fails. Optional `--previous <report-folder>` also requires the derived generation and checkpoint-individual tables to be byte-identical to an earlier execution. This is a reproducibility check, not a second statistical repeat.

Earlier executions are retained under `analysis/reports/.previous/`, each with its own code copies and command. The reviewed execution adds clearer figure labels, stronger before/after input checking and more concrete interpretation. Successive derived numerical tables are checked against the preceding execution.

The [research notes](../research/README.md) add reproduction, species, effective topology, the paired algorithm comparison and pace. `evolution_data.py` checks each run, `evolution_plots.py` draws the figures, `evolution_reports.py` calculates the comparison tables, and `research_notes.py` writes the explanatory notes and LaTeX source. `evolution.py` records the execution and optionally refreshes the published notes folder. The detailed geometric and spatial interpretation of transfer remains unfinished.
