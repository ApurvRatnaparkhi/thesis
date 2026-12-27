import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from battery_dynamics import simulation
from battery_dynamics.experiment import MODELS, PARAMETERS, THERMAL, Experiment

BASE = Path("configs/discharge.toml").read_text()


@pytest.mark.parametrize("name", ["charge", "discharge", "variable", "rest"])
def test_profile(name):
    config = Experiment.parse(Path(f"configs/{name}.toml").read_bytes())
    np.testing.assert_array_equal(config.times(), np.arange(121))


@pytest.mark.parametrize(
    "field,value",
    [
        ("model", "unknown"),
        ("initial_soc", 1.01),
        ("sample_s", 0),
        ("profile", [[0, 1], [0, 2]]),
        ("outputs", ["resistance"]),
        ("ambient_temperature_k", 300),
        ("outputs", ["heating_w"]),
        ("solver", {"rtol": -1, "atol": 0.1}),
    ],
)
def test_invalid(field, value):
    config = Experiment.parse(BASE.encode())
    setattr(config, field, value)
    with pytest.raises(ValueError):
        config.validate()


class FixtureSolution:
    t = np.array([0.0, 1.0, 1.5])
    termination = "event: Minimum voltage [V]"

    def __getitem__(self, key):
        values = {
            "Current [A]": [0.2] * 3,
            "Voltage [V]": [3.1, 3.0, 2.5],
            "Discharge capacity [A.h]": self.t * 0.2 / 3600,
        }
        return SimpleNamespace(entries=values[key])


def test_files_and_comparison(tmp_path, monkeypatch):
    def solve(**kwargs):
        assert kwargs["initial_soc"] == 0.5
        return FixtureSolution()

    monkeypatch.setattr(
        simulation,
        "build_simulation",
        lambda config: (
            SimpleNamespace(solve=solve, built_model=SimpleNamespace(variables={})),
            5.0,
        ),
    )
    path = tmp_path / "input.toml"
    runs = []
    for model in MODELS:
        path.write_text(BASE.replace("SPM", model))
        directory = simulation.run(path, tmp_path)
        runs.append(directory)
        assert (directory / "config.toml").read_bytes() == path.read_bytes()
        assert (directory / "figures/trajectory.png").stat().st_size
        assert (
            json.loads((directory / "metadata.json").read_text())["nominal_capacity_ah"]
            == 5
        )
        summary = json.loads((directory / "summary.json").read_text())
        assert summary["status"] == "event"
        assert summary["end_s"] == 1.5
        assert summary["final_soc"] == pytest.approx(0.5 - 0.3 / 18000)
        assert len((directory / "trajectory.csv").read_text().splitlines()) == 4
    comparison = simulation.compare(runs, tmp_path)
    assert (comparison / "comparison.png").stat().st_size
    (runs[0] / "config.toml").write_text(BASE.replace("Chen2020", "Ecker2015"))
    with pytest.raises(ValueError, match="differ"):
        simulation.compare(runs, tmp_path)


def test_solver_failure(tmp_path, monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("fixture failure")

    monkeypatch.setattr(
        simulation,
        "build_simulation",
        lambda config: (SimpleNamespace(solve=fail), 5.0),
    )
    with pytest.raises(RuntimeError, match="fixture failure"):
        simulation.run(Path("configs/rest.toml"), tmp_path)
    summary = json.loads(next(tmp_path.glob("*/summary.json")).read_text())
    assert summary["solver_status"] == summary["status"] == "failed"
    assert "fixture failure" in summary["error"]


def real_run(text, tmp_path):
    pytest.importorskip("pybamm")
    path = tmp_path / "experiment.toml"
    path.write_text(text)
    directory = simulation.run(path, tmp_path)
    data = np.genfromtxt(directory / "trajectory.csv", delimiter=",", names=True)
    return data, json.loads((directory / "summary.json").read_text())


@pytest.mark.integration
@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("parameters", PARAMETERS)
@pytest.mark.parametrize("thermal", THERMAL)
def test_compatibility(model, parameters, thermal, tmp_path):
    text = BASE.replace("SPM", model).replace("Chen2020", parameters)
    text = text.replace("isothermal", thermal).replace("120,", "10,")
    data, summary = real_run(text, tmp_path)
    assert summary["status"] == "completed"
    np.testing.assert_allclose(data["time_s"], np.arange(11))
    np.testing.assert_allclose(data["current_a"], 0.2)
    assert np.all((data["voltage_v"] > 2) & (data["voltage_v"] < 5))
    assert data["soc"][-1] < data["soc"][0]
    assert ("temperature_k" in data.dtype.names) == (thermal == "lumped")
    if thermal == "lumped":
        assert data["temperature_k"][0] == pytest.approx(298.15)


@pytest.mark.integration
def test_charge_and_rest(tmp_path):
    charge, _ = real_run(Path("configs/charge.toml").read_text(), tmp_path)
    np.testing.assert_allclose(charge["current_a"], -0.2)
    assert charge["soc"][-1] > charge["soc"][0]
    assert charge["voltage_v"][-1] > charge["voltage_v"][0]
    rest, _ = real_run(Path("configs/rest.toml").read_text(), tmp_path)
    tail = rest[rest["time_s"] >= 31]
    assert len(tail) == 90
    np.testing.assert_allclose(tail["current_a"], 0, atol=1e-10)
    np.testing.assert_allclose(tail["soc"], tail["soc"][0], atol=1e-6)


@pytest.mark.integration
def test_cutoff(tmp_path):
    text = BASE.replace("120,", "3000,").replace("0.2]", "5.0]")
    data, summary = real_run(text, tmp_path)
    assert summary["status"] == "event"
    assert "voltage" in summary["termination"].lower()
    assert data["time_s"][-1] == summary["end_s"] < 3000


@pytest.mark.integration
def test_optional(tmp_path):
    text = BASE.replace("isothermal", "lumped").replace(
        "[]", '["bulk_ocv_v", "reaction_overpotential_v", "heating_w"]'
    )
    data, _ = real_run(text, tmp_path)
    assert data["bulk_ocv_v"][0] > data["voltage_v"][0]
    assert np.isfinite(data["heating_w"]).all()


@pytest.mark.integration
def test_variable_comparison(tmp_path):
    profile = Path("configs/variable.toml").read_text()
    knots = np.array(Experiment.parse(profile.encode()).profile)
    for model in MODELS:
        data, _ = real_run(profile.replace("SPM", model), tmp_path)
        expected = np.interp(data["time_s"], *knots.T)
        np.testing.assert_allclose(data["current_a"], expected, atol=1e-9)
    runs = [p.parent for p in tmp_path.glob("*/summary.json")]
    assert (simulation.compare(runs, tmp_path) / "comparison.png").is_file()
