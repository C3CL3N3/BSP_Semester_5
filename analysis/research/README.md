# Research analysis

14 December 2026. Start with [FINDINGS.md](FINDINGS.md) for the written explanation or [RESEARCH_ANALYSIS.tex](RESEARCH_ANALYSIS.tex) for the article source. The document uses first-person methods, with observations separated from possible explanations.

The original study has twenty runs: five full-NEAT seeds on each of Spielberg, Monza and Budapest, plus five fixed-topology Spielberg seeds. The exploratory follow-up adds five conservative Spielberg seeds. Every run reached 350 generations and 17,500 evaluations. Conservative seed 44 finished training without solving the circuit; it stays in the comparisons.

The main result is a trade-off. On Spielberg, the median last-twenty-generation population completion increases from 12.1% to 29.9% under conservative evolution. The new-offspring median increases from 4.46% to 26.98%. But all conservative runs stay in one species and one never succeeds. Fixed topology remains competitive, with a faster champion in four of five original matched pairs.

## Read the evidence

The [report index](FINDINGS.md#reports) links six analysis blocks. They cover input checks, reproduction, species, fixed versus evolved topology, effective networks and pace. Each explains the calculation, why I used it, the results and what cannot be concluded. [REPRODUCE.md](REPRODUCE.md) identifies the command; [EVIDENCE.json](EVIDENCE.json) records the source and input hashes. The full local execution is in `analysis/reports/evolution-20261214-final/`.

The original population reports, synthesis, meeting prompts and evolution notes were reviewed for clear wording. Original numerical results remain separate from the later conservative comparison. The first-look and one-seed development reports are historical checks; they do not replace the five-seed results.

Only the article, block reports, their selected figures, compact result tables and reproducible analysis code are committed. PNG previews make the reports readable on GitHub; vector PDFs keep the article figures sharp. Raw training data, the full per-run graph gallery, scratch exports, ZIP packaging and LaTeX build products stay outside Git. This document folder can be read independently of the recordings.

## Reproduce

Run from the repository root:

```sh
.venv/bin/python -m unittest tests.test_evolution_analysis tests.test_population_analysis
.venv/bin/python analysis/main_study/evolution.py --output analysis/reports/evolution-rerun
```

The defaults expect the original batch at `outputs/study-20261126-053354-965748Z` and the follow-up at `outputs/conservative-spielberg-20261210-125759-626255Z`. Use `--study` and `--conservative` if the folders are elsewhere. Choose a new output directory. This reads saved data and trusted champion genomes; it does not train or simulate new episodes.

Each execution saves numerical tables, PNG/PDF figures, a graph for every selected controller, six reports, the LaTeX source, software versions and input/code hashes. Input hashes are checked again at the end. Failed episodes have no completed-race lap time. The independent repeats remain the five seeds per condition.

To refresh this compact document folder after a reviewed execution, add `--publish-docs` to the analysis command. That copies the report, article, small summary tables and selected figures. It does not publish to GitHub.

## Compile the article

From this folder, run:

```sh
pdflatex RESEARCH_ANALYSIS.tex
pdflatex RESEARCH_ANALYSIS.tex
```

Or upload the article and its `figures/` folder to a LaTeX editor. The bibliography is included in the source; no bibliography processor or shell escape is needed. The generated article PDF and auxiliary files are ignored.

The figures are vector PDFs, so they remain sharp when enlarged. The larger local report also contains all seed curves, all twenty-five network diagrams, parent-outcome tables and successful-versus-failed population size comparisons.

The saved document checker verifies links, source hashes and the compact table summaries:

```sh
.venv/bin/python analysis/main_study/check_document.py
```

To compile and render for layout review as well, pass `--compiler /path/to/tectonic`. This optional check also needs the system Poppler tools. It writes its checks and page images in a separate `outputs/document-verification/` folder. These tools are not training dependencies.
