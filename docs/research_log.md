# Research log

For each entry, record the date, question, decision and rationale, assumptions,
evidence or findings, links to sources and runs, and remaining questions.

## 2026-12-23 — Development baseline

Use Python 3.11 for initial development. The installed 3.11.9 interpreter
falls within the [PyBaMM 25.10.2 range](https://pypi.org/project/pybamm/25.10.2/).
This checks declared compatibility only. Recheck dependencies when selecting
a simulator release.

Which cell and operating conditions should the trajectories represent?
Which model and parameter set have evidence supporting that range?
What observations will support independent validation?

## 2026-12-23 — Initial offline simulation workflow

Question — Can short controlled inputs support comparisons among SPM, SPMe
and DFN using the same cell parameters?

The candidate matrix crosses those models with Chen2020 and Ecker2015,
each under isothermal and lumped conditions. Use the same cell, initial
state, boundary conditions, profile and tolerances within a comparison.
The examples use modest absolute currents for smoke tests only.
PyBaMM 25.10.2 is a provisional software target. See the
[experiment guide and references](../README.md#physical-interpretation).

For inspection, keep linear current knots explicit and use nominal-capacity
coulomb counting alongside terminal voltage. Preserve event endpoints.
Do not infer intrinsic resistance from a voltage/current ratio. Establish
a measurement protocol before choosing a resistance feature.

Local software tests exercised validation, fixture-based event and failure
handling, CSV storage and comparison plotting. Registry access blocked
dependency resolution. No PyBaMM results or compatibility claims are
available yet. Run the integration group before making model comparisons.
Verify signs, event endpoints, thermal inputs, SOC basis and optional
variable definitions against the installed release. Investigate convergence
and compare against independent measurements before scientific use.

## 2026-12-23 — Pilot preflight

The [pilot study](pilot.md) compares matched reductions within two cells and
screens rates, rest, temperature and initial SOC. Seed 20261223 yielded 15
independent configurations. All 15 were blocked before solving because
PyBaMM was absent and uv could not reach the registry. Input integrals and
fixture-based tests support the workflow only. Resolve dependencies and check
the integration matrix before drawing conclusions. Keep optional outputs
and larger sweeps pending review.
