"""Load conservation, wheel slip, combined grip and numerical behaviour."""

from dataclasses import replace
import math
import unittest

from physics import VehicleConfig, VehicleState, Action, advance, tyre_forces
from physics.slip_dynamics import axle_loads


class SlipDynamicsTests(unittest.TestCase):
    def setUp(self):
        self.cfg = VehicleConfig(model='dynamic_slip', max_speed_m_s=80.)

    def rolling(self, speed=20.):
        return VehicleState(speed=speed, front_wheel_speed_rad_s=speed/self.cfg.wheel_radius_m,
                            rear_wheel_speed_rad_s=speed/self.cfg.wheel_radius_m)

    def test_load_conservation_and_transfer_sign(self):
        static = axle_loads(20., 0., self.cfg)
        accel = axle_loads(20., 4., self.cfg)
        braking = axle_loads(20., -8., self.cfg)
        self.assertLess(accel[0], static[0])
        self.assertGreater(braking[0], static[0])
        for loads in (static, accel, braking, axle_loads(0., 1000., self.cfg)):
            self.assertAlmostEqual(sum(loads), self.cfg.mass_kg*self.cfg.gravity_m_s2)
            self.assertTrue(all(v >= 0 for v in loads))
        self.assertEqual(axle_loads(20, 8, replace(self.cfg,cg_height_m=0)),static)

    def test_slip_sign_and_combined_capacity(self):
        rolling = self.rolling()
        self.assertAlmostEqual(tyre_forces(rolling,Action(0,0,0),self.cfg).rear_longitudinal_slip,0)
        spin = replace(rolling,rear_wheel_speed_rad_s=100.,steering_angle=.2)
        lock = replace(rolling,rear_wheel_speed_rad_s=0.)
        self.assertGreater(tyre_forces(spin,Action(0,1,0),self.cfg).rear_longitudinal_slip,0)
        self.assertLess(tyre_forces(lock,Action(0,0,1),self.cfg).rear_longitudinal_slip,0)
        for state in (spin,lock):
            forces=tyre_forces(state,Action(1,1,.5),self.cfg)
            for axle in ('front','rear'):
                fx=getattr(forces,axle+'_longitudinal_force');fy=getattr(forces,axle+'_lateral_force')
                self.assertLessEqual(math.hypot(fx,fy),self.cfg.friction_coefficient*getattr(forces,axle+'_normal_load')+1e-8)

    def test_rest_coast_launch_brake_and_determinism(self):
        stopped=advance(VehicleState(),Action(1,0,1),self.cfg,.01)
        self.assertAlmostEqual(stopped.steering_angle,.008)
        self.assertEqual(stopped.speed,0.)
        self.assertEqual(stopped.x,0.)
        self.assertEqual(stopped.y,0.)
        coast=advance(self.rolling(),Action(0,0,0),self.cfg,.01)
        self.assertAlmostEqual(coast.speed,20.)
        def roll(action,start,config,seconds):
            for _ in range(round(seconds/.01)): start=advance(start,action,config,.01)
            return start
        launch=roll(Action(0,1,0),VehicleState(),self.cfg,2.)
        self.assertGreater(launch.speed,5.)
        self.assertGreater(launch.rear_wheel_speed_rad_s*self.cfg.wheel_radius_m,launch.speed)
        brake=roll(Action(0,0,1),self.rolling(),self.cfg,1.)
        self.assertLess(brake.speed,15.)
        self.assertGreater(brake.speed,0.)
        self.assertLess(brake.longitudinal_accel_m_s2,0.)
        a=roll(Action(.2,.5,0),self.rolling(),self.cfg,1.)
        b=roll(Action(.2,.5,0),self.rolling(),self.cfg,1.)
        self.assertEqual(a,b)
        fine=roll(Action(.2,.5,0),self.rolling(),replace(self.cfg,integration_dt_s=.0005),1.)
        self.assertLess(math.hypot(a.x-fine.x,a.y-fine.y),.15)
        self.assertLess(abs(a.speed-fine.speed),.15)

    def test_zero_actions_do_not_add_energy(self):
        state=self.rolling()
        start=state.speed
        for _ in range(100): state=advance(state,Action(0,0,0),self.cfg,.01)
        self.assertLessEqual(state.speed,start+1e-8)

    def test_new_settings_validated(self):
        for params in ({'cg_height_m':-1},{'wheel_radius_m':0},{'front_drive_fraction':1.1},
                       {'axle_wheel_inertia_kg_m2':0},{'front_brake_fraction':-1}):
            with self.subTest(params=params),self.assertRaises(ValueError):replace(self.cfg,**params)
