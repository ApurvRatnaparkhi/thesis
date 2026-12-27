"""Sequential pilot generation. All paths in the manifest are dataset-relative."""

import argparse
import csv
import json
import logging
import random
import tomllib
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import numpy as np
from matplotlib.figure import Figure

from . import simulation
from .experiment import Experiment, finite
from .simulation import save_json


def design(spec: dict) -> dict[str, Experiment]:
    """Expand signed C-rates into linear knots in seconds and amperes."""
    if type(spec["seed"]) is not int:
        raise ValueError("Supply an integer seed")
    rates = list(spec["variable_rates"])
    random.Random(spec["seed"]).shuffle(rates)
    load, rest, ramp = (spec[k] for k in ("load_s", "rest_s", "ramp_s"))
    if not rates or not 0 < ramp < load / len(rates) or rest <= 0:
        raise ValueError("Invalid ramp, load or rest duration")
    cases = {}
    for name, row in spec["matrix"].items():
        cell, models, soc, temp, thermal, rate = row
        capacity = spec["capacity_ah"][cell]
        if not finite(capacity) or capacity <= 0 or not name.isidentifier():
            raise ValueError("Invalid case or capacity")
        levels = rates if rate == "shuffle" else [rate]
        width = load / len(levels)
        profile = []
        for i, level in enumerate(levels):
            amps = level * capacity
            start = i * width + (ramp if i else 0)
            profile.extend([[start, amps], [(i + 1) * width, amps]])
        profile.extend([[load + ramp, 0], [load + ramp + rest, 0]])
        for model in models:
            key = f"{name}_{model}"
            if key in cases or not key.isascii():
                raise ValueError("Duplicate or invalid case ID")
            cfg = Experiment(
                model,
                cell,
                thermal,
                soc,
                temp,
                temp,
                spec["sample_s"],
                profile,
                [],
                spec["solver"],
            )
            cfg.validate()
            cases[key] = cfg
    if not cases:
        raise ValueError("Empty matrix")
    return cases


def encode(cfg: Experiment) -> str:
    """Serialize this fixed schema of scalar fields, arrays and solver settings."""
    values = asdict(cfg)
    solver = values.pop("solver")
    lines = [f"{k} = {json.dumps(v, allow_nan=False)}" for k, v in values.items()]
    lines.append("[solver]")
    lines.extend(f"{k} = {v}" for k, v in solver.items())
    return "\n".join(lines) + "\n"


def inspect_trace(
    data: dict, cfg: Experiment, capacity: float, bounds: tuple, status: str
) -> dict:
    """Screen a single trace against the prescribed input and cell cutoffs."""
    issues = []
    required = {"time_s", "current_a", "voltage_v", "soc"}
    if cfg.thermal == "lumped":
        required.add("temperature_k")
    if not required.issubset(data):
        return {"issues": ["missing columns: " + str(sorted(required - set(data)))]}
    t = data["time_s"]
    if not t.size or any(
        v.shape != t.shape or not np.isfinite(v).all() for v in data.values()
    ):
        return {"issues": ["empty, unequal or non-finite columns"]}
    knots, amps = np.asarray(cfg.profile).T
    if t[0] != 0 or np.any(np.diff(t) <= 0) or t[-1] > knots[-1]:
        return {"issues": ["invalid time axis"]}
    grid = cfg.times()
    if status == "event":
        grid = np.append(grid[grid < t[-1] - 1e-8], t[-1])
    if grid.shape != t.shape or not np.allclose(t, grid, rtol=0, atol=1e-8):
        issues.append("duration or sampling")
    current = np.interp(t, knots, amps)
    if not np.allclose(data["current_a"], current, rtol=0, atol=1e-7):
        issues.append("current profile")
    # Integrate the prescribed piecewise-linear current exactly between knots.
    q = np.cumsum(np.diff(t) * (current[:-1] + current[1:]) / 2)
    ref = cfg.initial_soc - np.r_[0, q] / (3600 * capacity)
    error = float(np.max(np.abs(ref - data["soc"])))
    if error > 1e-4 or data["soc"].min() < 0 or data["soc"].max() > 1:
        issues.append("SOC range or charge balance")
    v = data["voltage_v"]
    if v.min() < bounds[0] - 1e-4 or v.max() > bounds[1] + 1e-4:
        issues.append("voltage outside cutoffs")
    if "temperature_k" in data:
        temp = data["temperature_k"]
        if temp.min() <= 0 or abs(temp[0] - cfg.initial_temperature_k) > 1e-4:
            issues.append("temperature initialization or range")
    ranges = {k: [float(x.min()), float(x.max())] for k, x in data.items()}
    return dict(
        issues=issues,
        ranges=ranges,
        samples=len(t),
        max_soc_error=error,
        cutoffs_v=bounds,
    )


def check_cell(cfg: Experiment, capacity: float) -> tuple:
    import pybamm

    values = pybamm.ParameterValues(cfg.parameter_set)
    if not np.isclose(values["Nominal cell capacity [A.h]"], capacity):
        raise ValueError("Review C-rate conversion against installed capacity")
    return tuple(float(values[k + " voltage cut-off [V]"]) for k in ("Lower", "Upper"))


def input_plot(cases: dict, path: Path) -> None:
    fig = Figure(figsize=(9, 6), layout="constrained")
    axes = fig.subplots(2, sharex=True)
    seen = []
    for cfg in cases.values():
        if cfg.profile in seen:
            continue
        seen.append(cfg.profile)
        t, amps = np.asarray(cfg.profile).T
        axis = axes[int(len(t) > 4)]
        label = (
            f"{cfg.parameter_set}   {amps[0]:g} A" if len(t) == 4 else "Seeded profile"
        )
        axis.plot(t, amps, label=label)
    for ax in axes:
        ax.set_ylabel("Current [A]")
        ax.axhline(0, color="gray", linewidth=0.6)
        ax.grid(alpha=0.2)
        if ax.lines[:-1]:
            ax.legend(ncol=2, fontsize=8)
    axes[0].set_title("Planned inputs only • identical profiles shown once")
    axes[-1].set_xlabel("Time [s]")
    fig.savefig(path)


def generate(path: Path, root: Path = Path("data/generated")) -> Path:
    raw = path.read_bytes()
    spec = tomllib.loads(raw.decode("utf-8-sig"))
    cases = design(spec)
    now = datetime.now(timezone.utc)
    out = root / (now.strftime("%Y%m%dT%H%M%SZ_") + uuid4().hex)
    out.mkdir(parents=True, exist_ok=False)
    logging.info("Dataset %s", out)
    (out / "dataset_config.toml").write_bytes(raw)
    for folder in ("figures", "configs", "trajectories", "source"):
        (out / folder).mkdir()
    for source in Path(__file__).parent.glob("*.py"):
        (out / "source" / source.name).write_bytes(source.read_bytes())
    for name in ("pyproject.toml", "uv.lock"):
        if Path(name).exists():
            (out / "source" / name).write_bytes(Path(name).read_bytes())
    meta = simulation.provenance()
    meta.update(seed=spec["seed"], created_utc=now.isoformat(), dataset_id=out.name)
    save_json(out / "metadata.json", meta)
    input_plot(cases, out / "figures/inputs.png")
    checks, groups, rows = {}, defaultdict(dict), []
    with (out / "manifest.csv").open("x", newline="", encoding="utf-8") as stream:
        for key, cfg in cases.items():
            case = key.rsplit("_", 1)[0]
            capacity = spec["capacity_ah"][cfg.parameter_set]
            config = out / f"configs/{key}.toml"
            config.write_text(encode(cfg), encoding="utf-8")
            directory = out / "trajectories" / key
            file = directory / "trajectory.csv"
            summary = {"status": "blocked", "solver_status": "not started"}
            start = perf_counter()
            try:
                bounds = check_cell(cfg, capacity)
                simulation.run(config, directory.parent, run_id=key)
            except Exception as exc:
                logging.error("%s: %s", key, exc)
                summary["error"] = f"{type(exc).__name__}: {exc}"
            if (directory / "summary.json").exists():
                summary = json.loads((directory / "summary.json").read_text())
            elapsed = perf_counter() - start
            check = {"issues": ["no usable solve"]}
            if summary["status"] in ("completed", "event"):
                try:
                    arr = np.genfromtxt(file, delimiter=",", names=True, ndmin=1)
                    data = {k: arr[k] for k in arr.dtype.names}
                    check = inspect_trace(
                        data, cfg, capacity, bounds, summary["status"]
                    )
                    if not check["issues"]:
                        groups[case][cfg.model] = data
                except (OSError, ValueError, TypeError) as exc:
                    check = {"issues": [str(exc)]}
            checks[key] = check
            row = dict(
                id=key,
                case=case,
                model=cfg.model,
                cell=cfg.parameter_set,
                soc0=cfg.initial_soc,
                temperature_k=cfg.initial_temperature_k,
                thermal=cfg.thermal,
                capacity_ah=capacity,
                config=f"configs/{key}.toml",
                file=f"trajectories/{key}/trajectory.csv" if file.exists() else "",
                status=summary["status"],
                solver_status=summary["solver_status"],
                termination=summary.get("termination"),
                error=summary.get("error"),
                wall_s=elapsed,
                passed=not check["issues"],
            )
            if not rows:
                writer = csv.DictWriter(stream, fieldnames=row.keys())
                writer.writeheader()
            writer.writerow(row)
            stream.flush()
            rows.append(row)
    differences = {}
    for case, traces in groups.items():
        if len(traces) < 2:
            continue
        simulation.plot(traces, out / f"figures/{case}.png")
        if "DFN" not in traces:
            continue
        ref = traces["DFN"]
        for model, data in traces.items():
            if model == "DFN":
                continue
            times, i, j = np.intersect1d(
                data["time_s"], ref["time_s"], return_indices=True
            )
            diff = data["voltage_v"][i] - ref["voltage_v"][j]
            differences[f"{case}_{model}"] = dict(
                shared_samples=len(times),
                rmse_v=float(np.sqrt(np.mean(diff**2))),
                max_abs_v=float(abs(diff).max()),
            )
    valid = [r for r in rows if r["passed"]]
    report = dict(
        attempted=len(rows),
        passed=len(valid),
        statuses=Counter(r["status"] for r in rows),
        coverage={
            k: Counter(r[k] for r in valid)
            for k in ("case", "model", "cell", "thermal")
        },
        mean_valid_wall_s=sum(r["wall_s"] for r in valid) / len(valid)
        if valid
        else None,
        checks=checks,
        versus_dfn=differences,
    )
    save_json(out / "validation_report.json", report)
    return out


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/pilot.toml"))
    out = generate(parser.parse_args().config)
    report = json.loads((out / "validation_report.json").read_text())
    logging.info("Statuses %s", report["statuses"])
    if report["passed"] != report["attempted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
