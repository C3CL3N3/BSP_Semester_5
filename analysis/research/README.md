# Research notes

The current analysis is in [FINDINGS.md](FINDINGS.md). The same notes are available as [PDF](RESEARCH_NOTES.pdf) and [LaTeX source](RESEARCH_NOTES.tex).

The notes explain population improvement, reproduction, species, effective topology and pace across the twenty original study runs and five conservative Spielberg runs. Figures retain seed-level outcomes, including the failed conservative seed 44. Tables distinguish all-time selected champions from successful members of the final population.

The original polished article is kept locally rather than in this branch's current files. Earlier commits still contain the previously published version.

## Recordings

The [outputs index](../../outputs/README.md) links the recording downloads and restoration command. The GitHub release contains the original training and transfer folders; the large files are separate release assets. This folder keeps the compact comparison tables and figures used by the notes.

## Reproduce the analysis

From the project root:

```sh
.venv/bin/python -m unittest tests.test_evolution_analysis tests.test_population_analysis
.venv/bin/python analysis/main_study/evolution.py --output analysis/reports/notes-rerun --publish-docs
```

The inputs default to `outputs/study-20261126-053354-965748Z` and `outputs/conservative-spielberg-20261210-125759-626255Z`. Use `--study` and `--conservative` if needed. The output folder must be new.

The script recalculates the checked tables, generates figures and writes the notes. It starts no training or new simulator episodes. Each execution retains exact code copies, input hashes, package versions and its log. `--publish-docs` refreshes this folder locally; it does not push to GitHub. [EVIDENCE.json](EVIDENCE.json) records the inputs and code behind the published calculations.

The notes can also be regenerated from the compact checked tables:

```sh
.venv/bin/python analysis/main_study/research_notes.py --overwrite
```

## Compile and check

Run `pdflatex RESEARCH_NOTES.tex` twice from this folder, or upload the source and `figures/` to a LaTeX editor. The saved PDF is a reading copy; `.log` and auxiliary build files remain ignored.

```sh
.venv/bin/python analysis/main_study/check_document.py
```

For compilation and rendered-page checks as well, pass `--compiler /path/to/tectonic`. This optional step needs Poppler and writes its verification files under `outputs/document-verification/`. Neither tool is needed for training.
