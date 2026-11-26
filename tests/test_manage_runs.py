"""Queue ordering, work-conserving concurrency and failure containment."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import manage_runs


STUB = '''import sys,time,json
from pathlib import Path
folder=Path(sys.argv[1]);job=json.loads(sys.argv[2]);out=folder/job['output'];out.mkdir(parents=True)
start=time.monotonic()
if job.get('fail'):sys.exit(9)
time.sleep(job['delay'])
(out/'summary.json').write_text(json.dumps({'stop_reason':'generation_limit','evaluated_genomes':4}))
(out/'status.json').write_text(json.dumps({'phase':'complete'}))
(out/'timing.json').write_text(json.dumps({'start':start,'end':time.monotonic()}))
'''


class ManagerTests(unittest.TestCase):
    def test_three_slots_refill_without_waiting_for_wave(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/'source').mkdir()
            jobs=[{'id':str(i),'output':f'runs/{i}','log':f'{i}.log','state':'pending',
                   'delay':delay} for i,delay in enumerate([.8,.1,.8,.1,.1])]
            command=lambda job:[sys.executable,'-c',STUB,str(folder),json.dumps(job)]
            manage_runs.schedule(folder,jobs,3,command)
            timings=[json.loads((folder/j['output']/'timing.json').read_text()) for j in jobs]
            self.assertLess(timings[3]['start'],timings[0]['end'])
            self.assertLess(timings[3]['start'],timings[2]['end'])
            events=sorted([(t['start'],1) for t in timings]+[(t['end'],-1) for t in timings])
            active=peak=0
            for _,change in events:active+=change;peak=max(peak,active)
            self.assertEqual(peak,3)
            self.assertTrue(all(j['state']=='completed' for j in jobs))

    def test_failure_stops_launching_more_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/'source').mkdir()
            jobs=[{'id':str(i),'output':f'runs/{i}','log':f'{i}.log','state':'pending',
                   'delay':1,'fail':i==0} for i in range(4)]
            with self.assertRaises(RuntimeError):
                manage_runs.schedule(folder,jobs,3,lambda job:[sys.executable,'-c',STUB,str(folder),json.dumps(job)])
            self.assertEqual(jobs[0]['state'],'failed')
            self.assertEqual(jobs[3]['state'],'pending')
            self.assertFalse((folder/jobs[3]['output']).exists())

    def test_plan_order_caps_and_matched_initialisation(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'batch'
            manage_runs.prepare(folder,['spielberg','monza'],[42,43,44,45],4,1,.01,True)
            jobs=json.loads((folder/'queue.json').read_text())
            self.assertEqual([j['id'] for j in jobs[:5]],['spielberg-s42-full','spielberg-s43-full','spielberg-s44-full','spielberg-s45-full','monza-s42-full'])
            self.assertTrue(all(j['algorithm']=='fixed' for j in jobs[-4:]))
            for job in jobs:
                config=json.loads((folder/job['config']).read_text())
                self.assertEqual(config['simulation']['target_laps'],3)
                self.assertEqual(config['simulation']['max_episode_s'],1740 if job['track']=='spielberg' else 2940)
            fixed=(folder/'configs/spielberg-s42-fixed.cfg').read_text()
            self.assertIn('enabled_mutate_rate = 0.0',fixed)
            self.assertFalse((folder/'runs').exists())
            with self.assertRaises(FileExistsError):
                manage_runs.prepare(folder,['spielberg'],[42],4,1,.01,True)
