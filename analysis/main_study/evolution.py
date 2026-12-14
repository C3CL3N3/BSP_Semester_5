"""Analyse reproduction, species, effective topology and pace after training.

Example:
  .venv/bin/python analysis/main_study/evolution.py --output analysis/reports/evolution-20261214

No training or new physical trials are started. Only trusted local champion
pickles are read. All calculations, source copies and input hashes are retained.
"""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.cache/matplotlib'))
os.environ.setdefault('XDG_CACHE_HOME', str(ROOT / '.cache'))

from analysis.main_study.evolution_data import collect, file_hash
from analysis.study import write_csv

SOURCES = ['analysis/main_study/evolution.py', 'analysis/main_study/evolution_data.py',
           'analysis/main_study/evolution_plots.py', 'analysis/main_study/evolution_reports.py',
           'analysis/main_study/population_data.py', 'analysis/first_look/first_look.py',
           'analysis/study.py', 'train.py', 'tests/test_evolution_analysis.py']


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, default=ROOT / 'outputs/study-20261126-053354-965748Z')
    parser.add_argument('--conservative', type=Path, default=ROOT / 'outputs/conservative-spielberg-20261210-125759-626255Z')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--tables-only', action='store_true', help='Audit and export calculations without figures/reports')
    parser.add_argument('--publish-docs', action='store_true', help='Refresh the small tracked research document folder')
    args = parser.parse_args()
    if args.publish_docs and args.tables_only:
        parser.error('--publish-docs requires the reports and figures')
    output = args.output.resolve()
    for batch in (args.study.resolve(), args.conservative.resolve()):
        if output == batch or batch in output.parents:
            raise ValueError('Analysis output must be outside training data')
    output.mkdir(parents=True, exist_ok=False)
    def log(message):
        line = f'{datetime.now(timezone.utc).isoformat()} {message}'
        print(line, flush=True)
        with (output / 'RUN.log').open('a') as handle:
            handle.write(line + '\n')
    metadata = dict(started_utc=datetime.now(timezone.utc).isoformat(), status='running',
                    command=shlex.join([sys.executable, *sys.argv]),
                    versions={'python': platform.python_version(), **{p: version(p) for p in
                              ('neat-python', 'numpy', 'shapely', 'matplotlib', 'pygame-ce')}},
                    sources_sha256={name: file_hash(ROOT / name) for name in SOURCES if (ROOT / name).exists()})
    dump(output / 'RUN.json', metadata)
    try:
        data = collect([('main', args.study), ('conservative', args.conservative)], log)
        audit = data['audits']
        dump(output / 'checks.json', dict(checked=dict(audit.checked), failed=dict(audit.failed), examples=audit.examples))
        if audit.failed:
            raise ValueError(f'Unresolved audit failures: {dict(audit.failed)}; {audit.examples[:5]}')
        for key in ('runs', 'generations', 'species', 'offspring', 'outcomes', 'pace', 'champions', 'snapshots', 'edges', 'paired_initial'):
            write_csv(output / f'{key}.csv', data[key])
        dump(output / 'summary.json', {key: data[key] for key in ('runs', 'champions', 'pace', 'graphs')})
        code = output / 'reproduce/code'
        for name in SOURCES:
            source = ROOT / name
            if source.exists():
                target = code / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        # Preserve the implementation actually inspected, not the current web docs.
        import neat
        library = Path(neat.__file__).parent
        for name in ('reproduction.py', 'genome.py', 'genes.py', 'attributes.py', 'graphs.py',
                     'species.py', 'stagnation.py', 'activations.py', 'nn/feed_forward.py'):
            path = library / name
            target = output / 'reproduce/neat-2.0.0' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            metadata.setdefault('library_sha256', {})[name] = file_hash(path)
        if not args.tables_only:
            from analysis.main_study.evolution_plots import figures
            from analysis.main_study.evolution_reports import reports
            log('Draw seed-level figures and effective controller graphs.')
            figures(data, output)
            log('Write the analysis blocks and LaTeX research document.')
            reports(data, output)
        log('Check that all source data are unchanged.')
        changed = [name for name, digest in data['inputs'].items() if file_hash(Path(name)) != digest]
        if changed:
            raise RuntimeError(f'Training inputs changed: {changed}')
        metadata.update(status='complete', finished_utc=datetime.now(timezone.utc).isoformat(),
                        inputs_sha256=data['inputs'], inputs_unchanged=True,
                        comparisons=sum(audit.checked.values()), failed_checks=sum(audit.failed.values()))
        dump(output / 'RUN.json', metadata)
        (output / 'REPRODUCE.md').write_text(
            '# Reproduce this analysis\n\n```sh\n' + metadata['command'] + '\n```\n\n'
            'Choose a new output folder. The source recordings are read only. '
            'The command starts no training or simulator episodes. Trusted saved genomes are loaded for graph inspection.\n\n'
            '`RUN.json` records input, code and library hashes and software versions. '
            '`reproduce/` contains the exact analysis code and inspected NEAT implementation. '
            'The figures, CSV tables and reports are calculated from the same execution.\n')
        if args.publish_docs:
            publish(output, metadata)
        log(f'Complete: {output}')
    except BaseException as exc:
        metadata.update(status='failed', error=str(exc))
        dump(output / 'RUN.json', metadata)
        raise


def publish(output, metadata):
    """Keep the article and its evidence readable without publishing raw runs."""
    from analysis.main_study.evolution_reports import BLOCKS
    target = ROOT / 'analysis/research'
    target.mkdir(exist_ok=True)
    for name in ('RESEARCH_ANALYSIS.tex', 'condition-summary.csv', 'paired-differences.csv',
                 'champions.csv', 'runs.csv', 'pace.csv', 'parent-outcomes.csv', 'direct-edge-similarity.csv', 'checks.json'):
        shutil.copy2(output / name, target / name)
    # Markdown needs previews; LaTeX needs vector figures. Both serve a reader.
    (target / 'figures').mkdir(exist_ok=True)
    for path in (output / 'figures').iterdir():
        shutil.copy2(path, target / 'figures' / path.name)
    for block in BLOCKS:
        (target / block).mkdir(exist_ok=True)
        prose = (output / block / 'REPORT.md').read_text()
        prose = prose.replace('[execution record](../REPRODUCE.md)', '[execution record](../EVIDENCE.json)')
        (target / block / 'REPORT.md').write_text(prose)
    shutil.copy2(output / 'REPORT.md', target / 'FINDINGS.md')
    prose = (target / 'FINDINGS.md').read_text().replace('`RUN.json`, the saved source copies and CSV tables',
              '`EVIDENCE.json` and the compact CSV tables; the full local execution also retains `RUN.json` and exact code copies')
    (target / 'FINDINGS.md').write_text(prose)
    # Paths in the public evidence inventory are repository-relative.
    evidence = {k: metadata[k] for k in ('started_utc', 'finished_utc', 'versions', 'sources_sha256',
                                        'library_sha256', 'inputs_unchanged', 'comparisons', 'failed_checks')}
    evidence['inputs_sha256'] = {str(Path(name).relative_to(ROOT)): digest
                                 for name, digest in metadata['inputs_sha256'].items()}
    evidence['command'] = '.venv/bin/python analysis/main_study/evolution.py --output analysis/reports/evolution-rerun --publish-docs'
    dump(target / 'EVIDENCE.json', evidence)
    (target / 'REPRODUCE.md').write_text('# Reproduce the research document\n\n```sh\n' + evidence['command'] + '\n```\n\n'
        'Use a new output folder and the two training batches described in README.md. '
        '`EVIDENCE.json` contains input, analysis-code and inspected-library hashes, package versions and audit totals. '
        'The full local execution also retains exact source copies and detailed per-run tables.\n')


if __name__ == '__main__':
    main()
