"""Train NEAT drivers with a time limit and save the best driver for replay."""

import argparse
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
import json
import hashlib
import math
import os
from pathlib import Path
import pickle
import platform
import random
import re
import time
import subprocess
import tempfile

import neat

from environment import Environment, ROOT, load_config
from physics import Action
from population_stats import summarise


class EvaluationLimitReached(Exception):
    """The requested number of complete genome evaluations has been reached."""


class BudgetExpired(Exception):
    """The wall-clock training budget expired; discard any unfinished episode."""


def network_action(outputs) -> Action:
    """Map three finite sigmoid outputs to simulator commands."""
    if len(outputs) != 3:
        raise ValueError("Expected three sigmoid outputs.")
    if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in outputs):
        raise ValueError("Sigmoid outputs must be finite and in [0, 1].")
    return Action(2.0 * outputs[0] - 1.0, outputs[1], outputs[2])


def load_neat_config(path):
    return neat.Config(neat.DefaultGenome, neat.DefaultReproduction,
                       neat.DefaultSpeciesSet, neat.DefaultStagnation, str(path))


def run_genome(genome, neat_config, config, *, record=False, deadline=None):
    """Evaluate an independent episode under fixed settings; optional trajectory."""
    env = Environment(config)
    observations = env.reset()
    network = neat.nn.FeedForwardNetwork.create(genome, neat_config)
    trajectory = []
    if record:
        trajectory.append({"elapsed_time": 0.0, **asdict(env.state),
                           "maximum_validated_progress": 0.0, "action": None})
    while not env.done:
        if deadline is not None and time.monotonic() >= deadline:
            raise BudgetExpired
        action = network_action(network.activate(observations))
        observations, _, metrics = env.step(action)
        if record:
            trajectory.append({"elapsed_time": env.elapsed_time, **asdict(env.state),
                               "maximum_validated_progress": metrics["maximum_validated_progress"],
                               "action": asdict(action)})
    return {"driver": "neat", "metrics": env.metrics(), "trajectory": trajectory}


class GenomeEvaluator:
    def __init__(self, config, deadline=None, output_dir=None, max_evaluations=None):
        self.config = deepcopy(config)
        self.max_evaluations = max_evaluations
        self.deadline = deadline
        self.champion = None
        self.champion_metrics = None
        self.generations = []
        self.evaluations = []
        self.species_history = []
        self.species_set = None
        self.ancestors = {}
        self.previous_population_ids = set()
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.render_every = config["training"].get("render_every_generations", 0)
        if self.render_every != "auto" and (isinstance(self.render_every, bool) or not isinstance(self.render_every, int) or self.render_every < 0):
            raise ValueError("render_every_generations must be 'auto' or a nonnegative integer.")
        self.render_mode = config["training"].get("render_mode", "png")
        if self.render_mode not in ("png", "window"):
            raise ValueError("render_mode must be png or window.")
        self.render_speed = config["training"].get("render_speed", 4.0)
        if not math.isfinite(self.render_speed) or self.render_speed <= 0:
            raise ValueError("render_speed must be positive and finite.")

    def render_generation(self, genome, neat_config, generation, recorded_episode=None):
        """Save interval winners, or each strict global improvement in auto mode."""
        auto = self.render_every == "auto"
        if self.output_dir is None or not self.render_every or (not auto and (generation + 1) % self.render_every):
            return
        if recorded_episode is not None:
            episode = deepcopy(recorded_episode)
        else:
            try:
                episode = run_genome(genome, neat_config, self.config, record=True, deadline=self.deadline)
            except BudgetExpired:
                return
        episode.update(config=self.config, generation=generation + 1, genome_id=genome.key)
        name = f"generation-{generation + 1:04d}"
        if auto:
            name += f"-genome-{genome.key:06d}"
        folder = self.output_dir / "generation_champions" / name
        folder.mkdir(parents=True)
        _json(folder / "champion_episode.json", episode)
        _json(folder / "config.json", self.config)
        (folder / "neat.cfg").write_text((self.output_dir / "neat.cfg").read_text())
        with (folder / "champion.pkl").open("wb") as handle:
            pickle.dump(genome, handle, protocol=pickle.HIGHEST_PROTOCOL)
        from replay import export_plot, load_replay, play
        replay = load_replay(folder / "champion_episode.json")
        export_plot(replay, folder / "trajectory.png")
        print(f"Saved generation {generation + 1} champion PNG: {(folder / 'trajectory.png').resolve()}", flush=True)
        if self.render_mode == "window":
            play(replay, speed=self.render_speed, close_on_finish=True)

    def __call__(self, genomes, neat_config):
        genomes = list(genomes)
        generation = len(self.generations)
        first_row = len(self.evaluations)
        results = []
        interrupted = False
        generation_champion = None
        try:
            for genome_id, genome in genomes:
                if self.max_evaluations is not None and len(self.evaluations) >= self.max_evaluations:
                    raise EvaluationLimitReached
                result = run_genome(genome, neat_config, self.config, deadline=self.deadline,
                                    record=self.render_every == "auto" and self.output_dir is not None)
                metrics = result["metrics"]
                genome.fitness = metrics["fitness"]
                results.append(genome.fitness)
                if generation_champion is None or genome.fitness > generation_champion.fitness:
                    generation_champion = deepcopy(genome)
                # Track inherited parents without drawing random numbers. Keeping
                # offspring separate prevents elite copies from inflating the
                # apparent success of newly created controllers.
                origin = ('initial' if generation == 0 else
                          'retained' if genome_id in self.previous_population_ids else 'offspring')
                self.evaluations.append({"generation": generation, "genome_id": genome_id, **metrics,
                                         "origin": origin, "parent_ids": list(self.ancestors.get(genome_id, ()))})
                if self.champion is None or genome.fitness > self.champion.fitness:
                    self.champion = deepcopy(genome)
                    self.champion_metrics = metrics
                    if self.render_every == "auto":
                        rng = random.getstate()
                        try:
                            self.render_generation(self.champion, neat_config, generation, recorded_episode=result)
                        finally:
                            random.setstate(rng)
        except BaseException:
            interrupted = True
            raise
        finally:
            if results:
                row, species_rows = summarise(generation, genomes, self.evaluations[first_row:],
                                               neat_config, self.species_set)
                row["complete"] = row["complete"] and not interrupted
                for origin in ('initial', 'retained', 'offspring'):
                    members = [r for r in self.evaluations[first_row:] if r['origin'] == origin]
                    row[origin + '_count'] = len(members)
                    known = members and all('completed' in r for r in members)
                    row[origin + '_success_rate'] = (sum(r['completed'] for r in members) / len(members)) if known else None
                self.generations.append(row)
                self.species_history.extend(species_rows)
                if self.output_dir is not None:
                    _json(self.output_dir / "evaluations.json", self.evaluations)
                    _json(self.output_dir / "generation_metrics.json", self.generations)
                    _json(self.output_dir / "species_history.json", self.species_history)
                row = self.generations[-1]
                print(f"Generation {generation}: {len(results)} evaluated, "
                      f"best={row['best_fitness']:.6f}, mean={row['mean_fitness']:.6f}", flush=True)
                if not interrupted and self.render_every != "auto":
                    rng = random.getstate()
                    try:
                        self.render_generation(generation_champion, neat_config, generation)
                    finally:
                        random.setstate(rng)
            self.previous_population_ids = {key for key, _ in genomes}


def _json(path, value):
    """Replace one complete JSON document; a failed write keeps the old file."""
    path = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(value, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def provenance():
    """Record runtime source identity without including local data or secrets."""
    paths = sorted([*ROOT.glob("*.py"), *ROOT.glob("experiments/**/*.py"), *(ROOT / "physics").glob("*.py"),
                    *(ROOT / "analysis").glob("*.py"),
                    *(ROOT / "tools").glob("*.py")])
    hashes = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in paths}
    def git(*args):
        try:
            return subprocess.check_output(["git", "-C", str(ROOT), *args],
                                           stderr=subprocess.DEVNULL, text=True).strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    status = git("status", "--porcelain")
    return {"recording_format_version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
            "git_commit": git("rev-parse", "HEAD"),
            "git_dirty": bool(status) if status is not None else None,
            "source_sha256": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
            "source_files_sha256": hashes,
            "hardware": {"system": platform.system(), "release": platform.release(),
                         "machine": platform.machine(), "processor": platform.processor(),
                         "logical_cpus": os.cpu_count()}}


def reload_champion(run_dir):
    """Reconstruct a locally generated, trusted run and record its episode."""
    run_dir = Path(run_dir)
    config = load_config(run_dir / "config.json")
    neat_config = load_neat_config(run_dir / "neat.cfg")
    with (run_dir / "champion.pkl").open("rb") as handle:
        genome = pickle.load(handle)
    return run_genome(genome, neat_config, config, record=True)


def _plot(rows, output, species_rows=()):
    # Keep plotting caches in the writable run area, including in sandboxes.
    cache = ROOT / "outputs" / ".plot-cache"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache.resolve()))
    os.environ.setdefault("XDG_CACHE_HOME", str(cache.resolve()))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    x = [r["generation"] for r in rows]
    ax = axes[0, 0]
    for field, label in (("best_fitness", "Best"), ("mean_fitness", "Mean"), ("median_fitness", "Median")):
        ax.plot(x, [r[field] for r in rows], label=label)
    ax.fill_between(x, [r["fitness_q1"] for r in rows], [r["fitness_q3"] for r in rows], alpha=.2, label="Middle 50%")
    ax.set(ylabel="Fitness", title="Evaluated fitness distribution")
    ax.legend()
    ax = axes[0, 1]
    ax.plot(x, [100*r["success_rate"] for r in rows], marker="o")
    ax.set(ylabel="Completed target laps (%)", ylim=(-2, 102), title="Success among evaluated genomes")
    ax = axes[1, 0]
    ax.plot(x, [r["mean_hidden_nodes"] for r in rows], label="Hidden nodes")
    ax.plot(x, [r["mean_enabled_connections"] for r in rows], label="Enabled connections")
    ax.set(ylabel="Mean gene count", title="Network complexity (includes unused genes)")
    ax.legend()
    ax = axes[1, 1]
    for sid in sorted({r["species_id"] for r in species_rows}):
        by_generation = {r["generation"]: r["population_size"] for r in species_rows if r["species_id"] == sid}
        ax.plot(x, [by_generation.get(g, 0) for g in x], label=str(sid))
    ax.set(ylabel="Assigned genomes", title="Species sizes before reproduction")
    if len({r["species_id"] for r in species_rows}) <= 12 and species_rows:
        ax.legend(title="Species")
    for ax in axes.flat:
        ax.set_xlabel("Generation (0 = initial population)")
        for row in rows:
            if not row["complete"]:
                ax.axvline(row["generation"], color="red", linestyle=":", alpha=.5)
    fig.suptitle("Population study; red dotted lines mark partial generations")
    fig.tight_layout()
    fig.savefig(output, dpi=200)
    plt.close(fig)


def train(config, neat_path, output_dir, *, generations=None, budget_s=None, max_evaluations=None):
    """Save failure status without overwriting an existing run's artifacts."""
    existed = Path(output_dir).exists()
    try:
        return _train(config, neat_path, output_dir, generations=generations,
                      budget_s=budget_s, max_evaluations=max_evaluations)
    except BaseException as exc:
        status = Path(output_dir) / "status.json"
        if not existed and status.exists():
            _json(status, {"phase": "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed",
                           "error_type": type(exc).__name__, "error": str(exc)})
        raise


def _train(config, neat_path, output_dir, *, generations=None, budget_s=None, max_evaluations=None):
    """Train within a wall-clock budget; save only fully evaluated champions.

    Budget covers population creation/evolution/evaluation, checked at every
    controller decision. Artifact saving, baseline comparison and reload checking
    happen afterwards. A partial generation is recorded and labelled explicitly.
    """
    config = deepcopy(config)
    generations = config["training"]["generations"] if generations is None else generations
    budget_s = config["training"]["wall_clock_budget_s"] if budget_s is None else budget_s
    if isinstance(generations, bool) or not isinstance(generations, int) or generations <= 0:
        raise ValueError("generations must be a positive integer.")
    if isinstance(budget_s, bool) or not math.isfinite(budget_s) or budget_s <= 0:
        raise ValueError("budget_s must be finite and positive.")
    max_evaluations = config["training"].get("max_evaluations") if max_evaluations is None else max_evaluations
    if max_evaluations is not None and (type(max_evaluations) is not int or max_evaluations < 1):
        raise ValueError("max_evaluations must be a positive integer or null.")
    # Validate environment and seed before creating output artifacts.
    validation_env = Environment(config)
    validation_env.reset()
    config = validation_env.config  # Embed track geometry in every saved run.
    neat_text = Path(neat_path).read_text()
    neat_config = load_neat_config(neat_path)
    GenomeEvaluator(config)  # Validate rendering settings before creating files.
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    print(f"Training output folder: {output_dir.resolve()}", flush=True)
    config["training"].update(generations=generations, wall_clock_budget_s=budget_s)
    if max_evaluations is not None:
        config["training"]["max_evaluations"] = max_evaluations
    _json(output_dir / "status.json", {"phase": "initialising", "pid": os.getpid()})
    _json(output_dir / "provenance.json", provenance())
    _json(output_dir / "config.json", config)
    (output_dir / "neat.cfg").write_text(neat_text)
    _json(output_dir / "versions.json", {"python": platform.python_version(),
          **{name: version(name) for name in ("neat-python", "numpy", "shapely", "matplotlib", "pygame-ce")}})
    previous_rng = random.getstate()
    start = time.monotonic()
    evaluator = GenomeEvaluator(config, deadline=start + budget_s, output_dir=output_dir,
                                max_evaluations=max_evaluations)
    _json(output_dir / "status.json", {"phase": "training", "pid": os.getpid()})
    stop_reason = "generation_limit"
    try:
        random.seed(config["seed"])
        population = neat.Population(neat_config)
        evaluator.species_set = population.species
        evaluator.ancestors = population.reproduction.ancestors
        try:
            population.run(evaluator, generations)
            if not neat_config.no_fitness_termination and evaluator.champion and evaluator.champion.fitness >= neat_config.fitness_threshold:
                stop_reason = "fitness_threshold"
        except BudgetExpired:
            stop_reason = "wall_clock_budget"
        except EvaluationLimitReached:
            stop_reason = "evaluation_limit"
        except KeyboardInterrupt:
            stop_reason = "manual_stop"
            print("Training stopped; saving completed evaluations and best champion.", flush=True)
    finally:
        random.setstate(previous_rng)
    training_seconds = time.monotonic() - start
    _json(output_dir / "status.json", {"phase": "finalising", "stop_reason": stop_reason})
    _json(output_dir / "generation_metrics.json", evaluator.generations)
    _json(output_dir / "evaluations.json", evaluator.evaluations)
    _json(output_dir / "species_history.json", evaluator.species_history)
    summary = {"stop_reason": stop_reason, "training_wall_seconds": training_seconds,
               "evaluated_genomes": len(evaluator.evaluations),
               "completed_generations": sum(r["complete"] for r in evaluator.generations),
               "seed": config["seed"], "champion": None}
    if evaluator.champion is not None:
        with (output_dir / "champion.pkl").open("wb") as handle:
            pickle.dump(evaluator.champion, handle, protocol=pickle.HIGHEST_PROTOCOL)
        replay = reload_champion(output_dir)
        if replay["metrics"] != evaluator.champion_metrics:
            raise RuntimeError("Reloaded champion did not reproduce its evaluation metrics.")
        _json(output_dir / "champion_episode.json", replay)
        from baseline import run_baseline
        baseline = run_baseline(config)
        if config["training"].get("save_baseline_trajectory", False):
            _json(output_dir / "baseline_episode.json", baseline)
        champion = evaluator.champion
        summary["champion"] = {**replay["metrics"], "genome_id": champion.key,
                               "hidden_nodes": len(set(champion.nodes) - set(neat_config.genome_config.output_keys)),
                               "enabled_connections": sum(c.enabled for c in champion.connections.values()),
                               "reload_verified": True}
        summary["baseline"] = baseline["metrics"]
        summary["initial_population"] = evaluator.generations[0]
    if evaluator.generations:
        _plot(evaluator.generations, output_dir / "population.png", evaluator.species_history)
    _json(output_dir / "summary.json", summary)
    _json(output_dir / "status.json", {"phase": "complete", "stop_reason": stop_reason})
    return summary


def run_name(config, label=None, now=None):
    """Human-readable labels with a UTC timestamp to distinguish repeated seeds."""
    track = config["track"]
    track_name = Path(track["path"]).stem if "path" in track else track.get("shape", "track")
    parts = [label, track_name, config["vehicle"].get("model", "kinematic"), f"s{config['seed']}"]
    slug = "-".join(re.sub(r"[^a-z0-9]+", "-", str(p).lower()).strip("-")[:48]
                    for p in parts if p)
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return f"{slug}-{stamp:%Y%m%d-%H%M%S-%fZ}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config.json")
    parser.add_argument("--neat-config", type=Path, default=ROOT / "neat.cfg")
    parser.add_argument("--generations", type=int)
    parser.add_argument("--budget-seconds", type=float)
    parser.add_argument("--max-evaluations", type=int, help="Stop after N finished genome evaluations; other limits still apply")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--render-every", type=lambda value: value if value == "auto" else int(value),
                        help="'auto' saves each new all-time champion; N renders every N generations; 0 disables")
    parser.add_argument("--render-mode", choices=("png", "window"))
    parser.add_argument("--render-speed", type=float)
    parser.add_argument("--name", help="Optional experiment label for the default run folder")
    parser.add_argument("--output", type=Path, help="Exact new run folder; otherwise track-model-seed-UTC timestamp")
    parser.add_argument("--save-baseline-trajectory", action="store_true", help="Also save the baseline replay (metrics are always kept)")
    parser.add_argument("--reload", type=Path, help="Reload a trusted local run instead of training.")
    args = parser.parse_args()
    if args.reload:
        print(json.dumps(reload_champion(args.reload)["metrics"], indent=2))
        return 0
    config = load_config(args.config)
    if args.seed is not None:
        config["seed"] = args.seed
    for key, value in (("render_every_generations", args.render_every),
                       ("render_mode", args.render_mode), ("render_speed", args.render_speed)):
        if value is not None:
            config["training"][key] = value
    if args.save_baseline_trajectory:
        config["training"]["save_baseline_trajectory"] = True
    output = args.output or ROOT / config["training"]["output_dir"] / run_name(config, args.name)
    summary = train(config, args.neat_config, output, generations=args.generations, budget_s=args.budget_seconds,
                    max_evaluations=args.max_evaluations)
    print(json.dumps(summary, indent=2))
    print(f"Saved run: {output.resolve()}")
    return 0 if summary["champion"] is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
