"""Protect transfer reconstruction and verified episode reuse."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from analysis.main_study import transfer_study as study


class TransferStudyTests(unittest.TestCase):
    def test_own_circuit_mismatch_is_retained_and_blocks_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'manifest.json').write_text('{}')
            (folder / 'episodes').mkdir()
            source = {'path': tmp, 'genome_id': 7, 'track': 'spielberg', 'seed': 42,
                      'algorithm': 'full', 'expected_metrics': {'completed': True},
                      'files_sha256': {'champion.pkl': 'trusted-source-hash'}}
            job = {'id': 'spielberg-s42-full--spielberg', 'target': 'spielberg',
                   'own_circuit': True, 'state': 'pending'}
            with patch('transfer.prepare', return_value=(SimpleNamespace(config={}), None, 7)), \
                 patch('transfer.drive', return_value={'metrics': {'completed': False}, 'trajectory': []}):
                result = study.evaluate(folder, job, source)
            self.assertEqual(result['state'], 'mismatch')
            self.assertTrue((folder / 'episodes' / job['id'] / 'champion_episode.json').exists())
            with self.assertRaisesRegex(ValueError, 'Investigate'):
                study.reconcile(folder, [job])

    def test_resume_rejects_missing_or_changed_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            job = {'id': 'sample', 'state': 'completed'}
            with self.assertRaisesRegex(ValueError, 'no result record'):
                study.reconcile(folder, [job])
            episode = folder / 'episodes/sample'
            episode.mkdir(parents=True)
            path = episode / 'champion_episode.json'
            path.write_text('{}')
            result = {'id': 'sample', 'state': 'completed', 'episode_sha256': study.digest(path)}
            (episode / 'result.json').write_text(json.dumps(result))
            study.reconcile(folder, [job])
            path.write_text('{"changed": true}')
            with self.assertRaisesRegex(ValueError, 'Saved episode changed'):
                study.reconcile(folder, [job])
