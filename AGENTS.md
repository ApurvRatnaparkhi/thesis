## Project context

This repository supports a research thesis on battery dynamics modelling using Neural Ordinary Differential Equations (Neural ODEs).

The broader research direction is:

1. Generate physically meaningful synthetic battery trajectories using established battery simulation models.
2. Develop a controlled Neural ODE representation of battery dynamics.
3. Investigate optimal control and model predictive control (MPC) using the learned dynamics.
4. Potentially support electric vehicle charging and fleet scheduling applications in future work.

The immediate focus is exclusively on battery simulation, experimentation and synthetic data generation. Do not prematurely implement downstream components.

## Development philosophy

- Prefer simple, readable and maintainable solutions.
- Follow conventional Python project structures.
- Develop incrementally and refactor when actual complexity justifies it.
- Avoid unnecessary abstractions, design patterns and dependencies.
- Keep scientific assumptions separate from software implementation.
- Do not treat provisional research choices as final decisions.
- Challenge questionable scientific assumptions rather than silently implementing them.
- Prefer established, validated scientific libraries over reimplementing existing numerical models.

## Repository layout

Use the following general conventions:

- `src/`: reusable Python implementation.
- `tests/`: automated tests.
- `configs/`: experiment and simulation configurations.
- `docs/`: research decisions, methodology and technical documentation.
- `data/`: datasets and associated documentation.
- `outputs/`: generated experiment results, figures and logs.
- `README.md`: installation, usage and project overview.
- `pyproject.toml`: package configuration and dependencies.

Start with a small number of modules. Introduce subpackages only when justified.

## Environment and commands

Prefer an isolated Python virtual environment and standard Python packaging.

Expected development commands, once the repository is configured:

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

Document the environment activation commands and any platform-specific requirements in the README.

Verify dependency compatibility rather than assuming that the latest versions work together.

## Coding conventions

- Follow PEP 8.
- Use snake_case for functions, variables and module names.
- Use PascalCase for classes.
- Prefer descriptive names over unnecessary abbreviations.
- Use type hints for public functions and important interfaces.
- Document scientific functions, equations, assumptions and units.
- Use pathlib for filesystem paths.
- Avoid hardcoded absolute paths.
- Separate computational logic from plotting, file I/O and experiment orchestration where practical.
- Use logging rather than excessive print statements.
- Do not silently suppress exceptions or warnings.

## Scientific conventions

- Explicitly document physical units and sign conventions.
- Prefer SI units internally unless a justified domain convention applies.
- Include units in exported physical variable names where practical, such as `time_s`, `current_a`, `voltage_v` and `temperature_k`.
- Distinguish model inputs, internal states, observable outputs and derived quantities.
- Distinguish simulation-generated quantities from experimentally measured quantities.
- Do not introduce physically unjustified approximations merely for implementation convenience.
- Cite relevant literature and official documentation when making significant scientific decisions.

## Reproducibility

Every meaningful simulation or dataset generation run should preserve sufficient information to reproduce it, including where applicable:

- Model name and options.
- Parameter set and modifications.
- Initial and boundary conditions.
- Input profile.
- Solver settings.
- Sampling settings.
- Random seed.
- Relevant software versions.
- Git revision and whether the working tree was modified.
- Run status and termination reason.

Do not silently overwrite previous experimental results.

Preserve trajectory boundaries and identities. Do not concatenate independent simulations in a way that loses their provenance.

## Testing and validation

- Write tests alongside new functionality.
- Keep routine tests small and reasonably fast.
- Separate software correctness from numerical correctness and scientific validity.
- Test invalid configurations and failure cases.
- Never fabricate successful test results.
- Report tests that could not be executed.
- Passing software tests alone does not establish physical validity.

## Battery simulation gotchas

- Verify the current sign convention of the simulation library. PyBaMM conventionally uses positive current for discharge and negative current for charge.
- Do not confuse terminal voltage with open-circuit voltage.
- Do not assume internal resistance has a unique definition across battery models.
- Do not interpret isothermal temperature outputs as dynamically predicted temperature.
- Parameter sets represent specific cells and experimental assumptions, not necessarily an entire battery chemistry.
- Distinguish solver integration steps from exported sampling intervals.
- Preserve physical termination events such as voltage cutoffs.
- Do not silently extrapolate beyond a valid simulation interval.
- Check units, initial conditions and model compatibility before comparing models.

## Security and repository safety

- Never commit secrets, credentials, API keys, private keys or `.env` files.
- Do not commit virtual environments, caches or large generated datasets.
- Do not upload research data to external services without explicit permission.
- Do not execute untrusted downloaded code or deserialize untrusted pickle files.
- Do not perform destructive Git operations or overwrite user changes without permission.
- Do not add a software or data license without approval from the repository owner.

## Agent workflow

Before implementing a substantial task:

1. Inspect the existing repository and relevant documentation.
2. Identify assumptions, ambiguities and potential problems.
3. Propose a concise implementation plan.
4. Implement only the requested scope.
5. Run relevant tests and validation checks.
6. Summarize changes, decisions, limitations and unresolved questions.

Ask for clarification when a decision materially affects the scientific methodology or long-term architecture. Make reasonable, reversible implementation decisions independently.

Keep documentation consistent with the actual implementation.
