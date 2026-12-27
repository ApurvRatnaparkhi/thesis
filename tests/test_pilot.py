import csv
import json
import tomllib
from pathlib import Path

import numpy as np
import pytest

from battery_dynamics import pilot
from battery_dynamics.experiment import Experiment

CONFIG = Path("configs/pilot.toml")


def test_design():
    spec = tomllib.loads(CONFIG.read_text())
    cases = pilot.design(spec)
    assert len(cases) == 15
    assert cases == pilot.design(spec)
    for cfg in cases.values():
        assert Experiment.parse(pilot.encode(cfg).encode()) == cfg
        assert cfg.profile[-2:] == [[181, 0], [301, 0]]
    assert cases["variable_SPM"].profile == cases["variable_DFN"].profile
    assert cases["chen_SPM"].profile[0][1] == 5.0
    assert cases["ecker_SPM"].profile[0][1] == 0.15625
    spec["seed"] += 1
    assert cases["variable_SPM"] != pilot.design(spec)["variable_SPM"]
    spec["ramp_s"] = 0
    with pytest.raises(ValueError):
        pilot.design(spec)


def test_screen_event_and_corruption():
    cfg = pilot.design(tomllib.loads(CONFIG.read_text()))["chen_SPM"]
    t = np.array([0, 1, 1.3])
    data = dict(
        time_s=t,
        current_a=np.full(3, 5.0),
        voltage_v=np.array([3.5, 3.0, 2.5]),
        soc=0.5 - t / 3600,
    )

    def issues(status="event"):
        return pilot.inspect_trace(data, cfg, 5, (2.5, 4.2), status)["issues"]

    assert not issues()
    assert issues("completed")
    data["current_a"][0] = -5
    data["soc"][1] = 1.2
    data["voltage_v"][1] = 4.6
    assert len(issues()) == 3
    data["soc"][0] = np.nan
    assert "non-finite" in issues()[0]
    del data["soc"]
    assert "missing" in issues()[0]


def test_batch(tmp_path, monkeypatch):
    def check(cfg, capacity):
        if cfg.parameter_set == "Ecker2015":
            raise ValueError("fixture capacity mismatch")
        return (2.5, 4.2)

    def fake(path, root, run_id):
        folder = root / run_id
        folder.mkdir()
        if not run_id.startswith("chen_"):
            pilot.save_json(
                folder / "summary.json",
                dict(status="failed", solver_status="failed", error="test"),
            )
            raise RuntimeError("test")
        (folder / "trajectory.csv").write_text(
            "time_s,current_a,voltage_v,soc\n0,5,3,0.5\n1,5,2.5,0.499722222\n"
        )
        pilot.save_json(
            folder / "summary.json",
            dict(status="event", solver_status="event", termination="event: test"),
        )

    monkeypatch.setattr(pilot, "check_cell", check)
    monkeypatch.setattr(pilot.simulation, "run", fake)
    out = pilot.generate(CONFIG, tmp_path)
    report = json.loads((out / "validation_report.json").read_text())
    assert report["statuses"] == {"blocked": 4, "event": 3, "failed": 8}
    assert report["passed"] == 3
    assert report["versus_dfn"]["chen_SPM"]["rmse_v"] == 0
    assert (out / "figures/chen.png").is_file()
    with (out / "manifest.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len({r["id"] for r in rows}) == 15
    assert all((out / r["config"]).is_file() for r in rows)
    assert sum(bool(r["file"]) for r in rows) == 3
