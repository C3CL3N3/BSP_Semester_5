"""Recording delivery must detect changed bytes and retain existing user data."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from tools import share_outputs as sharing


def archive_fixture(base, name='outputs/study/result.json', payload=b'{"fitness": 3.5}\n'):
    download = base / 'download'
    download.mkdir()
    archive = download / 'recordings.tar.gz'
    with tarfile.open(archive, 'w:gz') as handle:
        info = tarfile.TarInfo(name)
        info.size = len(payload)
        handle.addfile(info, io.BytesIO(payload))
    entry = dict(name=archive.name, bytes=archive.stat().st_size, sha256=sharing.sha(archive),
                 files={name: dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())})
    (download / 'recordings-manifest.json').write_text(json.dumps({'archives': [entry]}))
    return download, archive, entry


class ShareOutputsTests(unittest.TestCase):
    def test_parts_reassemble_exact_archive_before_restoring(self):
        with tempfile.TemporaryDirectory() as temp:
            download, archive, entry = archive_fixture(Path(temp))
            original = archive.read_bytes()
            parts = []
            for i, start in enumerate(range(0, len(original), 32), 1):
                content = original[start:start + 32]
                name = archive.name + f'.part{i:03d}'
                (download / name).write_bytes(content)
                parts.append(dict(name=name, bytes=len(content), sha256=hashlib.sha256(content).hexdigest()))
            entry['parts'] = parts
            archive.unlink()
            self.assertEqual(sharing.assemble(download, entry).read_bytes(), original)

    def test_changed_part_is_rejected_without_creating_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            part = folder / 'data.part001'
            part.write_bytes(b'changed')
            entry = dict(name='data.tar.gz', bytes=8, sha256='0' * 64,
                         parts=[dict(name=part.name, bytes=8, sha256='0' * 64)])
            with self.assertRaisesRegex(ValueError, 'Changed archive part'):
                sharing.assemble(folder, entry)
            self.assertFalse((folder / 'data.tar.gz').exists())

    def test_roundtrip_keeps_native_paths_and_accepts_identical_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            download, _, _ = archive_fixture(base)
            root = base / 'project'
            with patch.object(sharing, 'ROOT', root):
                sharing.restore(download)
                path = root / 'outputs/study/result.json'
                self.assertEqual(path.read_bytes(), b'{"fitness": 3.5}\n')
                sharing.restore(download)
                self.assertEqual(path.read_bytes(), b'{"fitness": 3.5}\n')

    def test_different_existing_recording_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            download, _, _ = archive_fixture(base)
            root = base / 'project'
            path = root / 'outputs/study/result.json'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'local measurement')
            with patch.object(sharing, 'ROOT', root), self.assertRaises(FileExistsError):
                sharing.restore(download)
            self.assertEqual(path.read_bytes(), b'local measurement')

    def test_member_checksum_change_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            _, archive, entry = archive_fixture(Path(temp))
            entry['files']['outputs/study/result.json']['sha256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'Archive content differs'):
                sharing.verify(archive, entry['files'])

    def test_archive_cannot_write_outside_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            download, _, _ = archive_fixture(base, '../outside.json')
            with patch.object(sharing, 'ROOT', base / 'project'), self.assertRaisesRegex(ValueError, 'Unsafe output path'):
                sharing.restore(download)
            self.assertFalse((base / 'outside.json').exists())


if __name__ == '__main__':
    unittest.main()
