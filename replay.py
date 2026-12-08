"""Pygame replay of saved baseline/champion episodes; no physics or training.

Smooth follow camera by default. F switches view, +/- or wheel zooms.
Space pauses, arrows seek five seconds, R restarts, Escape exits.
Use --export for a static PNG, or --headless for a display-free smoke check.
"""

import argparse
from bisect import bisect_right
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path

from shapely.geometry import box

from track import Track
from physics import VehicleConfig, VehicleState, footprint_corners, wrap_to_pi
from replay_effects import formula_car, speed_display, roadside_markers, road_texture, build_kerbs


def speed_color(speed, scale):
    """Light yellow at zero to dark blue at the configured display speed."""
    amount = max(0.0, min(speed / scale, 1.0))
    slow, fast = (255, 241, 172), (12, 40, 90)
    return tuple(round(a + amount * (b - a)) for a, b in zip(slow, fast))


@dataclass
class Replay:
    driver: str
    config: dict
    metrics: dict
    trajectory: list

    @property
    def duration(self):
        return self.trajectory[-1]["elapsed_time"]

    def sample(self, elapsed):
        """Interpolate recorded positions/times, taking the short angular arc."""
        elapsed = max(0.0, min(elapsed, self.duration))
        index = max(0, bisect_right(self.times, elapsed) - 1)
        a = self.trajectory[index]
        if index == len(self.trajectory) - 1 or elapsed == a["elapsed_time"]:
            return dict(a)
        b = self.trajectory[index + 1]
        fraction = (elapsed - a["elapsed_time"]) / (b["elapsed_time"] - a["elapsed_time"])
        result = dict(a)
        for key in ("x", "y", "speed", "steering_angle", "maximum_validated_progress"):
            result[key] = a[key] + fraction * (b[key] - a[key])
        for key in ("lateral_speed", "yaw_rate", "front_wheel_speed_rad_s", "rear_wheel_speed_rad_s", "longitudinal_accel_m_s2"):
            if key in a and key in b:
                result[key] = a[key] + fraction * (b[key] - a[key])
        result["heading"] = wrap_to_pi(a["heading"] + fraction * wrap_to_pi(b["heading"] - a["heading"]))
        result["elapsed_time"] = elapsed
        return result

    def acceleration(self, elapsed, window=.25):
        """Observed speed change over simulated time; independent of playback rate."""
        end=max(0.,min(elapsed,self.duration))
        start=max(0.,end-window)
        if end-start<1e-9:
            return 0.
        return (self.sample(end)["speed"]-self.sample(start)["speed"])/(end-start)

    def __post_init__(self):
        self.times = [row["elapsed_time"] for row in self.trajectory]


def load_replay(source) -> Replay:
    """Load baseline JSON, champion episode JSON, or a training run directory."""
    source = Path(source)
    if source.is_dir():
        source = source / "champion_episode.json"
    with source.open(encoding="utf-8") as handle:
        data = json.load(handle)
    config = data.get("config")
    if config is None:
        with (source.parent / "config.json").open(encoding="utf-8") as handle:
            config = json.load(handle)
    vehicle = VehicleConfig(**config["vehicle"])
    track = Track(config["track"])
    driver = data.get("driver")
    labels = {"rule_based_baseline": "Rule-based baseline", "neat": "NEAT champion"}
    if driver not in labels:
        raise ValueError("Expected a baseline or NEAT episode artifact.")
    trajectory = data.get("trajectory")
    if not isinstance(trajectory, list) or not trajectory:
        raise ValueError("Replay trajectory is empty or missing.")
    previous_time = -1.0
    for row in trajectory:
        for key in ("elapsed_time", "x", "y", "heading", "speed", "steering_angle", "maximum_validated_progress"):
            value = row.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"Invalid trajectory value: {key}")
        if row["elapsed_time"] < 0 or row["elapsed_time"] <= previous_time:
            raise ValueError("Trajectory timestamps must strictly increase from zero.")
        if not 0 <= row["speed"] <= vehicle.max_speed_m_s:
            raise ValueError("Replay speed outside vehicle limits.")
        if abs(row["steering_angle"]) > vehicle.max_steering_rad:
            raise ValueError("Replay steering outside vehicle limits.")
        if not 0 <= row["maximum_validated_progress"] <= track.length * config["simulation"].get("target_laps", 1):
            raise ValueError("Replay progress outside track length.")
        previous_time = row["elapsed_time"]
    if trajectory[0]["elapsed_time"] != 0:
        raise ValueError("Replay must include the initial pose at time zero.")
    metrics = data["metrics"]
    if not math.isclose(metrics["elapsed_time"], trajectory[-1]["elapsed_time"], abs_tol=1e-8):
        raise ValueError("Metrics and trajectory durations disagree.")
    label = labels[driver]
    if data.get('source_track') and data.get('target_track'):
        algorithm = 'Full NEAT' if data.get('algorithm') == 'full' else 'Fixed topology'
        label = (f'{algorithm}: {data["source_track"].title()} to {data["target_track"].title()}'
                 f' | seed {data["seed"]} | genome {data["genome_id"]}')
    return Replay(label, config, metrics, trajectory)


@dataclass
class FollowCamera:
    """World-up camera with frame-rate-independent position smoothing."""
    x: float | None = None
    y: float | None = None
    response_s: float = 0.20
    speed_zoom: float = 0.0

    def reset(self):
        self.x = self.y = None
        self.speed_zoom = 0.0

    def update(self, row, dt):
        # Blend a mild speed baseline with the measured acceleration/braking cue.
        acceleration = row.get("camera_acceleration",0.)
        base = .04 * max(0.,min(1.,(row["speed"]-5.)/45.))
        target_zoom = base + .035*max(0.,min(1.,acceleration/4.)) - .06*max(0.,min(1.,-acceleration/8.))
        target_zoom = max(-.06,min(.075,target_zoom))
        response = .28 if target_zoom < self.speed_zoom else .55
        self.speed_zoom += (target_zoom-self.speed_zoom) * -math.expm1(-max(0.,dt)/response)
        lookahead = min(18.0, 6.0 + row["speed"] * 0.35)
        tx = row["x"] + lookahead * math.cos(row["heading"])
        ty = row["y"] + lookahead * math.sin(row["heading"])
        if self.x is None:
            self.x, self.y = tx, ty
        else:
            blend = -math.expm1(-max(0.0, dt) / self.response_s)
            self.x += (tx - self.x) * blend
            self.y += (ty - self.y) * blend
        return self.x, self.y


class Renderer:
    def __init__(self, replay, size=(1100, 760), *, view="overview", camera_span_m=None, immersive=True):
        import pygame
        if view not in ("follow", "overview"):
            raise ValueError("View must be follow or overview.")
        self.immersive = immersive
        self.view = view
        self.camera = FollowCamera()
        self.camera_span_m = camera_span_m if camera_span_m is not None else replay.config.get("replay", {}).get("camera_span_m", 140.0)
        if isinstance(self.camera_span_m, bool) or not isinstance(self.camera_span_m, (int, float)) or not math.isfinite(self.camera_span_m) or not 40 <= self.camera_span_m <= 1000:
            raise ValueError("Camera span must be between 40 and 1000 metres.")
        self.pg = pygame
        pygame.font.init()
        self.replay = replay
        self.track = Track(replay.config["track"])
        self.vehicle = VehicleConfig(**replay.config["vehicle"])
        self.color_scale = replay.config.get("replay", {}).get("speed_color_max_m_s", 30.0)
        if not isinstance(self.color_scale, (int, float)) or not math.isfinite(self.color_scale) or self.color_scale <= 0:
            raise ValueError("speed_color_max_m_s must be finite and positive.")
        self.surface = pygame.Surface(size)
        self.font = pygame.font.Font(None, 27)
        self.small_font = pygame.font.Font(None, 22)
        self.speed_font = pygame.font.Font(None, 44)
        min_x, min_y, max_x, max_y = self.track.road.bounds
        self.scale = min((size[0] - 100) / (max_x - min_x), (size[1] - 290) / (max_y - min_y))
        self.cx, self.cy = (min_x + max_x) / 2, (min_y + max_y) / 2
        self.origin = (size[0] / 2, 160 + (size[1] - 250) / 2)
        self.overview_transform = (self.scale, self.cx, self.cy, self.origin)
        self.road_rings = [list(self.track.road.exterior.coords)] + [list(h.coords) for h in self.track.road.interiors]
        count = min(20000, max(500, math.ceil(self.track.length / 2)))
        self.kerb_cells = None
        self.path_points = [self.track.path_pose(i*self.track.length/count)[:2] for i in range(count+1)]
        self.base = pygame.Surface(size)
        self.paint_track(self.base)
        self.minimap_rect = pygame.Rect(size[0]-264, 172, 240, 180)
        self.minimap = pygame.Surface(self.minimap_rect.size)
        self.minimap.fill((21, 32, 41))
        self.map_scale = min(210/(max_x-min_x), 130/(max_y-min_y))
        self.map_center = ((min_x+max_x)/2, (min_y+max_y)/2)
        for i, ring in enumerate(self.road_rings):
            pygame.draw.polygon(self.minimap, (105, 121, 132) if i == 0 else (21, 32, 41),
                                [self.map_point(x,y) for x,y in ring])
        pygame.draw.lines(self.minimap, (145, 162, 172), False,
                          [self.map_point(x,y) for x,y in self.path_points], 1)
        self.minimap.blit(self.small_font.render("TRACK POSITION", True, (215, 225, 234)), (12, 8))
        start = self.track.start_state()
        pygame.draw.circle(self.minimap, (230, 235, 239), self.map_point(start.x,start.y), 3)

    def paint_track(self, surface, *, follow=False):
        pg = self.pg
        background = (28, 43, 39) if follow else (18, 27, 34)
        surface.fill(background)
        rings = self.road_rings
        if follow:
            # Clip in world coordinates first: rasterising an entire zoomed circuit
            # spends most of the frame processing geometry far outside the window.
            ox, oy = self.origin
            bounds = box(self.cx-(ox+12)/self.scale,
                         self.cy-(surface.get_height()-oy+12)/self.scale,
                         self.cx+(surface.get_width()-ox+12)/self.scale,
                         self.cy+(oy+12)/self.scale)
            geometry = self.track.road.intersection(bounds)
            polygons = list(geometry.geoms) if hasattr(geometry,"geoms") else [geometry]
            rings = []
            for polygon in polygons:
                if polygon.is_empty or polygon.geom_type != "Polygon":
                    continue
                outer = list(polygon.exterior.coords)
                holes = [list(h.coords) for h in polygon.interiors]
                pg.draw.polygon(surface, (65,75,83), [self.point(x,y) for x,y in outer])
                for hole in holes:
                    pg.draw.polygon(surface, background, [self.point(x,y) for x,y in hole])
                rings.extend([outer,*holes])
            for ring in rings:
                pg.draw.lines(surface, (193,202,205), True, [self.point(x,y) for x,y in ring], 2)
        else:
            for index, ring in enumerate(rings):
                pg.draw.polygon(surface, (65,75,83) if index == 0 else background,
                                [self.point(x,y) for x,y in ring])
        pg.draw.lines(surface, (100, 116, 125), False, [self.point(x,y) for x,y in self.path_points], 1)
        if not follow:
            for gate in self.track.checkpoints:
                pg.draw.line(surface, (88, 99, 105), *[self.point(x,y) for x,y in gate.coords], 1)
        pg.draw.line(surface, (240, 240, 240), *[self.point(x,y) for x,y in self.track.checkpoints[0].coords], 3)

    def map_point(self, x, y):
        return (round(120+(x-self.map_center[0])*self.map_scale),
                round(105-(y-self.map_center[1])*self.map_scale))

    def draw_minimap(self, row):
        pg = self.pg
        rect = self.minimap_rect
        self.surface.blit(self.minimap, rect)
        pg.draw.rect(self.surface, (93, 115, 130), rect, 1, border_radius=8)
        x, y = self.map_point(row["x"], row["y"])
        pos = (rect.x+x, rect.y+y)
        pg.draw.circle(self.surface, (12, 20, 26), pos, 7)
        pg.draw.circle(self.surface, (255, 196, 64), pos, 5)
        tip = (round(pos[0]+12*math.cos(row["heading"])), round(pos[1]-12*math.sin(row["heading"])))
        pg.draw.line(self.surface, (255, 218, 119), pos, tip, 2)

    def toggle_view(self):
        self.view = "overview" if self.view == "follow" else "follow"
        self.camera.reset()

    def zoom(self, factor):
        self.camera_span_m = max(40., min(1000., self.camera_span_m*factor))

    def point(self, x, y):
        return (round(self.origin[0] + (x - self.cx) * self.scale),
                round(self.origin[1] - (y - self.cy) * self.scale))

    def draw(self, elapsed, *, static=False, paused=False, playback_speed=1.0, live=False, camera_dt=1/60):
        pg = self.pg
        row = self.replay.sample(elapsed)
        following = self.view == "follow" and not static
        if following:
            row["camera_acceleration"] = self.replay.acceleration(elapsed)
            self.cx, self.cy = self.camera.update(row, 0. if paused else camera_dt)
            self.scale = self.surface.get_width()/(self.camera_span_m*(1+self.camera.speed_zoom if self.immersive else 1))
            self.origin = (self.surface.get_width()/2, 160+(self.surface.get_height()-250)/2)
            self.paint_track(self.surface, follow=True)
        else:
            self.scale, self.cx, self.cy, self.origin = self.overview_transform
            self.surface.blit(self.base, (0,0))
        end = bisect_right(self.replay.times, elapsed)
        start = max(0, bisect_right(self.replay.times, max(0., elapsed-8.))-1) if following else 0
        rows = list(self.replay.trajectory if static else self.replay.trajectory[start:end])
        if not static:
            rows.append(row)
        points = [self.point(r["x"], r["y"]) for r in rows]
        self.surface.set_clip((0,160,self.surface.get_width(),self.surface.get_height()-250))
        if following:
            if self.kerb_cells is None:
                self.kerb_cells = build_kerbs(self.track)
            road_texture(self)
            moving = not paused and ((live and self.replay.metrics.get("termination_reason") is None)
                                     or (not live and elapsed < self.replay.duration))
            roadside_markers(self,row,blur=self.immersive and moving)
        if len(points) >= 2:
            pg.draw.lines(self.surface, (225, 230, 233), False, points, 3)
            for index in range(1, len(points)):
                speed = (rows[index - 1]["speed"] + rows[index]["speed"]) / 2
                pg.draw.line(self.surface, speed_color(speed, self.color_scale),
                             points[index - 1], points[index], 1)
        state = VehicleState(**{key: row[key] for key in ("x", "y", "heading", "speed", "steering_angle")})
        if following:
            formula_car(self,state)
        else:
            corners = [self.point(x,y) for x,y in footprint_corners(state,self.vehicle)]
            pg.draw.polygon(self.surface,(255,190,70),corners)
            tip = self.point(state.x+self.vehicle.body_length_m/2*math.cos(state.heading),
                             state.y+self.vehicle.body_length_m/2*math.sin(state.heading))
            pg.draw.line(self.surface,(30,30,30),self.point(state.x,state.y),tip,2)
        self.surface.set_clip(None)
        pg.draw.rect(self.surface, (18,27,34), (0,0,self.surface.get_width(),160))
        pg.draw.rect(self.surface, (18,27,34), (0,self.surface.get_height()-90,self.surface.get_width(),90))
        if following:
            self.draw_minimap(row)
            speed_display(self,row)
        target_laps = self.replay.config["simulation"].get("target_laps", 1)
        target_distance = self.track.length * target_laps
        progress = row["maximum_validated_progress"] / target_distance
        laps = min(target_laps, int((row["maximum_validated_progress"] + 1e-8) / self.track.length))
        terminal = (self.replay.metrics["termination_reason"] is not None) if live else elapsed >= self.replay.duration
        status = self.replay.metrics["termination_reason"] if terminal or static else ("paused" if paused else "playing")
        if live:
            status = self.replay.metrics["termination_reason"] or ("paused" if paused else "driving")
        lines = [self.replay.driver + (" - live simulation" if live else (" — recorded trajectory" if static else " — recorded replay")),
                 f'Time {row["elapsed_time"]:.2f} / {self.replay.duration:.2f} s    Speed {row["speed"]:.2f} m/s ({row["speed"] * 3.6:.1f} km/h)',
                 f'Progress {progress:.1%} | Laps {laps}/{target_laps} | {row["maximum_validated_progress"]:.1f}/{target_distance:.1f} m | {status}',
                 f'{"Current" if live else "Final"} fitness {self.replay.metrics["fitness"]:.4f}    Completed: {self.replay.metrics["completed"]}']
        for i, text in enumerate(lines):
            self.surface.blit(self.font.render(text, True, (232, 239, 242)), (24, 15 + i * 29))
        extrema = [r["speed"] for r in self.replay.trajectory
                   if r["elapsed_time"] <= elapsed and r["maximum_validated_progress"] >= self.track.length]
        if extrema:
            low, high = min(extrema), max(extrema)
            if terminal:
                saved_low = self.replay.metrics.get("min_speed_after_first_lap_m_s")
                saved_high = self.replay.metrics.get("max_speed_after_first_lap_m_s")
                low = low if saved_low is None else saved_low
                high = high if saved_high is None else saved_high
            text = f"After lap 1 | Min {low:.2f} m/s | Max {high:.2f} m/s"
        else:
            text = "After lap 1 | Min / Max: waiting for first lap"
        self.surface.blit(self.small_font.render(text, True, (232, 239, 242)), (24, 133))
        legend_y = self.surface.get_height() - 68
        for index in range(180):
            pg.draw.line(self.surface, speed_color(index / 179 * self.color_scale, self.color_scale),
                         (24 + index, legend_y), (24 + index, legend_y + 12))
        legend = f"0 to {self.color_scale:g} m/s | darker = faster (colours saturate above scale)"
        self.surface.blit(self.small_font.render(legend, True, (232, 239, 242)), (218, legend_y - 1))
        model = self.replay.config["vehicle"].get("model", "kinematic")
        help_text = f"Saved samples; interpolated motion. Simplified {model} bicycle physics."
        if live:
            help_text = f"Live {model} | {playback_speed:g}x | F: view | V: blur/zoom | +/-: zoom | Space: pause | Esc: stop"
        elif not static:
            help_text = f"{self.view.title()} | {playback_speed:g}x | F: view | V: blur/zoom | +/-: zoom | Space: pause | arrows: seek | R: restart | Esc: quit"
        self.surface.blit(self.small_font.render(help_text, True, (186, 199, 205)), (24, self.surface.get_height() - 34))
        return self.surface


def export_plot(replay, output, *, width=None, height=None):
    """Render native-resolution geometry for zoomable PNGs (not upscaled pixels)."""
    import pygame
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    settings = replay.config.get("replay", {})
    width = settings.get("export_width_px", 4400) if width is None else width
    height = settings.get("export_height_px", 3040) if height is None else height
    for name, value, minimum in (("width", width, 640), ("height", height, 480)):
        if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= 8192:
            raise ValueError(f"Export {name} must be an integer between {minimum} and 8192.")
    renderer = Renderer(replay, size=(width, height))
    surface = renderer.draw(replay.duration, static=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(output))


def play(replay, *, speed=1.0, headless=False, frames=None, close_on_finish=False, view="follow", camera_span_m=None, immersive=True):
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError("Playback speed must be positive and finite.")
    if headless:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    import pygame
    pygame.display.init()
    try:
        renderer = Renderer(replay, size=(1280,840), view=view, camera_span_m=camera_span_m, immersive=immersive)
        screen = pygame.display.set_mode(renderer.surface.get_size())
        pygame.display.set_caption(replay.driver)
        clock = pygame.time.Clock()
        elapsed, paused, count = 0.0, False, 0
        while frames is None or count < frames:
            dt = clock.tick(60) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.MOUSEWHEEL:
                    renderer.zoom(0.85**max(-5,min(5,event.y)))
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return
                    if event.key == pygame.K_SPACE:
                        paused = not paused
                    if event.key == pygame.K_v:
                        renderer.immersive = not renderer.immersive
                    if event.key == pygame.K_f:
                        renderer.toggle_view()
                    if event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                        renderer.zoom(.85)
                    if event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                        renderer.zoom(1/.85)
                    if event.key in (pygame.K_r, pygame.K_LEFT, pygame.K_RIGHT):
                        renderer.camera.reset()
                    if event.key == pygame.K_r:
                        elapsed = 0.0
                    if event.key == pygame.K_LEFT:
                        elapsed = max(0.0, elapsed - 5)
                    if event.key == pygame.K_RIGHT:
                        elapsed = min(replay.duration, elapsed + 5)
            if not paused:
                elapsed = min(replay.duration, elapsed + dt * speed)
            screen.blit(renderer.draw(elapsed, paused=paused, playback_speed=speed, camera_dt=dt), (0, 0))
            pygame.display.flip()
            count += 1
            if (headless or close_on_finish) and elapsed >= replay.duration:
                return
    finally:
        pygame.display.quit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Baseline JSON, champion episode JSON, or training directory")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--view", choices=("follow", "overview"), default="follow", help="Close smooth-follow camera or whole-track overview")
    parser.add_argument("--camera-span", type=float, help="Visible follow-view width in metres (40-1000, default 140)")
    parser.add_argument("--export", type=Path, help="Save static trajectory PNG instead of opening a window")
    parser.add_argument("--export-width", type=int, help="PNG width in pixels (default 4400)")
    parser.add_argument("--export-height", type=int, help="PNG height in pixels (default 3040)")
    parser.add_argument("--plain-camera", action="store_true", help="Disable speed-responsive FOV and marker blur; keep sharp markers and texture")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--frames", type=int, help="Stop after N animation frames (smoke checks)")
    args = parser.parse_args()
    if args.frames is not None and args.frames <= 0:
        parser.error("--frames must be positive")
    try:
        replay = load_replay(args.source)
        if args.export:
            export_plot(replay, args.export, width=args.export_width, height=args.export_height)
            print(f"Saved trajectory plot: {args.export.resolve()}")
        else:
            play(replay, speed=args.speed, headless=args.headless, frames=args.frames, view=args.view, camera_span_m=args.camera_span, immersive=not args.plain_camera)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"Replay error: {error}\n")


if __name__ == "__main__":
    main()
