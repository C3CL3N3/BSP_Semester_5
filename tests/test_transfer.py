"""A transfer changes the track, not the saved driver or its input scales."""

from copy import deepcopy
import json
from pathlib import Path
import pickle
import tempfile
import unittest

import neat

from environment import Environment, ROOT, load_config
from train import load_neat_config, run_genome
from transfer import prepare, drive


class TransferTests(unittest.TestCase):
    def test_frozen_target_retains_source_driver_and_uses_target_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            config = load_config(ROOT / 'configs/oval.json')
            config['simulation'].update(target_laps=3, max_episode_s=.1)
            (source / 'config.json').write_text(json.dumps(config))
            (source / 'neat.cfg').write_text((ROOT / 'neat.cfg').read_text())
            cfg = load_neat_config(source / 'neat.cfg')
            genome = next(iter(neat.Population(cfg).population.values()))
            with (source / 'champion.pkl').open('wb') as handle:
                pickle.dump(genome, handle)
            target = deepcopy(config)
            target['track'] = {'shape': 'file', 'path': str(ROOT / 'tracks/monza.json'),
                               'width_m': 12., 'checkpoint_spacing_m': 25.}
            target = Environment(target).config
            target['simulation'].update(max_episode_s=.2, target_laps=99)
            target['vehicle']['mass_kg'] = 999
            env, network, _ = prepare(source, target_config=target)
            self.assertEqual(env.config['track'], target['track'])
            self.assertEqual(env.track.width, 12.)
            self.assertEqual(env.target_laps, 3)
            self.assertEqual(env.simulation['max_episode_s'], .2)
            for field in ('vehicle', 'observations', 'fitness'):
                self.assertEqual(env.config[field], config[field])
            actual = drive(env, network)
            self.assertEqual(actual['metrics'], run_genome(genome, cfg, env.config)['metrics'])
            with self.assertRaises(ValueError):
                prepare(source, ROOT / 'tracks/monza.json', target_config=target)

    def test_saved_driver_and_headless_trajectory(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)
            config=load_config(ROOT/'configs/oval.json')
            config['simulation']['max_episode_s']=.1
            original=deepcopy(config)
            (source/'config.json').write_text(json.dumps(config))
            text=(ROOT/'neat.cfg').read_text()
            (source/'neat.cfg').write_text(text)
            cfg=load_neat_config(source/'neat.cfg')
            genome=next(iter(neat.Population(cfg).population.values()))
            with (source/'champion.pkl').open('wb') as handle: pickle.dump(genome,handle)
            env, network, key=prepare(source, ROOT/'tracks/monza.json')
            self.assertEqual(key,genome.key)
            for field in ('vehicle','observations','fitness','simulation'):
                self.assertEqual(env.config[field],original[field])
            expected=run_genome(genome,cfg,env.config,record=True)
            actual=drive(env,network)
            self.assertEqual(actual['metrics'],expected['metrics'])
            self.assertEqual(actual['trajectory'],expected['trajectory'])
            self.assertFalse(actual['user_stopped'])
            self.assertEqual(json.loads((source/'config.json').read_text()),original)
