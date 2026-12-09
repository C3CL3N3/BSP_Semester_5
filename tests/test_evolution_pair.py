"""Shared-budget comparisons must not silently favour a longer run."""
import unittest
from analysis.evolution.run_pair import shared_budget


class EvolutionPairTests(unittest.TestCase):
    def test_partial_generation_does_not_enter_shared_endpoint(self):
        a = [{'generation': 0, 'evaluated': 50, 'complete': True},
             {'generation': 1, 'evaluated': 50, 'complete': True}]
        b = [{'generation': 0, 'evaluated': 50, 'complete': True},
             {'generation': 1, 'evaluated': 17, 'complete': False}]
        budget, endpoints = shared_budget([a, b])
        self.assertEqual(budget, 50)
        self.assertEqual([r['generation'] for r in endpoints], [0, 0])

    def test_no_shared_complete_population(self):
        self.assertEqual(shared_budget([[{'evaluated': 1, 'complete': False}], []]), (0, [None, None]))
