# Recorded outputs

The saved training and transfer outputs are available in the repository's [study recordings release](https://github.com/C3CL3N3/BSP_Semester_5/releases/tag/study-recordings-20261214).

The downloads contain 2,391 original files: 4.50 GiB before compression, about 1.12 GiB as nine archives. Large recordings are release assets rather than Git blobs. Cloning the repository gets this index and the checksum manifest; downloading the release gets the recordings.

| Archive | Contents |
| --- | --- |
| `main-study-metadata.tar.gz` | Main batch manifest, queue, frozen source, planned configurations and job logs |
| `main-study-spielberg-full.tar.gz` | Five original full-NEAT Spielberg runs |
| `main-study-monza-full.tar.gz` | Five original full-NEAT Monza runs |
| `main-study-budapest-full.tar.gz` | Five original full-NEAT Budapest runs |
| `main-study-spielberg-fixed.tar.gz` | Five fixed-topology Spielberg runs |
| `conservative-spielberg-20261210-125759-626255Z.tar.gz` | Five conservative Spielberg runs, including their frozen source and settings |
| `transfer-study-20261202.tar.gz` | Sixty original frozen-controller transfer episodes and their checks |
| `evolution-pair-s42-20261208.tar.gz` | Earlier short seed-42 comparison |
| `evolution-inheritance-20261208.tar.gz` | Earlier mutation diagnostic around three successful parents |

The runs retain their native evaluation and species histories, generation summaries, champion controllers and trajectories, snapshot PNGs, configurations, software versions and provenance. Source recordings were not edited for publication. The release excludes older development archives, bytecode and temporary document/package-verification work.

## Download and restore

From the project root, using Python 3.11 or newer:

```sh
python tools/share_outputs.py --download dist/study-recordings-20261214
python tools/share_outputs.py --restore dist/study-recordings-20261214
```

No additional Python packages are needed for download/restoration. The helper uses [the committed manifest](recordings-manifest.json) to check archive and per-file SHA-256 hashes. It restores the original `outputs/<batch>/` paths and retains existing matching files. Different existing files are never overwritten.

All five main-study archives are needed to reconstruct the complete main batch. Alternatively, download the archives and release manifest manually, then run `--restore` with that directory. `--verify-only` checks an archive set without extracting it.

The [analysis commands](../analysis/research/REPRODUCE.md) then work with the original folder names. Saved pickle genomes belong to these recordings; loading a champion replays a controller and does not resume a saved population.
