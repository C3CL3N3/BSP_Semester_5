"""Small hand-checkable cases for denominators and reward reconciliation."""
from copy import deepcopy
import unittest

from analysis.main_study.population_data import Audit, aggregate, check_member, describe


def member(laps, progress, fitness):
    return {'fitness': fitness, 'progress_fraction': progress, 'hidden_nodes': 0,
            'enabled_connections': 48, 'total_connections': 48,
            'laps_completed': laps, 'completed': laps == 3,
            'time_bonus': 0., 'speed_bonus': 0., 'overlap_penalty': .01,
            'mean_lap_time': 100. if laps else None, 'lap_times': [100.] * laps,
            'termination_reason': 'completed' if laps == 3 else 'off_track'}


class PopulationAnalysisTests(unittest.TestCase):
    def test_population_milestones_and_conditional_lap_time(self):
        rows = [member(0, 0, 0), member(1, .4, .4), member(2, .7, .7), member(3, 1, 3.5)]
        result = aggregate(rows)
        self.assertEqual(result['lap1_rate'], .75)
        self.assertEqual(result['lap2_rate'], .5)
        self.assertEqual(result['success_rate'], .25)
        self.assertEqual(result['completion_bonus_mean'], .5)
        self.assertEqual(result['successful_lap_median_s'], 100.)
        self.assertEqual(result['progress_median'], .55)
        self.assertEqual(result['overlap_contribution_mean'], -.01)
        self.assertEqual(result['reason_off_track_count'], 3)

    def test_failed_episodes_do_not_become_zero_second_laps(self):
        result = aggregate([member(0, 0, 0), member(2, .7, .7)])
        self.assertIsNone(result['successful_lap_median_s'])
        self.assertIsNone(describe([])['mean'])
        self.assertEqual(describe([4])['q1'], 4)

    def test_reward_corruption_is_detected(self):
        config = {'seed': 42, 'fitness': {'time_bonus_weight': 2., 'reference_lap_time_s': 150.,
                  'speed_bonus_weight': .25, 'overlap_penalty_weight': .05}, 'simulation': {'physics_dt_s': .01}}
        m = member(3, 1, 4.29)
        m.update(target_laps=3, seed=42, time_bonus=1.2, speed_bonus=.1,
                 total_time=300., elapsed_time=300., lap_time=100., physics_steps=30000)
        audit = Audit()
        check_member(m, config, audit, 'hand-calculated success')
        self.assertFalse(audit.failed)
        bad = deepcopy(m); bad['fitness'] += 1
        check_member(bad, config, audit, 'corrupted fitness')
        self.assertEqual(dict(audit.failed), {'fitness_accounting': 1})
