"""Check the curated article against its tables; optionally compile and render it.

Example: .venv/bin/python analysis/main_study/check_document.py --compiler /path/to/tectonic
Compilation uses the supplied executable and writes only the ignored PDF/log and
the dedicated local verification folder. No system software is installed.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics as st
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def rows(path):
    with path.open(newline='') as handle:
        return list(csv.DictReader(handle))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=ROOT / 'analysis/research')
    parser.add_argument('--compiler', type=Path)
    parser.add_argument('--previous', type=Path, help='Require unchanged compact numerical tables from an earlier execution')
    args = parser.parse_args()
    folder = args.folder.resolve()
    source = folder / 'RESEARCH_NOTES.tex'
    text = source.read_text()
    assert '@@' not in text and '\u2014' not in text
    stack = []
    for token in re.finditer(r'\\(begin|end)\{([^}]+)\}', text):
        operation, environment = token.groups()
        if operation == 'begin':
            stack.append(environment)
        else:
            assert stack.pop() == environment, token.group()
    assert not stack
    depth = 0
    for token in re.finditer(r'(?<!\\)[{}]', text):
        depth += 1 if token.group() == '{' else -1
        assert depth >= 0
    assert depth == 0
    for name in re.findall(r'\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}', text):
        path = folder / name
        if not path.exists():
            path = folder / 'figures' / name
        assert path.read_bytes().startswith(b'%PDF')
    for path in folder.rglob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)', path.read_text()):
            if link.startswith(('https:', 'http:', '#')):
                continue
            target = link.split('#')[0]
            if args.compiler and (path.parent / target).resolve() == source.with_suffix('.pdf'):
                continue  # This is the output about to be compiled below.
            assert (path.parent / target).exists(), (path, target)
    evidence = json.loads((folder / 'EVIDENCE.json').read_text())
    assert evidence['failed_checks'] == 0 and evidence['inputs_unchanged'] is True
    for name, digest in evidence['sources_sha256'].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    runs, champions = rows(folder / 'runs.csv'), rows(folder / 'champions.csv')
    for summary in rows(folder / 'condition-summary.csv'):
        key = (summary['track'], summary['condition'])
        group = [r for r in runs if (r['track'], r['condition']) == key]
        selected = [r for r in champions if (r['track'], r['condition']) == key]
        times = [float(r['mean_lap_s']) for r in selected if r['completed'] == 'True']
        assert len(group) == len(selected) == int(summary['seeds']) == 5
        assert len(times) == int(summary['successful_champions'])
        assert math.isclose(st.median(times), float(summary['lap_median_s']), rel_tol=1e-12)
        for name, field in [('last20_success_median', 'last20_success'),
                            ('last20_offspring_median', 'last20_offspring_success'),
                            ('final_success_median', 'final_success')]:
            assert math.isclose(st.median(float(r[field]) for r in group), float(summary[name]), rel_tol=1e-12)
    failed = [r for r in champions if r['completed'] == 'False']
    assert len(failed) == 1 and failed[0]['condition'] == 'conservative' and failed[0]['seed'] == '44'
    assert not failed[0]['mean_lap_s'] and not failed[0]['best_lap_s']
    if args.previous:
        for name in ('runs.csv', 'champions.csv', 'pace.csv', 'condition-summary.csv',
                     'parent-outcomes.csv', 'paired-differences.csv', 'direct-edge-similarity.csv'):
            assert rows(folder / name) == rows(args.previous / name), f'Numerical table changed: {name}'
    output = ROOT / 'outputs/document-verification' / datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%fZ')
    output.mkdir(parents=True, exist_ok=False)
    result = dict(status='passed', checked_utc=datetime.now(timezone.utc).isoformat(),
                  checks=['LaTeX environments and braces', 'Relative figure and Markdown links',
                          'Analysis source hashes', 'Seed denominators and conditional pace',
                          'Population endpoint medians', 'Failed seed preserved without race time'],
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), compiled=False)
    if args.compiler:
        env = os.environ.copy()
        env['TECTONIC_CACHE_DIR'] = str(Path(tempfile.gettempdir()) / 'bsp-tectonic-cache')
        with (output / 'compile.log').open('w') as log:
            compile_result = subprocess.run([str(args.compiler.resolve()), '--keep-logs', str(source)],
                                            cwd=folder, env=env, text=True, stdout=log,
                                            stderr=subprocess.STDOUT, timeout=300)
        if compile_result.returncode:
            print((output / 'compile.log').read_text())
            raise RuntimeError('LaTeX compilation failed')
        pdf = source.with_suffix('.pdf')
        info = subprocess.check_output(['pdfinfo', str(pdf)], text=True)
        (output / 'pdfinfo.txt').write_text(info)
        subprocess.run(['pdftotext', '-layout', str(pdf), str(output / 'article.txt')], check=True)
        subprocess.run(['pdftoppm', '-r', '70', '-png', str(pdf), str(output / 'page')], check=True)
        from PIL import Image, ImageOps, ImageDraw
        pages = sorted(output.glob('page-*.png'))
        thumbs = []
        for i, path in enumerate(pages, 1):
            with Image.open(path) as img:
                thumb = ImageOps.contain(img.convert('RGB'), (230, 330))
            tile = Image.new('RGB', (250, 355), '#dfe4ea')
            tile.paste(thumb, ((250 - thumb.width) // 2, 8))
            ImageDraw.Draw(tile).text((8, 337), f'Page {i}', fill='black')
            thumbs.append(tile)
        sheet = Image.new('RGB', (1000, 355 * math.ceil(len(thumbs) / 4)), 'white')
        for i, tile in enumerate(thumbs):
            sheet.paste(tile, ((i % 4) * 250, (i // 4) * 355))
        sheet.save(output / 'contact-sheet.png')
        result.update(compiled=True, pages=len(pages), pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest())
    (output / 'CHECKS.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: document checks; compiled={result["compiled"]}. Evidence: {output}')


if __name__ == '__main__':
    main()
