"""Real evolution, artifact reconstruction, reproducibility and budget checks."""

import json
import math
from pathlib import Path
import random
import re
import tempfile
import unittest
from unittest.mock import patch

import neat

from environment import ROOT, load_config as _load_config
from train import (BudgetExpired, GenomeEvaluator, load_neat_config,
                   network_action, reload_champion, train, run_genome, _json)


def load_config():
    """Keep oval-specific regression checks independent of the active circuit."""
    return _load_config(ROOT / "configs" / "oval.json")


class TrainingTests(unittest.TestCase):
    def test_output_mapping_rejects_invalid_values(self):
        action = network_action([0.25, 0.7, 0.1])
        self.assertEqual((action.steering, action.throttle, action.brake), (-0.5, 0.7, 0.1))
        for values in ([0, 1], [math.nan, 0, 0], [0, math.inf, 0], [0, 0, -0.1]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                network_action(values)

    def test_evolution_reload_and_seed_reproducibility(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cfg = root / "neat.cfg"
            cfg.write_text(re.sub(r"(?m)^pop_size\s*=.*$", "pop_size = 4", (ROOT / "neat.cfg").read_text()))
            config = load_config()
            config["simulation"]["max_episode_s"] = 0.1
            config["training"]["render_every_generations"] = 2
            config["training"]["render_mode"] = "png"
            rng = random.getstate()
            a = train(config, cfg, root / "a", generations=2, budget_s=30)
            self.assertEqual(random.getstate(), rng)
            config["training"]["save_baseline_trajectory"] = True
            b = train(config, cfg, root / "b", generations=2, budget_s=30)
            self.assertEqual(a["evaluated_genomes"], 8)
            self.assertEqual(a["completed_generations"], 2)
            self.assertTrue(a["champion"]["reload_verified"])
            for filename in ("generation_metrics.json", "evaluations.json", "species_history.json", "champion_episode.json"):
                self.assertEqual(json.loads((root / "a" / filename).read_text()),
                                 json.loads((root / "b" / filename).read_text()))
            self.assertEqual(reload_champion(root / "a"),
                             json.loads((root / "a" / "champion_episode.json").read_text()))
            self.assertTrue((root / "a" / "population.png").is_file())
            rows = json.loads((root / "a" / "evaluations.json").read_text())
            generations = json.loads((root / "a" / "generation_metrics.json").read_text())
            species = json.loads((root / "a" / "species_history.json").read_text())
            for generation in generations:
                members = [r for r in rows if r["generation"] == generation["generation"]]
                self.assertEqual(generation["success_count"], sum(r["completed"] for r in members))
                self.assertEqual(generation["success_rate"], generation["success_count"] / len(members))
                best = next(r for r in members if r["genome_id"] == generation["best_genome_id"])
                self.assertEqual(best["distance_to_generation_best"], 0)
                self.assertTrue(all(r["species_id"] is not None for r in members))
                groups = [r for r in species if r["generation"] == generation["generation"]]
                self.assertEqual(sum(r["population_size"] for r in groups), 4)
                self.assertEqual(sum(r["evaluated"] for r in groups), 4)
            self.assertFalse((root / "a" / "baseline_episode.json").exists())
            self.assertTrue((root / "b" / "baseline_episode.json").is_file())
            self.assertIn("baseline", a)
            snapshot = root / "a" / "generation_champions" / "generation-0002"
            self.assertTrue((snapshot / "trajectory.png").is_file())
            self.assertFalse((root / "a" / "champion_laps").exists())
            self.assertTrue((snapshot / "champion.pkl").is_file())
            self.assertFalse((snapshot.parent / "generation-0001").exists())
            from replay import load_replay
            self.assertEqual(load_replay(snapshot).metrics["target_laps"], 3)
            self.assertEqual(reload_champion(snapshot)["metrics"], load_replay(snapshot).metrics)
            self.assertEqual(a["champion"], b["champion"])
            with self.assertRaises(FileExistsError):
                train(config, cfg, root / "a", generations=1, budget_s=30)

    def test_expired_budget_does_not_assign_partial_fitness(self):
        cfg = load_neat_config(ROOT / "neat.cfg")
        genome = next(iter(neat.Population(cfg).population.values()))
        self.assertEqual(len(genome.connections), 48)
        self.assertEqual(len(genome.nodes), 3)
        self.assertTrue(all(node.response == 1 and node.activation == "sigmoid"
                            for node in genome.nodes.values()))
        evaluator = GenomeEvaluator(load_config(), deadline=-1)
        with self.assertRaises(BudgetExpired):
            evaluator([(1, genome)], cfg)
        self.assertIsNone(genome.fitness)
        self.assertIsNone(evaluator.champion)
        self.assertEqual(evaluator.evaluations, [])
        with tempfile.TemporaryDirectory() as folder:
            result = train(load_config(), ROOT / "neat.cfg", Path(folder) / "run",
                           generations=2, budget_s=1e-12)
            self.assertEqual(result["stop_reason"], "wall_clock_budget")
            self.assertEqual(result["evaluated_genomes"], 0)
            self.assertIsNone(result["champion"])

    def test_atomic_json_failure_preserves_previous_record(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "record.json"
            _json(path, {"fitness": 1})
            with self.assertRaises(ValueError):
                _json(path, {"fitness": math.nan})
            self.assertEqual(json.loads(path.read_text()), {"fitness": 1})
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_evaluation_limit_and_provenance(self):
        config = load_config()
        config["simulation"]["max_episode_s"] = .05
        config["training"]["render_every_generations"] = 0
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "run"
            result = train(config, ROOT / "neat.cfg", output,
                           generations=3, budget_s=30, max_evaluations=2)
            self.assertEqual(result["stop_reason"], "evaluation_limit")
            self.assertEqual(result["evaluated_genomes"], 2)
            self.assertEqual(result["completed_generations"], 0)
            provenance = json.loads((output / "provenance.json").read_text())
            self.assertEqual(len(provenance["source_sha256"]), 64)
            self.assertIn("train.py", provenance["source_files_sha256"])
            self.assertIn("physics/vehicle.py", provenance["source_files_sha256"])
            self.assertIn("physics/slip_dynamics.py", provenance["source_files_sha256"])
            self.assertIn("hardware", provenance)
            status = json.loads((output / "status.json").read_text())
            self.assertEqual(status, {"phase": "complete", "stop_reason": "evaluation_limit"})
            before = (output / "status.json").read_bytes()
            with self.assertRaises(FileExistsError):
                train(config, ROOT / "neat.cfg", output, max_evaluations=1)
            self.assertEqual((output / "status.json").read_bytes(), before)

    def test_manual_stop_saves_finished_champion_and_restores_rng(self):
        config = load_config()
        config["simulation"]["max_episode_s"] = .05
        config["training"]["render_every_generations"] = 0
        calls = 0
        def interrupt_second(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise KeyboardInterrupt
            return run_genome(*args, **kwargs)
        rng = random.getstate()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "run"
            with patch("train.run_genome", side_effect=interrupt_second):
                result = train(config, ROOT / "neat.cfg", output, generations=2, budget_s=30)
            self.assertEqual(result["stop_reason"], "manual_stop")
            self.assertEqual(result["evaluated_genomes"], 1)
            self.assertTrue(result["champion"]["reload_verified"])
            rows = json.loads((output / "generation_metrics.json").read_text())
            self.assertFalse(rows[0]["complete"])
        self.assertEqual(random.getstate(), rng)

    def test_crash_records_failure_status(self):
        config = load_config()
        config["training"]["render_every_generations"] = 0
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "run"
            with patch("train.run_genome", side_effect=RuntimeError("test failure")):
                with self.assertRaisesRegex(RuntimeError, "test failure"):
                    train(config, ROOT / "neat.cfg", output, generations=2, budget_s=30)
            status = json.loads((output / "status.json").read_text())
            self.assertEqual(status["phase"], "failed")
            self.assertEqual(status["error_type"], "RuntimeError")

    def test_auto_saves_each_improvement_but_not_ties_or_regressions(self):
        config = load_config()
        config["training"]["render_every_generations"] = "auto"
        evaluator = GenomeEvaluator(config, output_dir=Path("unused"))
        cfg = load_neat_config(ROOT / "neat.cfg")
        genomes = list(neat.Population(cfg).population.items())[:4]
        episodes = [{"metrics": {"fitness": score}, "trajectory": []} for score in (1, 1, 0.5, 2)]
        with patch("train._json"), patch("train.run_genome", side_effect=episodes) as run, patch.object(evaluator, "render_generation") as save:
            evaluator(genomes, cfg)
            self.assertEqual([call.args[0].fitness for call in save.call_args_list], [1, 2])
            self.assertTrue(all(call.kwargs["record"] for call in run.call_args_list))
        with patch("train._json"), patch("train.run_genome", return_value={"metrics": {"fitness": 2}, "trajectory": []}), patch.object(evaluator, "render_generation") as save:
            evaluator(genomes, cfg)
            save.assert_not_called()

    def test_auto_snapshot_is_saved_even_after_evaluation_budget_expires(self):
        config = load_config()
        config["training"]["render_every_generations"] = "auto"
        config["simulation"]["max_episode_s"] = 0.05
        cfg = load_neat_config(ROOT / "neat.cfg")
        genome = next(iter(neat.Population(cfg).population.values()))
        from train import run_genome
        episode = run_genome(genome, cfg, config, record=True)
        genome.fitness = episode["metrics"]["fitness"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "neat.cfg").write_text((ROOT / "neat.cfg").read_text())
            evaluator = GenomeEvaluator(config, deadline=-1, output_dir=root)
            evaluator.render_generation(genome, cfg, 0, recorded_episode=episode)
            name = f"generation-0001-genome-{genome.key:06d}"
            self.assertTrue((root / "generation_champions" / name / "trajectory.png").is_file())
            self.assertEqual(reload_champion(root / "generation_champions" / name)["metrics"], episode["metrics"])


if __name__ == "__main__":
    unittest.main()
