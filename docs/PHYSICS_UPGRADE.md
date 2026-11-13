# Physics and speed objective update

13 November 2026. Codex assisted with this implementation and its checks. These are prototype models and demonstration parameters, not a calibrated vehicle.

## Choice of physics approach

Pymunk is a general 2D rigid-body/contact engine. It would be useful for interacting bodies and collision response. It does not provide a vehicle tyre/drivetrain model automatically, so moving to it would not remove the modelling work. This simulator currently terminates when a footprint leaves the road rather than simulating wall impacts. I kept that architecture and added a separate planar vehicle model.

CommonRoad is a more relevant option for a later comparison with established vehicle models. Its vehicle interfaces include a single-track drift state with front/rear wheel angular speed. Adopting such a model would still require parameter selection, validation and integration with this environment.

Sources:

- Pymunk documentation: https://www.pymunk.org/en/latest/
- CommonRoad vehicle-state documentation: https://cps.pages.gitlab.lrz.de/commonroad/commonroad-io/api/scenario.html

## New model: dynamic_slip

The root `config.json` and Monza config now select `vehicle.model: "dynamic_slip"`. `kinematic` and the previous `dynamic` equations remain available. Old saved configs continue to select their saved model and observation scales. New defaults are not applied to old config dictionaries by loading a saved run. `configs/oval.json` remains the historical regression fixture.

The new state adds front/rear axle wheel angular speeds and the previous substep's longitudinal force acceleration. Existing pose, body lateral velocity and yaw rate remain.

### Front/rear longitudinal load transfer

```text
transfer = mass * longitudinal_acceleration * cg_height / wheelbase
Fz_front = static_front_load + front_downforce - transfer
Fz_rear = total_normal_load - Fz_front
```

Acceleration unloads the front; braking loads it. The estimate uses the preceding substep's body-axis force acceleration, including drag, rather than the throttle request. Loads are clamped nonnegative while conserving total gravity-plus-aero load. This is quasi-static longitudinal transfer, not pitch/suspension integration. There is no left/right lateral load transfer in this single-track model.

### Wheel rotation and longitudinal slip

Each axle has one equivalent rotating wheel, radius and axle wheel inertia. Drive and brake torque act on it; the longitudinal tyre force produces an opposing torque. Rear drive and a 60% front brake bias are the current defaults.

```text
kappa = (wheel_radius * wheel_angular_speed - wheel_forward_speed)
        / max(abs(wheel_forward_speed), abs(wheel_radius * wheel_angular_speed), low_speed_scale)
```

Positive slip means wheelspin; negative slip means a wheel rotating slower than its rolling speed. At reset, a nonzero initial vehicle speed initialises rolling wheel speeds. Braking cannot reverse the wheels or launch a stationary car.

A regularised linear slip force is coupled semi-implicitly to wheel rotation, then combined with the lateral force and projected onto the axle friction circle. Both force components are scaled together when grip is exceeded. This differs from the previous dynamic model, which gave lateral force priority. The update is a numerical approximation to a combined-slip law, not a Pacejka tyre model or a fully implicit coupled tyre solver.

The front axle velocities are resolved in the steered wheel frame before force evaluation. Axle forces are rotated back into body coordinates for longitudinal, lateral and yaw integration. Steering limits, aerodynamic drag/downforce and the hard speed cap remain.

| New parameter | Default |
| --- | ---: |
| CG height | 0.30 m |
| Wheel radius | 0.33 m |
| Wheel inertia per equivalent axle | 4.0 kg m² |
| Longitudinal stiffness per axle | 60,000 N per unit slip |
| Front drive fraction | 0 |
| Front brake fraction | 0.60 |

There is no engine torque curve, gears, ABS, traction control, roll, tyre temperature or wear. Nonnegative body-forward speed and the hard total-speed cap remain simplifying constraints. Do not treat a faster result as proof of better physical accuracy.

## Speed objective, without a steering change

No steering penalty, steering-rate change or new observation channels were introduced. The input count/order stays 16. The longitudinal speed normalisation was changed from 30 to 80 m/s for new training so future speeds above 30 remain distinguishable. Old champions must keep their saved scale.

The new root reward settings are:

| Setting | Previous | New |
| --- | ---: | ---: |
| Time bonus weight | 1 | 2 |
| Reference lap time | 45 s | 150 s |
| Speed bonus weight | 0.5 | 0.25 |
| Speed reference | 50 m/s | 40 m/s |
| Throttle/brake overlap penalty weight | 0 | 0.05 |

The time reference is now nearer the observed lap-time scale. The objective puts more emphasis on finishing faster and less on the auxiliary progress-weighted speed term. These values are experimental choices, not established optimal weights.

```text
fitness = progress_fraction + 2 * completed + time_bonus + speed_bonus - overlap_penalty
time_bonus = 2 * 150 / (150 + mean_lap_time) if completed, otherwise 0
speed_bonus = 0.25 / target_distance
              * sum(new_progress * clip(forward_path_speed / 40, 0, 1))
overlap_penalty = 0.05 / target_distance * sum(new_progress * throttle * brake)
```

The penalty is at most 0.05 over the target distance. It is progress-weighted, so waiting does not accumulate it and revisiting credited sections does not charge it again. It does not penalise braking on its own. Completion still dominates incomplete fitness: incomplete scores stay below 1.25, while completion contributes 3 before bonuses and at most 0.05 penalty.

`overlap_penalty` appears in metrics only when its configured weight is nonzero. Old configs without that key retain their previous metric schema and objective. The analysis exports existing metric columns automatically.

Faster driving is a hypothesis to test with several seeds and equal budgets. Physics and reward both changed in the root config, so their individual effects need separate conditions. The previous model and saved settings remain available for that comparison. Existing recordings and fitness values must not be pooled with these new settings.

## F1TENTH track files

The upstream repository supplies occupancy maps (PNG/YAML), four-column centerlines and seven-column racelines. This project can convert the centerline CSVs. PNG/YAML maps are not directly supported, and racelines must not be interpreted as road centrelines.

Source: https://github.com/f1tenth/f1tenth_racetracks

```sh
python tools/import_f1tenth.py /path/to/Monza_centerline.csv tracks/f1tenth-monza.json --scale 10
```

Input columns are `x_m,y_m,w_tr_right_m,w_tr_left_m`. Upstream describes 1:10 coordinates and a fixed 2.20 m width. A scale of 10 therefore converts the supplied dimensions to a 22 m road; it does not restore measured full-size widths. Use an explicit approximation if wanted:

```sh
python tools/import_f1tenth.py /path/to/Monza_centerline.csv tracks/f1tenth-monza-12m.json --scale 10 --width 12
```

The current road model is symmetric and constant width. Variable/asymmetric input widths are rejected unless `--width` explicitly replaces them. The importer checks finite values, closure gaps, self-intersection and buffered-road topology before writing. Existing output files are never overwritten. Source filename, SHA-256 hash, scale and width-override information are stored in the JSON.

Select the imported file in a separate experiment config under `track.path`; conversion does not activate it. Check the preview and a physically driven baseline before training. Track names, widths, lengths and orientation can differ from other assets with the same circuit name.

The public Monza CSV was downloaded to a temporary file and converted successfully: about 4460.84 m long and 22 m wide after 10× scaling. This differs from the existing approximately 5760.15 m Monza asset. No upstream data file is committed by this change. The upstream repository displays a GPL-3.0 license and requests citation of Betz et al., “Autonomous Vehicles on the Edge: A Survey on Autonomous Vehicle Racing” (2022). Keep the upstream attribution/license with derived assets if sharing them; the importer records their origin rather than assigning them a different license.

## Verification

The new technical-track baseline completed three laps using the new physics and root reward settings: total 763.69 simulated seconds. This checks driveability at the conservative target speed, not high-speed handling or improved training performance.

Tests cover load conservation and acceleration/braking transfer signs, positive/negative slip, combined-force bounds, stationary braking, launch/coasting/braking behaviour, determinism, timestep refinement, reward isolation, penalty bounds/reset and importer format/scaling/rejection behaviour. The existing physics, training, analysis and replay tests remain in the suite.

A new long evolutionary run has not been performed. Steering oscillations may remain; no claim of faster or smoother learned driving follows from these implementation checks alone.

Validation result: all 84 automated tests passed. A two-generation/four-genome smoke run exercised the new model, reward, population recording, champion snapshots and reload verification. Its short episodes do not test learning success. Reloading the final champion from the previous 500-generation run still reproduced its saved terminal metrics exactly.
