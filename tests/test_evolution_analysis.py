"""Small cases for ancestry, selection and effective-network interpretation."""
import unittest

import neat

from analysis.main_study.evolution_data import classify, eligible_parents, rate, topology
from analysis.main_study.population_data import Audit
from environment import ROOT
from train import load_neat_config


class EvolutionAnalysisTests(unittest.TestCase):
    def test_origins_use_previous_generation_not_creation_parent_ids(self):
        old = {7: {'genome_id': 7}}
        rows = [{'genome_id': 7, 'parent_ids': [1, 2], 'origin': 'retained'},
                {'genome_id': 20, 'parent_ids': [7, 7], 'origin': 'offspring'}]
        audit = Audit()
        result = classify(rows, old, audit)
        self.assertEqual(len(result['retained']), 1)
        self.assertEqual(len(result['offspring']), 1)
        self.assertFalse(audit.failed)
        rows[0]['origin'] = 'offspring'
        classify(rows, old, audit)
        self.assertEqual(audit.failed['origin_identity'], 1)

    def test_parent_pool_is_species_local_with_minimum_and_tie_break(self):
        rows = [{'genome_id': i, 'fitness': float(i), 'species_id': 1} for i in range(10)]
        rows += [{'genome_id': 100, 'fitness': 1, 'species_id': 2},
                 {'genome_id': 101, 'fitness': 1, 'species_id': 2},
                 {'genome_id': 200, 'fitness': 0, 'species_id': 3}]
        pool = eligible_parents(rows)
        self.assertEqual([r['genome_id'] for r in pool[1]], [9, 8])
        self.assertEqual([r['genome_id'] for r in pool[2]], [101, 100])
        self.assertEqual([r['genome_id'] for r in pool[3]], [200])

    def test_empty_parent_category_is_missing_not_zero_success(self):
        self.assertIsNone(rate([]))
        self.assertEqual(rate([{'completed': False}, {'completed': True}]), .5)

    def test_pace_summary_keeps_failed_seed_in_success_denominator(self):
        from analysis.main_study.evolution_reports import summarise, paired
        data = dict(runs=[], champions=[])
        for track, condition in [('spielberg', 'full'), ('monza', 'full'), ('budapest', 'full'),
                                 ('spielberg', 'fixed'), ('spielberg', 'conservative')]:
            for seed in range(42, 47):
                lap = None if condition == 'conservative' and seed == 46 else float(10 * (seed - 41))
                common = dict(track=track, condition=condition, seed=seed)
                data['champions'].append(dict(**common, completed=lap is not None, mean_lap_s=lap))
                data['runs'].append(dict(**common, final_success=.2, last20_success=.2,
                                         last20_offspring_success=.1, last20_retained_count=2,
                                         final_progress=.3, hours=1, champion_lap_s=lap))
        summary = next(r for r in summarise(data) if r['condition'] == 'conservative')
        self.assertEqual(summary['successful_champions'], 4)
        self.assertEqual(summary['seeds'], 5)
        self.assertEqual(summary['lap_median_s'], 25.)
        comparison = next(r for r in paired(data) if r['seed'] == 46 and r['comparison'] == 'conservative')
        self.assertIsNone(comparison['compared_lap_s'])
        self.assertIsNone(comparison['lap_delta_s'])

    def test_network_builder_excludes_unused_genes_and_keeps_bias_output(self):
        cfg = load_neat_config(ROOT / 'neat.cfg')
        genome = neat.DefaultGenome(1)
        for key in (0, 1, 2, 3, 4):
            node = neat.genes.DefaultNodeGene(key)
            node.bias, node.response, node.activation, node.aggregation = .1, 1., 'sigmoid', 'sum'
            genome.nodes[key] = node
        for innovation, (a, b) in enumerate(((-1, 3), (3, 0), (-3, 2), (-2, 4))):
            conn = neat.genes.DefaultConnectionGene((a, b), innovation=innovation)
            conn.weight, conn.enabled = 1., True
            genome.connections[(a, b)] = conn
        sizes, graph = topology(genome, cfg)
        self.assertEqual(sizes['stored_hidden'], 2)
        self.assertEqual(sizes['effective_hidden'], 1)
        self.assertEqual(sizes['enabled_connections'], 4)
        self.assertEqual(sizes['effective_edges'], 3)
        self.assertEqual(sizes['used_inputs'], 2)
        self.assertEqual(sizes['depth'], 2)
        self.assertEqual(sizes['bias_only_nodes'], 1)
        self.assertEqual(sizes['sensor_connected_outputs'], ['steering', 'brake'])
        self.assertNotIn(4, graph['nodes'])
        # Structural presence is retained even when its weight is zero.
        genome.connections[(-1, 3)].weight = 0
        sizes, _ = topology(genome, cfg)
        self.assertEqual(sizes['effective_edges'], 3)
        self.assertEqual(sizes['used_inputs'], 2)


if __name__ == '__main__':
    unittest.main()
