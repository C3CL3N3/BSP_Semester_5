"""Configuration controls and honest offspring-versus-retained measurements."""
import copy
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import neat

from environment import ROOT, load_config
from train import GenomeEvaluator, load_neat_config
from analysis.evolution.check_inheritance import mutate_parent


def numerical_population(config, seed):
    state = random.getstate()
    try:
        random.seed(seed)
        pop = neat.Population(config)
        return [(key, [(k, c.weight, c.enabled, c.innovation) for k, c in g.connections.items()],
                 [(k, n.bias, n.response, n.activation) for k, n in g.nodes.items()])
                for key, g in pop.population.items()]
    finally:
        random.setstate(state)


class EvolutionStrategyTests(unittest.TestCase):
    def test_mutation_preserves_source_parent_and_global_random_state(self):
        cfg = load_neat_config(ROOT / 'neat.cfg')
        parent = next(iter(neat.Population(cfg).population.values()))
        parent.fitness = 4.
        before = ([(k, c.weight, c.enabled, c.innovation) for k, c in parent.connections.items()],
                  [(k, n.bias) for k, n in parent.nodes.items()])
        state = random.getstate()
        child = mutate_parent(parent, cfg, 123)
        self.assertEqual(random.getstate(), state)
        self.assertIsNot(child, parent)
        self.assertIsNone(child.fitness)
        self.assertEqual(parent.fitness, 4.)
        self.assertEqual(before, ([(k, c.weight, c.enabled, c.innovation) for k, c in parent.connections.items()],
                                  [(k, n.bias) for k, n in parent.nodes.items()]))

    def test_strategy_starts_from_identical_numerical_population(self):
        baseline = load_neat_config(ROOT / 'configs/neat_reference.cfg')
        conservative = load_neat_config(ROOT / 'neat.cfg')
        self.assertEqual(numerical_population(baseline, 42), numerical_population(conservative, 42))
        # Keep parent selection and elite retention fixed: the new profile must
        # earn any improvement through offspring, rather than extra elite copies.
        for field in ('elitism', 'survival_threshold', 'min_species_size'):
            self.assertEqual(getattr(baseline.reproduction_config, field), getattr(conservative.reproduction_config, field))
        self.assertEqual(baseline.species_set_config.compatibility_threshold, 2.)
        self.assertEqual(conservative.species_set_config.compatibility_threshold, 2.)
        self.assertTrue(conservative.genome_config.single_structural_mutation)
        self.assertAlmostEqual(sum(getattr(conservative.genome_config, k) for k in
                             ('conn_add_prob', 'conn_delete_prob', 'node_add_prob', 'node_delete_prob')), .14)

    def test_new_offspring_success_is_not_elite_success(self):
        config = load_config(ROOT / 'configs/oval.json')
        config['training']['render_every_generations'] = 0
        cfg = load_neat_config(ROOT / 'neat.cfg')
        pop = neat.Population(cfg)
        a, b = list(pop.population.values())[:2]
        child = copy.deepcopy(a); child.key = 1001
        def result(genome, *_args, **_kwargs):
            return {'metrics': {'fitness': float(genome.key), 'completed': genome.key == 1001,
                                'laps_completed': 3 if genome.key == 1001 else 0,
                                'termination_reason': 'completed' if genome.key == 1001 else 'stalled'}}
        with tempfile.TemporaryDirectory() as tmp:
            evaluator = GenomeEvaluator(config, output_dir=Path(tmp))
            evaluator.ancestors = {child.key: (a.key, b.key)}
            state = random.getstate()
            with patch('train.run_genome', side_effect=result):
                evaluator([(a.key, a), (b.key, b)], cfg)
                evaluator([(a.key, a), (child.key, child)], cfg)
            self.assertEqual(random.getstate(), state)
            rows = json.loads((Path(tmp) / 'evaluations.json').read_text())
            self.assertEqual([r['origin'] for r in rows], ['initial', 'initial', 'retained', 'offspring'])
            self.assertEqual(rows[-1]['parent_ids'], [a.key, b.key])
            final = evaluator.generations[-1]
            self.assertEqual(final['retained_count'], 1)
            self.assertEqual(final['retained_success_rate'], 0.)
            self.assertEqual(final['offspring_count'], 1)
            self.assertEqual(final['offspring_success_rate'], 1.)
            self.assertIsNone(final['initial_success_rate'])
