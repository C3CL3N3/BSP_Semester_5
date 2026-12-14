"""Package the study recordings for a release, or restore its checked archives.

Pack:    python tools/share_outputs.py --pack dist/study-recordings-20261214
Restore: python tools/share_outputs.py --restore dist/study-recordings-20261214

Archives retain native outputs/ paths. Restoring never replaces a different
existing file. Bytecode, machine desktop files and verification scratch work
are excluded; numerical records, controllers, replays and frozen sources stay.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TAG = 'study-recordings-20261214'
REPO = 'C3CL3N3/BSP_Semester_5'
MAIN = 'study-20261126-053354-965748Z'
OTHER = ['conservative-spielberg-20261210-125759-626255Z', 'transfer-study-20261202',
         'evolution-pair-s42-20261208', 'evolution-inheritance-20261208']
PART_BYTES = 16 * 1024**2


def sha(path):
    result = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def recordings(folder):
    return sorted(p for p in folder.rglob('*') if p.is_file()
                  and '__pycache__' not in p.parts and p.suffix != '.pyc'
                  and p.name not in ('.DS_Store',) and not p.name.startswith('._'))


def verify(archive, expected):
    """Read every member, not only the gzip CRC or the tar directory."""
    observed = set()
    with tarfile.open(archive, 'r:gz') as handle:
        for member in handle:
            if member.isdir():
                continue
            if not member.isfile() or member.name not in expected or member.name in observed:
                raise ValueError(f'Unexpected archive member: {member.name}')
            observed.add(member.name)
            h = hashlib.sha256()
            with handle.extractfile(member) as content:
                for chunk in iter(lambda: content.read(1024 * 1024), b''):
                    h.update(chunk)
            if h.hexdigest() != expected[member.name]['sha256']:
                raise ValueError(f'Archive content differs: {member.name}')
    if observed != set(expected):
        raise ValueError('Archive members missing')


def split_existing(folder):
    """Keep the verified archive bytes, with small resumable download assets."""
    path = folder / 'recordings-manifest.json'
    manifest = json.loads(path.read_text())
    manifest['schema_version'] = 2
    assets = []
    for entry in manifest['archives']:
        archive = folder / entry['name']
        if sha(archive) != entry['sha256']:
            raise ValueError(f'Original archive changed: {archive.name}')
        if entry['bytes'] <= PART_BYTES:
            assets.append(entry)
            continue
        parts = []
        with archive.open('rb') as handle:
            for index in range(1, 1000):
                content = handle.read(PART_BYTES)
                if not content:
                    break
                name = entry['name'] + f'.part{index:03d}'
                part = folder / name
                part.write_bytes(content)
                parts.append(dict(name=name, bytes=len(content), sha256=hashlib.sha256(content).hexdigest(),
                                  url=f'https://github.com/{REPO}/releases/download/{TAG}/{name}'))
        entry['parts'] = parts
        entry.pop('url', None)
        assets.extend(parts)
        print(f'{entry["name"]}: {len(parts)} verified parts.', flush=True)
    path.write_text(json.dumps(manifest, indent=2) + '\n')
    (folder / 'SHA256SUMS.txt').write_text(''.join(f'{a["sha256"]}  {a["name"]}\n' for a in assets))
    print(f'{len(assets)} download assets; total archive bytes unchanged.')


def assemble(folder, entry):
    target = folder / entry['name']
    if target.exists() or 'parts' not in entry:
        return target
    # Validate each part before joining, then validate the original archive.
    for part in entry['parts']:
        path = folder / part['name']
        if path.stat().st_size != part['bytes'] or sha(path) != part['sha256']:
            raise ValueError(f'Changed archive part: {path.name}')
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as out:
        temp = Path(out.name)
        for part in entry['parts']:
            with (folder / part['name']).open('rb') as content:
                shutil.copyfileobj(content, out)
    try:
        if temp.stat().st_size != entry['bytes'] or sha(temp) != entry['sha256']:
            raise ValueError(f'Reassembled archive differs: {entry["name"]}')
        temp.rename(target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def pack(destination):
    destination.mkdir(parents=True, exist_ok=False)
    main = ROOT / 'outputs' / MAIN
    all_main = recordings(main)
    groups = {'main-study-metadata.tar.gz': [p for p in all_main if p.relative_to(main).parts[0] != 'runs']}
    for track, condition in [('spielberg', 'full'), ('monza', 'full'), ('budapest', 'full'), ('spielberg', 'fixed')]:
        groups[f'main-study-{track}-{condition}.tar.gz'] = [p for p in all_main
            if p.relative_to(main).parts[0] == 'runs'
            and p.relative_to(main).parts[1].startswith(track + '-s')
            and p.relative_to(main).parts[1].endswith('-' + condition)]
    assert sum(map(len, groups.values())) == len(all_main)
    for name in OTHER:
        groups[name + '.tar.gz'] = recordings(ROOT / 'outputs' / name)
    manifest = dict(schema_version=1, release_tag=TAG, repository=REPO,
                    created_utc=datetime.now(timezone.utc).isoformat(), archives=[])
    total = sum(p.stat().st_size for paths in groups.values() for p in paths)
    print(f'Packing {sum(map(len, groups.values()))} files; {total / 1024**3:.2f} GiB uncompressed.', flush=True)
    for name, paths in groups.items():
        if not paths:
            raise ValueError(f'Empty selection: {name}')
        target = destination / name
        expected = {}
        print(f'Packing {name}: {len(paths)} files.', flush=True)
        with tarfile.open(target, 'w:gz', compresslevel=3) as handle:
            for path in paths:
                if path.is_symlink():
                    raise ValueError(f'Refusing symlink: {path}')
                relative = path.relative_to(ROOT).as_posix()
                before = path.stat()
                digest = sha(path)
                handle.add(path, arcname=relative, recursive=False)
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise ValueError(f'Input changed while packing: {relative}')
                expected[relative] = dict(bytes=before.st_size, sha256=digest)
        if target.stat().st_size >= 2 * 1024**3:
            raise ValueError(f'Asset exceeds the GitHub release limit: {name}')
        verify(target, expected)
        entry = dict(name=name, bytes=target.stat().st_size, sha256=sha(target), files=expected,
                     url=f'https://github.com/{REPO}/releases/download/{TAG}/{name}')
        manifest['archives'].append(entry)
        print(f'Verified {name}: {entry["bytes"] / 1024**2:.1f} MiB.', flush=True)
    manifest['uncompressed_bytes'] = total
    manifest['archive_bytes'] = sum(a['bytes'] for a in manifest['archives'])
    manifest['excluded'] = ['outputs/archive (older development material)', 'document/package verification scratch folders',
                            'bytecode and desktop metadata']
    (destination / 'recordings-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (destination / 'SHA256SUMS.txt').write_text(''.join(f'{a["sha256"]}  {a["name"]}\n' for a in manifest['archives']))
    print(f'Complete: {manifest["archive_bytes"] / 1024**2:.1f} MiB across {len(groups)} archives.', flush=True)


def restore(folder, verify_only=False):
    manifest = json.loads((folder / 'recordings-manifest.json').read_text())
    for entry in manifest['archives']:
        archive = assemble(folder, entry)
        if archive.stat().st_size != entry['bytes'] or sha(archive) != entry['sha256']:
            raise ValueError(f'Wrong archive bytes: {archive.name}')
        verify(archive, entry['files'])
        if verify_only:
            print(f'Verified: {archive.name}', flush=True)
            continue
        with tarfile.open(archive, 'r:gz') as handle:
            for member in handle:
                if member.isdir():
                    continue
                name = PurePosixPath(member.name)
                if name.is_absolute() or '..' in name.parts or name.parts[0] != 'outputs' or not member.isfile():
                    raise ValueError(f'Unsafe output path: {name}')
                target = ROOT / name
                if not target.resolve().is_relative_to((ROOT / 'outputs').resolve()):
                    raise ValueError(f'Output path escapes through a symlink: {name}')
                expected = entry['files'][member.name]['sha256']
                if target.exists():
                    if sha(target) != expected:
                        raise FileExistsError(f'Existing different recording retained: {target}')
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
                    temp = Path(out.name)
                    with handle.extractfile(member) as content:
                        shutil.copyfileobj(content, out)
                try:
                    if sha(temp) != expected:
                        raise ValueError(f'Extracted bytes differ: {name}')
                    temp.rename(target)
                finally:
                    temp.unlink(missing_ok=True)
        print(f'Restored: {archive.name}', flush=True)


def download(folder):
    """Use the committed manifest to pin every downloaded release asset."""
    manifest_path = ROOT / 'outputs/recordings-manifest.json'
    manifest = json.loads(manifest_path.read_text())
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(manifest_path, folder / 'recordings-manifest.json')
    missing = []
    for entry in manifest['archives']:
        path = folder / entry['name']
        if path.exists():
            if sha(path) != entry['sha256']:
                raise FileExistsError(f'Existing different archive retained: {path}')
        else:
            missing.append(entry)
    assets = [part for entry in missing for part in entry.get('parts', [entry])]
    for entry in assets:
        path = folder / entry['name']
        if path.exists():
            if sha(path) != entry['sha256']:
                raise FileExistsError(f'Existing different download retained: {path}')
            continue
        partial = path.with_suffix(path.suffix + '.partial')
        if partial.exists():
            raise FileExistsError(f'Inspect the incomplete download before retrying: {partial}')
        print(f'Downloading {entry["name"]}: {entry["bytes"] / 1024**2:.1f} MiB.', flush=True)
        request = Request(entry['url'], headers={'User-Agent': 'BSP-recordings-download'})
        try:
            with urlopen(request, timeout=120) as response, partial.open('xb') as out:
                shutil.copyfileobj(response, out)
            if partial.stat().st_size != entry['bytes'] or sha(partial) != entry['sha256']:
                raise ValueError(f'Download differs from the committed hash: {path.name}')
            partial.rename(path)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
    for entry in manifest['archives']:
        assemble(folder, entry)
    print(f'Downloads verified. Restore with: python tools/share_outputs.py --restore {folder}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--pack', type=Path)
    modes.add_argument('--restore', type=Path)
    modes.add_argument('--download', type=Path)
    modes.add_argument('--split-existing', type=Path, help='Split verified local archives into 16 MiB release assets')
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.pack:
        pack(args.pack.resolve())
    elif args.restore:
        restore(args.restore.resolve(), args.verify_only)
    elif args.download:
        download(args.download.resolve())
    else:
        split_existing(args.split_existing.resolve())


if __name__ == '__main__':
    main()
