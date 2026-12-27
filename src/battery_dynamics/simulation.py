"""Run one experiment or overlay equivalent model runs."""

import argparse
import csv
import json
import logging
import platform
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import numpy as np
from matplotlib.figure import Figure

from .experiment import OPTIONAL, Experiment, build_simulation, extract

ROOT = Path("outputs/runs")


def provenance() -> dict:
    versions = {"python": platform.python_version()}
    for package in (
        "battery-dynamics",
        "pybamm",
        "pybammsolvers",
        "numpy",
        "scipy",
        "casadi",
        "matplotlib",
    ):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = None

    def git(*args):
        try:
            return subprocess.check_output(
                ["git", *args],
                text=True,
                stderr=subprocess.PIPE,
                cwd=Path(__file__).parent,
            ).strip()
        except (OSError, subprocess.CalledProcessError) as error:
            logging.warning("Git provenance unavailable for %s: %s", args, error)
            return None

    status = git("status", "--porcelain")
    return {
        "versions": versions,
        "revision": git("rev-parse", "HEAD"),
        "dirty": None if status is None else bool(status),
        "solver": "IDAKLU",
        "seed": None,
        "kind": "synthetic",
    }


def plot(traces: dict[str, dict], path: Path) -> None:
    """Plot each scalar on its own axis with independent run time grids."""
    keys = [key for key in next(iter(traces.values())) if key != "time_s"]
    figure = Figure(figsize=(9, 2.4 * len(keys)), layout="constrained")
    axes = figure.subplots(len(keys), sharex=True, squeeze=False)[:, 0]
    for key, axis in zip(keys, axes, strict=True):
        for label, trace in traces.items():
            axis.plot(trace["time_s"], trace[key], label=label)
        axis.set_ylabel(key)
        axis.grid(alpha=0.25)
    axes[0].legend()
    axes[-1].set_xlabel("Time [s]")
    figure.savefig(path)


def save_json(path: Path, values: dict) -> None:
    path.write_text(json.dumps(values, indent=2, allow_nan=False), encoding="utf-8")


def run(path: Path, root: Path = ROOT, *, run_id: str | None = None) -> Path:
    """Archive one validated input and retain diagnostics on failure."""
    raw = path.read_bytes()
    config = Experiment.parse(raw)
    now = datetime.now(timezone.utc)
    if run_id is not None and (not run_id.isidentifier() or not run_id.isascii()):
        raise ValueError("Expected a simple run identifier")
    directory = root / (run_id or now.strftime("%Y%m%dT%H%M%SZ_") + uuid4().hex)
    directory.mkdir(parents=True, exist_ok=False)
    logging.info("Run directory %s", directory)
    (directory / "config.toml").write_bytes(raw)
    metadata = dict(provenance(), started_utc=now.isoformat(), run_id=directory.name)
    summary = {"status": "failed", "solver_status": "not started", "termination": None}
    start = perf_counter()
    try:
        simulation, capacity = build_simulation(config)
        metadata["nominal_capacity_ah"] = capacity
        knots = np.array(config.profile, dtype=float)[:, 0]
        summary["solver_status"] = "failed"
        solution = simulation.solve(
            t_eval=knots, t_interp=config.times(), initial_soc=config.initial_soc
        )
        reason = solution.termination
        summary["termination"] = reason
        if reason == "final time" and np.isclose(solution.t[-1], knots[-1]):
            status = "completed"
        elif reason.startswith("event:"):
            status = "event"
        else:
            raise RuntimeError(f"Unexpected termination {reason} at {solution.t[-1]} s")
        summary["solver_status"] = status
        available = simulation.built_model.variables
        metadata["diagnostic_names_present"] = {
            name: name in available
            for name in (
                *OPTIONAL.values(),
                "Local ECM resistance [Ohm]",
                "Resistance [Ohm]",
            )
        }
        trace = extract(solution, config, capacity)
        summary.update(
            samples=len(solution.t),
            end_s=float(solution.t[-1]),
            final_soc=float(trace["soc"][-1]),
            final_voltage_v=float(trace["voltage_v"][-1]),
        )
        with (directory / "trajectory.csv").open("x", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(trace)
            writer.writerows(zip(*trace.values(), strict=True))
        (directory / "figures").mkdir()
        plot({config.model: trace}, directory / "figures/trajectory.png")
        summary["status"] = status
        logging.info("%s at %g s", reason, solution.t[-1])
    except Exception as error:
        summary["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        summary["runtime_s"] = perf_counter() - start
        save_json(directory / "metadata.json", metadata)
        save_json(directory / "summary.json", summary)
    return directory


def compare(paths: list[Path], root: Path = Path("outputs/comparisons")) -> Path:
    """Compare only runs with matching inputs except model."""
    if len(paths) < 2:
        raise ValueError("Provide at least two run directories")
    traces = {}
    baseline = None
    for path in paths:
        settings = asdict(Experiment.parse((path / "config.toml").read_bytes()))
        model = settings.pop("model")
        if model in traces:
            raise ValueError("Expected distinct models")
        summary = json.loads((path / "summary.json").read_text())
        if summary["status"] not in ("completed", "event"):
            raise ValueError(f"Unsuccessful run {path}")
        settings["versions"] = json.loads((path / "metadata.json").read_text())[
            "versions"
        ]
        if baseline is not None and settings != baseline:
            raise ValueError("Inputs or software versions differ")
        baseline = settings
        rows = np.genfromtxt(
            path / "trajectory.csv", delimiter=",", names=True, ndmin=1
        )
        traces[model] = {name: rows[name] for name in rows.dtype.names}
    directory = root / uuid4().hex
    directory.mkdir(parents=True, exist_ok=False)
    save_json(directory / "sources.json", dict(zip(traces, map(str, paths))))
    plot(traces, directory / "comparison.png")
    return directory


def main() -> None:
    logging.basicConfig(level=logging.INFO) # error logging
    parser = argparse.ArgumentParser(description=__doc__) # command line arg parsing
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--config", type=Path) # path = config file path
    mode.add_argument("--compare", type=Path, nargs="+")
    args = parser.parse_args()
    if args.config:
        run(args.config)
    else:
        logging.info("Comparison saved in %s", compare(args.compare))


if __name__ == "__main__":
    main()
