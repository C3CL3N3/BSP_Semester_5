# Reproduce the research document

```sh
.venv/bin/python analysis/main_study/evolution.py --output analysis/reports/evolution-rerun --publish-docs
```

Use a new output folder and the two training batches described in README.md. `EVIDENCE.json` contains input, analysis-code and inspected-library hashes, package versions and audit totals. The full local execution also retains exact source copies and detailed per-run tables.
