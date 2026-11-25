"""Checkpoint continuation, relocation and fixed-architecture protection."""
from pathlib import Path
import json
import pickle
import re
import shutil
import tempfile
import unittest
from environment import ROOT,load_config
from portable_training import run
from train import train as standard_train


class PortableTests(unittest.TestCase):
    def test_resume_after_move_matches_uninterrupted_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);c=load_config(ROOT/'configs/oval.json')
            c['simulation']['max_episode_s']=.1
            c['training'].update(generations=4,max_evaluations=16,wall_clock_budget_s=120,render_every_generations=0)
            cfg=p/'config.json';cfg.write_text(json.dumps(c))
            neat=p/'neat.cfg';neat.write_text(re.sub(r'(?m)^pop_size\s*=.*$','pop_size = 4',(ROOT/'neat.cfg').read_text()))
            standard_train(c,neat,p/'standard',generations=4,budget_s=120)
            run(cfg,neat,p/'continuous')
            run(cfg,neat,p/'split',segment_generations=2)
            shutil.move(p/'split',p/'moved')
            run(None,None,p/'moved',resume=True)
            for name in ['evaluations.json','generation_metrics.json','species_history.json','champion_episode.json']:
                self.assertEqual(json.loads((p/'continuous'/name).read_text()),json.loads((p/'moved'/name).read_text()))
            def genes(folder):
                with (folder/'checkpoint.pkl').open('rb') as f:pop=pickle.load(f)['population']
                return [(key,{k:vars(v) for k,v in g.nodes.items()},
                         {k:vars(v) for k,v in g.connections.items()}) for key,g in pop.population.items()]
            self.assertEqual(genes(p/'continuous'),genes(p/'moved'))
            self.assertEqual(json.loads((p/'standard/evaluations.json').read_text()),json.loads((p/'continuous/evaluations.json').read_text()))
