# Pilot study | 23 December 2026

## Question and evidence

Can the models resolve differences during a short load and subsequent recovery
under the same cell assumptions? This is a feasibility study. The 15 attempts
in `20261223T121726Z_c76dcb8b9fea4e6ca8a8dc1855a1bd0f` all stopped during
parameter preflight because PyBaMM was unavailable. Zero solves started.
There are no measured solver costs, cutoff frequencies, temperature or voltage
ranges, model rankings or physical validation results. No separate scientific
review file was found in the repository. The research log supplies the
existing cautions.

All 15 stored TOMLs parsed independently, had distinct IDs, 302 planned
samples and 120 s of final rest. Integrating their input currents assuming
no interruption gives nominal final SOC fractions from 0.449861 to 0.699861.
Both 1C baselines give 0.449861, while the seeded sequence gives 0.485694.
The two charge probes end at 0.505014 and 0.510028. Their small separation
limits conclusions about charge dynamics. These are input calculations only.

## Design

The default is 50% initial SOC, 25 °C initial and ambient, isothermal.
The following contrasts are provisional. SPMe is a single screening model
to limit the run count. No model is selected for future use.

| Cases | Count | Purpose |
|---|---:|---|
| Chen2020 and Ecker2015 at 1C, each with SPM, SPMe and DFN | 6 | Compare reductions within each cell under load and during recovery. |
| Chen2020 variable, all three models | 3 | Test identical sign reversals, ramps and rest using one shuffled sequence. |
| Chen2020 SPMe at 0.5C | 1 | Check sensitivity to halving the discharge load. |
| Chen2020 SPMe at −0.1C and −0.2C | 2 | Test charge sign and a doubling of moderate current. |
| Chen2020 SPMe at 75% SOC, 1C | 1 | Compare midpoint and upper quartile away from endpoints. |
| Ecker2015 SPMe at 20 °C, 1C | 1 | Shift both temperatures down 5 K for an equilibrated sensitivity check. |
| Chen2020 SPMe lumped at 1C | 1 | Inspect temperature evolution against the isothermal baseline. |

[Chen et al.](https://doi.org/10.1149/1945-7111/ab9050) motivate room-temperature
discharge and relaxation. The [LG M50 specification](https://www.dnkpower.com/wp-content/uploads/2019/02/LG-INR21700-M50-Datasheet.pdf#page=4)
lists 1.455 A standard charge. The planned 0.5 and 1 A magnitudes stay below
that value. The experiment is a partial constant-current probe, not a full
charging protocol. [Ecker et al.](https://doi.org/10.1149/2.0541509jes)
report pulse and 1C temperature studies. The mild 20 °C perturbation is an
interior sensitivity point, without claiming experimental agreement at 20 °C.
The article uses measured surface temperature, which cannot validate the
lumped heat balance here.

The [PyBaMM parameter sets](https://docs.pybamm.org/en/latest/source/api/parameters/parameter_sets.html)
represent different cells. Expected capacities are 5 Ah and 0.15625 Ah
respectively. The latter is a [scaled representation](https://www.aboutenergy.io/post/pybamm-parameter-sets)
of the Kokam cell. Preflight checks both against installed parameters.
1C therefore means 5 A and 0.15625 A respectively. Do not apply a 7.5 A
physical cell current to the scaled model. Across cells compare normalized
load sensitivity only.

At 1C, 180 s transfers 5% of nominal capacity before the final one-second
linear ramp. Rest captures early recovery without assuming equilibrium.
Six 30 s slots test transients with one-second ramps at changes. Seed
20261223 produces +1, −0.2, 0, +0.5, +0.5, −0.1 C. The adjacent equal
slots form one extended plateau. Sampling at one second captures ramp
endpoints, with adaptive integration between them.

## Interpretation and next decisions

Check all matched baselines before expanding coverage. Repeat with tighter
tolerances and finer mesh and sampling to isolate numerical differences.
DFN is a comparator, not experimental ground truth. If short charge probes
remain indistinguishable, consider duration-matched and throughput-matched
tests separately. Check temperature dependence against measured data before
varying initial and ambient temperatures independently.

Keep optional channels out of this pilot. Bulk OCV could separate changes in
equilibrium potential from relaxation. Reaction overpotential could help
explain load-dependent discrepancies but omits transport losses. Investigate
both in paired reruns if voltage residuals warrant it. A resistance feature
requires an agreed pulse protocol, sampling delay and SOC and temperature
controls. Heat generation becomes useful once thermal properties and cooling
conditions are supported by evidence.

Researcher approval is needed for target cells, acceptable error thresholds,
thermal boundary conditions, empirical reference data and any extension
toward cutoffs or higher rates. No production dataset is recommended yet.
