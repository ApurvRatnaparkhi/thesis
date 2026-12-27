# Battery dynamics

Run short, offline synthetic single-cell experiments for a battery dynamics
thesis. Model and parameter choices remain exploratory. See the
[roadmap](docs/roadmap.md) and [research log](docs/research_log.md).

## Setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run
these commands from the repository root. The first sync needs registry access
or a populated cache. It creates the lockfile and manages the editable package,
pytest and Ruff in `.venv`. Keep the resolved `uv.lock` under version control
and use `uv sync --locked` once it exists.

```sh
uv sync
uv run python -m battery_dynamics.simulation --config configs/discharge.toml
```

The Python pin selects 3.11. On Windows, if uv is missing from PATH, use
`& "$HOME\.local\bin\uv.exe" sync` in PowerShell. Activation is optional
with uv. For direct Python commands use `.\.venv\Scripts\Activate.ps1`
in PowerShell or `source .venv/bin/activate` in a POSIX shell.
For disconnected operation after setup, use `uv run --offline --locked`.
To disable PyBaMM telemetry before running, set
`$env:PYBAMM_DISABLE_TELEMETRY="true"` or
`export PYBAMM_DISABLE_TELEMETRY=true`.

## Configure an experiment

Copy any of [discharge](configs/discharge.toml), [charge](configs/charge.toml),
[rest](configs/rest.toml) or [variable](configs/variable.toml). Edit the copy
and pass its path to `--config`. All fields are required.

- Choose `model` from `SPM`, `SPMe`, `DFN` and `parameter_set` from
  `Chen2020`, `Ecker2015`. Switching sets changes the cell, including nominal
  capacity. Equal amperes can represent different C-rates.
- Set `initial_soc` between 0 and 1. Temperatures are in kelvin.
  Use equal initial and ambient temperatures for `isothermal`.
  Choose `lumped` for one evolving cell temperature with constant ambient.
- Supply increasing `[time_s, current_a]` pairs beginning at zero.
  Positive current discharges and negative current charges. Current varies
  linearly between knots. Repeat a current for a plateau. The rest example
  ramps down over one second and holds zero from 31 to 120 s. For pure rest
  use `profile = [[0, 0], [120, 0]]`. Change the final time to set duration.
- `sample_s` sets requested output spacing. Profile knots and the final
  point are included. IDAKLU uses adaptive internal steps and stops at
  knots. Adjust relative and absolute tolerances under `[solver]`.
- To request all optional channels, set these **before** `[solver]` in the
  existing configuration, replacing the corresponding fields.

```toml
thermal = "lumped"
outputs = ["bulk_ocv_v", "reaction_overpotential_v", "heating_w"]
```

## Inspect and compare

Each invocation with a valid configuration logs a new directory under
`outputs/runs/`. Inspect `summary.json` first for completion, event or
failure, termination reason and elapsed seconds. The directory preserves
`config.toml`, `metadata.json` with versions, capacity and Git state,
`trajectory.csv` and `figures/trajectory.png`. Failed runs may lack some
files and exit with an error. CSV keeps short traces readable with standard
tools. Use [data/](data/README.md) for curated datasets.

Run the same input twice changing only the model. Substitute the logged
directories in this command.

```sh
uv run python -m battery_dynamics.simulation --compare outputs/runs/RUN_A outputs/runs/RUN_B
```

The comparison checks matching settings and software versions, saves source
paths and a PNG under `outputs/comparisons/`, and preserves each trajectory's
own endpoint. Check Git revisions and dirty trees separately.

## Physical interpretation

The [simulation API](https://docs.pybamm.org/en/v25.10.2/source/api/simulation.html)
initializes electrode concentrations from the specified SOC. Each row gives
simulation time in seconds, applied current in amperes, terminal voltage
(`Voltage [V]`) and a derived nominal-capacity SOC fraction.

`soc(t) = initial_soc - (Q_dis(t) - Q_dis(0)) / Q_nom`

Here Q_dis is PyBaMM's signed discharge capacity in Ah and Q_nom comes
from the chosen set in Ah. This coulomb count can differ from an electrode
stoichiometry or usable-capacity estimate. Values are left unclipped.
A physical voltage event can end the trace before nominal depletion.

- `temperature_k` is the volume-averaged cell temperature for lumped runs only.
- `bulk_ocv_v` is the difference of bulk electrode equilibrium potentials.
  It can differ from the loaded terminal voltage and surface OCV.
- `reaction_overpotential_v` is the signed difference of through-thickness
  averaged electrode reaction overpotentials. Other losses contribute to
  terminal voltage too.
- `heating_w` requests total cell heat generation in watts for lumped runs.
  This is a power, distinct from heat lost to ambient.
- See PyBaMM's [voltage and resistance definitions](https://docs.pybamm.org/en/stable/_modules/pybamm/models/full_battery_models/base_battery_model.html).
  The resistance based on terminal voltage and current describes a load.
  Local ECM resistance uses bulk OCV minus terminal voltage and local current,
  depends on operating history and is undefined at rest even if software
  returns zero. Neither is exported as intrinsic internal resistance.

The [parameter catalogue](https://docs.pybamm.org/en/latest/source/api/parameters/parameter_sets.html)
and model source may describe other versions. Check `diagnostic_names_present`
in metadata for names in the built model. Missing requested channels fail
explicitly. The 12 model, parameter and thermal combinations await runtime
verification with PyBaMM 25.10.2. Numerical success alone cannot establish
physical accuracy or the validity of cell-specific thermal parameters.

## Development

```sh
uv run pytest -m "not integration"
uv run pytest -m integration -v -rs
uv run ruff check .
uv run ruff format --check .
```

Use `uv run pytest` for both groups and `uv run ruff format .` to format.
Integration tests exercise the compatibility matrix, charging, rest, voltage
cutoff, optional channels and matched variable-current comparisons. Review
skips and failures before using any combination for research.

## Sequential pilot study

See the [design and pilot report](docs/pilot.md) and [schema](data/README.md).
From the repository root with registry access, run

```sh
uv sync
uv run --locked pytest -m integration -v -rs
uv run --locked python -m battery_dynamics.pilot --config configs/pilot.toml
```

With a synchronized environment and lockfile, add `--offline` after
`uv run` for offline execution. Inspect the logged dataset directory under
`data/generated/`. To repeat a batch, supply its archived dataset_config.toml.
The command creates a new ID and exits nonzero if any case is blocked, fails
or has validation issues. Review event endpoints separately.
