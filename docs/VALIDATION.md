# Mac handover checks

Checked on 3 November 2026 on the development Mac using the existing Python environment.

```sh
python -m unittest discover -s tests -q
```

All 66 tests passed. The suite covers kinematic and dynamic motion, aerodynamics, track assets, episode termination/progress, training, champion saving and replay loading/export. This version uses serial genome evaluation.

`git diff --check` passed. The supervisor ZIP was checked for corrupt members and compared byte-for-byte with the selected working files.

No new long technical-track training was performed for this handover. Interactive playback was not manually checked. Test success does not establish realistic tyre behaviour or generalisation to unseen circuits.

## Population recording update, 10 November 2026

The suite now has 69 passing tests, including partial-generation denominators, known fitness quartiles, species membership/totals, genetic distance to the generation best, repeatable population records and safe readable run names. Baseline replay saving is tested both enabled and disabled. A two-generation, four-genome smoke run also produced the population figure, which was visually checked. This short run validates recording, not learning performance. Physics and fitness were not changed by this update.

## GitHub source preparation, 10 November 2026

All 73 tests pass in the development checkout. The same source was exported without Git history, local recordings, archives or the virtual environment and tested separately using the existing interpreter/dependencies. The export includes source, tests, settings, track assets and documentation. This checks that the tests do not depend on local experiment artifacts; it is not a fresh dependency-install test.

The current `neat.cfg` uses 50 genomes. Earlier sections describe checks made before the analysis and transfer additions. No long training was run as part of repository cleanup.

## Wheel slip and speed objective, 13 November 2026

All 84 tests passed after adding `dynamic_slip`, front/rear longitudinal load transfer, axle wheel rotation, combined tyre saturation, the optional progress-weighted overlap penalty and the F1TENTH centerline importer. A technical-track baseline completed all three laps in 763.69 s. A two-generation/four-genome smoke run saved and reloaded its champion and snapshots with the new settings. A previous final champion retained exactly matching terminal metrics under its saved legacy settings. The actual upstream Monza CSV converted successfully in a temporary location (10× scale, 4460.84 m length, 22 m width). No external track data was committed.

These are implementation/driveability checks, not evidence of improved evolution or calibrated dynamics. See [PHYSICS_UPGRADE.md](PHYSICS_UPGRADE.md) for model limitations and experimental settings.

## Experiment readiness review, 19 November 2026

All 96 tests passed in a source-only temporary copy using the development virtual environment. The copy excluded local recordings, archives, Git history and the environment itself. This checks that the project does not depend on existing experiment files; it is not a fresh dependency-install test. `requirements-lock.txt` records the exact tested dependency snapshot and its Python/platform context.

New checks cover evaluation-count stopping, a partially evaluated generation, Ctrl+C champion finalisation, failure status, preserving an existing run, atomic JSON replacement after a serialisation failure, and separating analysis groups by recorded source hash. Existing checks cover deterministic evolution/reload, wheel-slip/load-transfer behaviour, timestep sensitivity, track validation, transfer, replay and old analysis formats.

A separate command-line smoke run used the active technical-track `dynamic_slip` settings with two finished evaluations and rendering disabled. It stopped at the evaluation limit, verified its reloaded champion and completed finalisation. The conservative baseline finished all three laps in 763.69 simulated seconds. Analysis generated its CSVs and figures from those records. This checks the workflow, not learning performance. The smoke run and report remain in the ignored output areas.

The source tree keeps code, tests, settings, tracks and documentation. Older root-level ZIPs were moved into `.archive/legacy-packages/`; existing experiment recordings were preserved. The existing replay camera/effects work is included in this review. Interactive playback was not manually checked during this cleanup.

Ready for controlled pilot experiments with fixed settings, source identity and evaluation budgets. This does not establish tyre calibration, numerical stability for arbitrary settings or transfer to unseen circuits. Full-population resume, batch experiments and several analysis improvements remain in `TODO.md`. Atomic writes protect each JSON file, not a multi-file transaction or the unsaved current generation after a forced kill.
