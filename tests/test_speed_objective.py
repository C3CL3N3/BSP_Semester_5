"""Reward changes must keep completion priority and not reward repeated distance."""

import unittest
from unittest.mock import patch

from environment import Environment, ROOT, load_config
from physics import Action, advance


class SpeedObjectiveTests(unittest.TestCase):
    def environment(self):
        config=load_config(ROOT/'configs/oval.json')
        config['vehicle']['model']='kinematic'
        config['fitness']['overlap_penalty_weight']=.05
        env=Environment(config);env.reset();env.state.speed=10
        return env

    def test_overlap_cost_at_equal_progress_and_reset(self):
        clean,overlap=self.environment(),self.environment()
        # Hold motion identical to isolate the reward from the different force requests.
        def coast(state,action,cfg,dt):return advance(state,Action(0,0,0),cfg,dt)
        with patch('environment.advance',side_effect=coast):
            for _ in range(10):
                clean.step(Action(0,1,0));overlap.step(Action(0,1,.5))
        a,b=clean.metrics(),overlap.metrics()
        self.assertEqual(a['progress_fraction'],b['progress_fraction'])
        self.assertAlmostEqual(b['overlap_penalty'],.05*.5*b['progress_fraction'])
        self.assertAlmostEqual(a['fitness']-b['fitness'],b['overlap_penalty'])
        self.assertLessEqual(b['overlap_penalty'],.05)
        overlap.reset();self.assertEqual(overlap.metrics()['overlap_penalty'],0)

    def test_penalty_cannot_be_farmed_or_repeated(self):
        import math
        env=self.environment()
        def coast(state,action,cfg,dt):return advance(state,Action(0,0,0),cfg,dt)
        with patch('environment.advance',side_effect=coast):
            for _ in range(10):env.step(Action(0,1,.5))
            cost=env.metrics()['overlap_penalty']
            for heading in (math.pi,0):
                env.state.heading=heading
                for _ in range(10):env.step(Action(0,1,.5))
        self.assertAlmostEqual(env.metrics()['overlap_penalty'],cost)

    def test_default_keeps_old_metric_schema_and_invalid_weight_rejected(self):
        config=load_config(ROOT/'configs/oval.json')
        env=Environment(config);env.reset()
        self.assertNotIn('overlap_penalty',env.metrics())
        for value in [-.1,.3,float('nan'),True]:
            config['fitness']['overlap_penalty_weight']=value
            with self.assertRaises(ValueError):Environment(config)

    def test_initial_wheels_are_rolling(self):
        config=load_config();config['vehicle']['initial_speed_m_s']=10
        env=Environment(config);env.reset()
        self.assertAlmostEqual(env.state.front_wheel_speed_rad_s*env.vehicle_config.wheel_radius_m,10)
