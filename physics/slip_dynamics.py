"""Planar bicycle with axle wheel rotation and quasi-static longitudinal load transfer.

The slip law is regularised linear with a shared force circle. A semi-implicit
wheel/longitudinal-force update avoids an unstable explicit tyre spring at rest.
Axle parameters are demonstration assumptions, not fitted tyre measurements.
"""

import math

from .vehicle import (VehicleState, TyreForces, aerodynamic_forces, body_velocities,
                     wrap_to_pi, _clip, _validate_state)


def axle_loads(speed, acceleration, cfg):
    _, down = aerodynamic_forces(speed, cfg)
    total = cfg.mass_kg * cfg.gravity_m_s2 + down
    transfer = cfg.mass_kg * acceleration * cfg.cg_height_m / cfg.wheelbase_m
    front = _clip(cfg.mass_kg * cfg.gravity_m_s2 * cfg.lr_m / cfg.wheelbase_m
                  + down * cfg.front_downforce_fraction - transfer, 0., total)
    return front, total-front


def axle_force(u, lateral, omega, steering, load, drive_torque, brake_torque, stiffness, cfg, h):
    radius, inertia = cfg.wheel_radius_m, cfg.axle_wheel_inertia_kg_m2
    denominator = max(abs(u), abs(radius*omega), cfg.low_speed_regularization_m_s)
    slip = (radius*omega-u) / denominator
    angle = steering - math.atan2(lateral, max(u, cfg.low_speed_regularization_m_s))
    ramp = min(1., math.hypot(u, lateral) / cfg.low_speed_regularization_m_s)
    # Brake torque cannot reverse a wheel or launch a stationary car.
    free_omega = max(0., omega + h*(drive_torque-brake_torque)/inertia)
    # Linear slip force coupled implicitly to wheel deceleration by tyre force.
    fx = cfg.longitudinal_stiffness_n * (radius*free_omega-u) / (
        denominator + h*cfg.longitudinal_stiffness_n*radius*radius/inertia)
    fy = stiffness * angle * ramp
    norm = math.hypot(fx, fy)
    capacity = cfg.friction_coefficient * load
    if norm > capacity:
        scale = capacity / norm
        fx, fy = fx*scale, fy*scale
    next_omega = max(0., free_omega-h*radius*fx/inertia)
    return fx, fy, angle, slip, next_omega


def slip_forces(state, action, cfg, h=None):
    h = cfg.integration_dt_s if h is None else h
    vx, vy, yaw = body_velocities(state, cfg)
    front_load, rear_load = axle_loads(state.speed, state.longitudinal_accel_m_s2, cfg)
    delta = state.steering_angle
    cosine, sine = math.cos(delta), math.sin(delta)
    front_lateral = vy + cfg.lf_m*yaw
    u_front = vx*cosine + front_lateral*sine
    # Resolve both front velocities in the steered wheel frame.
    drive = cfg.mass_kg*cfg.max_acceleration_m_s2*action.throttle*(1-action.brake)*cfg.wheel_radius_m
    brake = cfg.mass_kg*cfg.max_braking_m_s2*action.brake*cfg.wheel_radius_m
    f = axle_force(u_front, -vx*sine + front_lateral*cosine, state.front_wheel_speed_rad_s, 0.,
                   front_load, drive*cfg.front_drive_fraction, brake*cfg.front_brake_fraction,
                   cfg.front_cornering_stiffness_n_rad, cfg, h)
    r = axle_force(vx, vy-cfg.lr_m*yaw, state.rear_wheel_speed_rad_s, 0.,
                   rear_load, drive*(1-cfg.front_drive_fraction), brake*(1-cfg.front_brake_fraction),
                   cfg.rear_cornering_stiffness_n_rad, cfg, h)
    forces = TyreForces(f[2], r[2], front_load, rear_load, f[1], r[1], f[0], r[0], f[3], r[3])
    return forces, f[4], r[4]


def advance_slip(state, action, cfg, dt):
    steps = math.ceil(dt/cfg.integration_dt_s)
    h = dt/steps
    vx, vy, yaw = body_velocities(state, cfg)
    current = VehicleState(**vars(state))
    for _ in range(steps):
        target = action.steering*cfg.max_steering_rad
        current.steering_angle += _clip(target-current.steering_angle,
                                       -cfg.max_steering_rate_rad_s*h, cfg.max_steering_rate_rad_s*h)
        forces, wf, wr = slip_forces(current, action, cfg, h)
        cosine, sine = math.cos(current.steering_angle), math.sin(current.steering_angle)
        fx_front = forces.front_longitudinal_force*cosine - forces.front_lateral_force*sine
        fy_front = forces.front_longitudinal_force*sine + forces.front_lateral_force*cosine
        speed = math.hypot(vx, vy)
        drag, _ = aerodynamic_forces(speed, cfg)
        drag_x, drag_y = (drag*vx/speed, drag*vy/speed) if speed else (0., 0.)
        ax = (fx_front+forces.rear_longitudinal_force-drag_x)/cfg.mass_kg
        ay = (fy_front+forces.rear_lateral_force-drag_y)/cfg.mass_kg
        vx, vy = max(0., vx+h*(ax+yaw*vy)), vy+h*(ay-yaw*vx)
        yaw += h*(cfg.lf_m*fy_front-cfg.lr_m*forces.rear_lateral_force)/cfg.yaw_inertia_kg_m2
        speed = math.hypot(vx, vy)
        if speed > cfg.max_speed_m_s:
            scale = cfg.max_speed_m_s/speed
            vx, vy = vx*scale, vy*scale
        current.x += h*(vx*math.cos(current.heading)-vy*math.sin(current.heading))
        current.y += h*(vx*math.sin(current.heading)+vy*math.cos(current.heading))
        current.heading = wrap_to_pi(current.heading+h*yaw)
        current.speed = min(math.hypot(vx, vy), cfg.max_speed_m_s)
        current.lateral_speed, current.yaw_rate = vy, yaw
        current.front_wheel_speed_rad_s, current.rear_wheel_speed_rad_s = wf, wr
        current.longitudinal_accel_m_s2 = ax
    _validate_state(current, cfg)
    return current
