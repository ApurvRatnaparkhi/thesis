"""Configuration and physical quantities for single-cell experiments."""

import math
import tomllib
from dataclasses import dataclass

import numpy as np

MODELS = ("SPM", "SPMe", "DFN")
PARAMETERS = ("Chen2020", "Ecker2015")
THERMAL = ("isothermal", "lumped")
OPTIONAL = {
    "bulk_ocv_v": "Bulk open-circuit voltage [V]",
    "reaction_overpotential_v": "X-averaged reaction overpotential [V]",
    "heating_w": "Total heating [W]",
}


def finite(value: object) -> bool:
    return type(value) in (float, int) and math.isfinite(value)


@dataclass #this is a wrapper
class Experiment:
    model: str
    parameter_set: str
    thermal: str
    initial_soc: float
    initial_temperature_k: float
    ambient_temperature_k: float
    sample_s: float
    profile: list[list[float]]
    outputs: list[str]
    solver: dict[str, float]

    @classmethod
    def parse(cls, raw: bytes) -> "Experiment":
        """Require all settings so the original TOML records effective inputs."""
        config = cls(**tomllib.loads(raw.decode("utf-8-sig")))
        config.validate()
        return config

    def validate(self) -> None:
        if self.model not in MODELS or self.parameter_set not in PARAMETERS:
            raise ValueError("Unknown model or parameter set")
        if self.thermal not in THERMAL:
            raise ValueError("Expected isothermal or lumped")
        if not finite(self.initial_soc) or not 0 <= self.initial_soc <= 1:
            raise ValueError("Initial SOC must be a fraction in [0, 1]")
        if not isinstance(self.solver, dict) or set(self.solver) != {"rtol", "atol"}:
            raise ValueError("Specify IDAKLU rtol and atol")
        positive = (
            self.initial_temperature_k,
            self.ambient_temperature_k,
            self.sample_s,
            *self.solver.values(),
        )
        if not all(finite(v) and v > 0 for v in positive):
            raise ValueError("Temperatures, sampling and tolerances must be positive")
        if self.thermal == "isothermal":
            if self.initial_temperature_k != self.ambient_temperature_k:
                raise ValueError("Isothermal experiments require equal temperatures")
            if "heating_w" in self.outputs:
                raise ValueError("Select lumped thermal for heat generation")
        if not isinstance(self.outputs, list) or not all(
            isinstance(key, str) and key in OPTIONAL for key in self.outputs
        ):
            raise ValueError(f"Optional outputs are {list(OPTIONAL)}")
        if not isinstance(self.profile, list) or len(self.profile) < 2:
            raise ValueError("Supply at least two profile knots")
        previous = -1
        for knot in self.profile:
            if (
                not isinstance(knot, list)
                or len(knot) != 2
                or not all(map(finite, knot))
            ):
                raise ValueError("Expected finite [time_s, current_a] pairs")
            if knot[0] <= previous:
                raise ValueError("Profile times must increase strictly")
            previous = knot[0]
        if self.profile[0][0] != 0:
            raise ValueError("Start profile at zero seconds")

    def times(self) -> np.ndarray:
        """Include knots and endpoint even between regular samples."""
        knots = np.array(self.profile, dtype=float)[:, 0]
        grid = np.arange(0, knots[-1], self.sample_s)
        for t in knots:
            near = np.isclose(grid, t, rtol=0, atol=4 * math.ulp(float(t)))
            grid[near] = t
        return np.union1d(grid[grid < knots[-1]], knots)


def build_simulation(config: Experiment) -> tuple:
    """Use native model equations and a linear current input in amperes."""
    import pybamm

    config.validate()
    constructor = getattr(pybamm.lithium_ion, config.model)
    model = constructor(options={"thermal": config.thermal})
    parameters = pybamm.ParameterValues(config.parameter_set)
    times, amps = np.asarray(config.profile, dtype=float).T
    current = pybamm.Interpolant(times, amps, pybamm.t, interpolator="linear")
    parameters.update(
        {
            "Initial temperature [K]": config.initial_temperature_k,
            "Ambient temperature [K]": config.ambient_temperature_k,
            "Current function [A]": current,
        }
    )
    solver = pybamm.IDAKLUSolver(**config.solver)
    simulation = pybamm.Simulation(model, parameter_values=parameters, solver=solver)
    return simulation, float(parameters["Nominal cell capacity [A.h]"])


def extract(solution, config: Experiment, capacity_ah: float) -> dict[str, np.ndarray]:
    """Read scalar traces only at returned times, including any cutoff."""
    times = np.asarray(solution.t)
    if (
        times.ndim != 1
        or not times.size
        or times[0] != 0
        or not np.all(np.isfinite(times) & (times <= config.profile[-1][0]))
        or np.any(np.diff(times) <= 0)
    ):
        raise ValueError("Invalid solution time axis")
    names = {
        "current_a": "Current [A]",
        "voltage_v": "Voltage [V]",
        "discharge_ah": "Discharge capacity [A.h]",
    }
    if config.thermal == "lumped":
        names["temperature_k"] = "Volume-averaged cell temperature [K]"
    names.update({key: OPTIONAL[key] for key in config.outputs})
    data = {"time_s": times}
    for key, name in names.items():
        values = np.asarray(solution[name].entries)
        if values.shape != times.shape or not np.isfinite(values).all():
            raise ValueError(f"Expected a finite scalar per time for {name}")
        data[key] = values
    if not math.isfinite(capacity_ah) or capacity_ah <= 0:
        raise ValueError("Invalid nominal capacity")
    discharge = data.pop("discharge_ah")
    data["soc"] = config.initial_soc - (discharge - discharge[0]) / capacity_ah
    return data
