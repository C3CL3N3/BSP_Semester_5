"""Saved artifact loading, angle interpolation and display-free rendering."""

from copy import deepcopy
import json
import math
import struct
from pathlib import Path
import tempfile
import unittest

from environment import ROOT, load_config as _load_config
from replay import FollowCamera, Renderer, export_plot, load_replay, play, speed_color


def load_config():
    """Keep oval-specific regression checks independent of the active circuit."""
    return _load_config(ROOT / "configs" / "oval.json")


class ReplayTests(unittest.TestCase):
    def test_faster_colours_are_darker_on_a_fixed_scale(self):
        colours = [speed_color(speed, 30) for speed in (0, 10, 20, 30)]
        for a, b in zip(colours, colours[1:]):
            self.assertTrue(all(x > y for x, y in zip(a, b)))
        self.assertEqual(speed_color(80, 30), colours[-1])

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.data = {
            "driver": "rule_based_baseline", "config": load_config(),
            "metrics": {"elapsed_time": 1.0, "termination_reason": "time_limit",
                        "fitness": 0.001, "completed": False},
            "trajectory": [
                {"elapsed_time": 0.0, "x": 0, "y": -40, "heading": math.pi - 0.1,
                 "speed": 0, "steering_angle": 0, "maximum_validated_progress": 0},
                {"elapsed_time": 1.0, "x": 1, "y": -40, "heading": -math.pi + 0.1,
                 "speed": 2, "steering_angle": 0, "maximum_validated_progress": 1},
            ],
        }

    def load(self, data=None):
        path = self.root / "episode.json"
        path.write_text(json.dumps(self.data if data is None else data))
        return load_replay(path)

    def test_baseline_and_champion_config_loading(self):
        self.assertEqual(self.load().driver, "Rule-based baseline")
        data = deepcopy(self.data)
        config = data.pop("config")
        data["driver"] = "neat"
        (self.root / "config.json").write_text(json.dumps(config))
        (self.root / "champion_episode.json").write_text(json.dumps(data))
        self.assertEqual(load_replay(self.root).driver, "NEAT champion")

    def test_time_and_heading_interpolation(self):
        replay = self.load()
        halfway = replay.sample(0.5)
        self.assertAlmostEqual(halfway["x"], 0.5)
        self.assertAlmostEqual(halfway["speed"], 1)
        self.assertAlmostEqual(abs(halfway["heading"]), math.pi)
        self.assertEqual(replay.sample(-1), replay.trajectory[0])
        self.assertEqual(replay.sample(100), replay.trajectory[-1])

    def test_malformed_trajectories_rejected(self):
        for kind in ("empty", "nan", "timestamps", "duration", "speed"):
            data = deepcopy(self.data)
            if kind == "empty":
                data["trajectory"] = []
            elif kind == "nan":
                data["trajectory"][0]["x"] = math.nan
            elif kind == "timestamps":
                data["trajectory"][1]["elapsed_time"] = 0
            elif kind == "duration":
                data["metrics"]["elapsed_time"] = 3
            else:
                data["trajectory"][1]["speed"] = -1
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.load(data)

    def test_follow_camera_smoothing_and_reset(self):
        row = {"x":0., "y":0., "heading":0., "speed":0.}
        a, b = FollowCamera(), FollowCamera()
        a.update(row,0); b.update(row,0)
        moved = {**row,"x":100.}
        a.update(moved,.2)
        for _ in range(20): b.update(moved,.01)
        self.assertAlmostEqual(a.x,b.x)
        self.assertAlmostEqual(a.y,b.y)
        self.assertGreater(a.x,6.)
        self.assertLess(a.x,106.)
        a.reset();self.assertEqual(a.update(moved,0),(106.,0.))

    def test_follow_minimap_zoom_toggle_and_static_view(self):
        replay = self.load()
        renderer = Renderer(replay, view="follow", camera_span_m=140., immersive=False)
        surface = renderer.draw(.5)
        row = replay.sample(.5)
        x,y = renderer.map_point(row["x"],row["y"])
        self.assertTrue(0 <= x < renderer.minimap_rect.width)
        self.assertTrue(0 <= y < renderer.minimap_rect.height)
        pixel = surface.get_at((renderer.minimap_rect.x+x,renderer.minimap_rect.y+y))
        self.assertEqual(pixel.r,255)
        location = renderer.map_point(row["x"],row["y"])
        renderer.zoom(.5);renderer.draw(.5)
        self.assertEqual(renderer.map_point(row["x"],row["y"]),location)
        self.assertAlmostEqual(renderer.scale,renderer.surface.get_width()/70)
        renderer.draw(.5,static=True)
        self.assertEqual(renderer.scale,renderer.overview_transform[0])
        renderer.toggle_view();self.assertEqual(renderer.view,"overview")
        renderer.draw(.5)
        renderer.toggle_view();self.assertEqual(renderer.view,"follow")
        renderer.draw(0.)
        for span in (0,float("nan"),True,1001):
            with self.assertRaises(ValueError):Renderer(replay,camera_span_m=span)
        with self.assertRaises(ValueError):Renderer(replay,view="invalid")
        play(replay,view="overview",headless=True,frames=2)

    def test_speed_camera_is_bounded_and_frame_rate_independent(self):
        row = {"x":0.,"y":0.,"heading":0.,"speed":0.}
        a,b=FollowCamera(),FollowCamera()
        a.update(row,0);b.update(row,0)
        fast={**row,"speed":40.}
        a.update(fast,.5)
        for _ in range(50):b.update(fast,.01)
        self.assertAlmostEqual(a.speed_zoom,b.speed_zoom)
        self.assertGreater(a.speed_zoom,0.)
        self.assertLessEqual(a.speed_zoom,.12)
        before=a.speed_zoom
        a.update(fast,0)
        self.assertEqual(a.speed_zoom,before)
        a.reset();self.assertEqual(a.speed_zoom,0.)

    def test_marker_blur_scales_with_speed_and_respects_pause_toggle(self):
        from replay_effects import marker_blur_offset
        base={"speed":0.,"heading":0.}
        self.assertEqual(marker_blur_offset(base,10),(0.,0.))
        slow=marker_blur_offset({**base,"speed":10.},10)
        fast=marker_blur_offset({**base,"speed":25.},10)
        self.assertGreater(fast[0],slow[0])
        self.assertEqual(fast[1],0.)
        self.assertLessEqual(math.hypot(*marker_blur_offset({**base,"speed":80.},50)),36.)
        self.assertEqual(marker_blur_offset({**base,"speed":25.},10,enabled=False),(0.,0.))
        vertical=marker_blur_offset({**base,"speed":25.,"heading":math.pi/2},10)
        self.assertAlmostEqual(vertical[0],0.)
        self.assertLess(vertical[1],0.)
        data=deepcopy(self.data);data["trajectory"][-1]["speed"]=30
        renderer=Renderer(self.load(data),view="follow")
        renderer.draw(.5)
        self.assertIsNotNone(renderer.marker_blur_layer)
        renderer.draw(.5,paused=True)
        renderer.immersive=False;renderer.draw(.5)

    def test_acceleration_zoom_out_and_braking_zoom_in(self):
        replay=self.load()
        self.assertAlmostEqual(replay.acceleration(.5),2.)
        self.assertEqual(replay.acceleration(0.),0.)
        base={"x":0.,"y":0.,"heading":0.,"speed":25.}
        accelerating,braking=FollowCamera(),FollowCamera()
        accelerating.update({**base,"camera_acceleration":4.},.5)
        braking.update({**base,"camera_acceleration":-8.},.5)
        self.assertGreater(accelerating.speed_zoom,0.)
        self.assertLess(braking.speed_zoom,0.)
        self.assertLessEqual(accelerating.speed_zoom,.075)
        self.assertGreaterEqual(braking.speed_zoom,-.06)
        self.assertGreater(accelerating.speed_zoom,braking.speed_zoom)

    def test_kerb_slabs_are_continuous_at_joins_and_lap_seam(self):
        from replay_effects import build_kerbs
        renderer=Renderer(self.load())
        cells=build_kerbs(renderer.track)
        self.assertEqual(len(cells)%4,0)
        for side in (0,1):
            chain=cells[side::2]
            for i,current in enumerate(chain):
                following=chain[(i+1)%len(chain)]
                self.assertAlmostEqual(current[1][4][0],following[1][0][0])
                self.assertAlmostEqual(current[1][4][1],following[1][0][1])
                self.assertNotEqual(current[-1],following[-1])

    def test_car_rendering_preserves_recording_and_random_state(self):
        import random
        replay = self.load()
        before = deepcopy((replay.metrics,replay.trajectory,replay.times))
        rng = random.getstate()
        renderer = Renderer(replay,view="follow")
        renderer.draw(.5)
        self.assertEqual((replay.metrics,replay.trajectory,replay.times),before)
        self.assertEqual(random.getstate(),rng)
        renderer.draw(0.,paused=True)
        renderer.draw(1.,static=True)

    def test_png_export_and_headless_animation(self):
        replay = self.load()
        renderer = Renderer(replay)
        renderer.draw(0.5)
        output = self.root / "trajectory.png"
        export_plot(replay, output)
        self.assertEqual(output.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", output.read_bytes()[16:24]), (4400, 3040))
        with self.assertRaises(FileExistsError):
            export_plot(replay, output)
        play(replay, headless=True, frames=3)
        with self.assertRaises(ValueError):
            play(replay, speed=0, headless=True, frames=1)


if __name__ == "__main__":
    unittest.main()
