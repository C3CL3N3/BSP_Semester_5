# Replay camera and track appearance

The close replay view uses a Formula-style car, continuous red-and-white kerbs, world-anchored asphalt texture and a minimap. The kerb slabs follow bends, alternate across the start/finish seam, and have a light inner bevel, small joints and a dark outer edge. Their geometry is cached so the display only draws slabs near the camera.

The kerbs are decorative, outside the existing road edge. They do not make extra space legally driveable in the simulator. The collision footprint, road geometry, fitness and recordings are unchanged.

## Acceleration and braking camera

The camera moves slightly farther away under acceleration and closer under braking. It uses the change in recorded speed over the preceding 0.25 simulated seconds. This works with old recordings too and does not mistake the old champion's near-constant throttle for constant acceleration.

There is a small speed-based background adjustment, plus an acceleration/braking response. Combined, the camera span is bounded between 6% narrower and 7.5% wider than the selected base width. Positive acceleration targets a wider view; deceleration targets a closer view. The response eases outward over roughly 0.55 s and inward over roughly 0.28 s of display time. Those are smoothing time constants, not a fixed-duration animation.

The measured acceleration uses simulation time, so changing playback speed does not multiply the underlying acceleration signal. Camera easing uses display time. Seeking, restarting or changing views resets the camera; pausing freezes its easing. A small change is intentional so the camera does not pump around every control correction.

Press V to toggle the camera response and kerb blur together, or start with `--plain-camera`. The kerbs and road texture remain in the plain view. +/- or the mouse wheel changes the base camera width. F switches to overview.

## Blur

Only the kerbs receive a subtle directional blur, increasing with actual speed and capped at 36 pixels. Their sharp cores remain visible. The car, road outline, minimap and HUD stay sharp. Blur is off when paused, at the terminal replay frame and in overview/static exports. There are no floating speed lines or camera shake.

## What I checked in game references

EA's official F1 camera documentation exposes field of view and camera movement as separate settings. Epic's camera example shows blending FOV and camera distance over time, with different transition times in each direction. I used those ideas as a reference for a small, damped top-down camera response. The numerical values and the acceleration signal above are choices for this prototype, not a reproduction of a commercial game's implementation.

- [EA F1 camera customisation](https://www.ea.com/able/resources/f1-2021/steam/camera)
- [Epic's camera zoom example](https://dev.epicgames.com/documentation/unreal-engine/quick-start-guide-to-player-controlled-cameras-in-unreal-engine-cpp)

The procedural effects do not consume the evolution random generator. For quantitative analysis, use the recorded metrics and CSVs; visual camera zoom is not a measurement of driving performance.
