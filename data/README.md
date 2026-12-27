# Datasets

Keep reusable datasets here. Label measured and simulated data separately.
Document source, units, sign conventions, trajectory IDs and boundaries,
and any transformations. Link synthetic datasets to their originating runs.
Assign a new version when data change. Git ignores local datasets.

## Pilot schema

Each data/generated/<dataset_id>/ contains the input dataset_config.toml,
metadata.json (seed, creation time, versions, Git state), source snapshots,
configs/<id>.toml and manifest.csv. CSV permits direct inspection at this scale.
Use the dataset ID and trajectory ID together as the unique key.

Each manifest row gives the case, model, cell, initial SOC fraction, common
initial and ambient temperature in K, thermal option, nominal Ah, relative
config and trajectory paths, status, solver status, termination, error,
wall time in seconds and validation flag. Blank file means no trajectory.
Blocked means execution could not start. Failed includes solver or reporting
errors. Event means a solver event ended the trace. Review the reason even
if the trace passed screening. Wall time includes preflight, solving and
run reporting, excluding dataset validation. Blocked times measure overhead.

Each started case has its own trajectories/<id>/ run folder. See the
[variable definitions](../README.md#physical-interpretation). CSV columns
are time_s, current_a (positive discharge), voltage_v (terminal), soc
(nominal charge fraction), and temperature_k only for lumped runs.
Rows are simulated samples. Keep separate trajectories independent.

validation_report.json contains counts, screened coverage, per-trace issues,
ranges, sample counts, voltage limits, maximum nominal charge discrepancy,
mean wall time of accepted attempts and voltage differences at exact common
times versus DFN. Figures show planned inputs and matched successful traces.
No interpolation extends beyond a termination.

Provisional software screens require finite aligned samples, increasing time,
planned grid within 1e-8 s including any event endpoint, input agreement
within 1e-7 A, nominal SOC in [0,1] and agreement within 1e-4 fraction,
cell cutoffs within 1e-4 V, positive Kelvin and initial temperature agreement
within 1e-4 K. These checks detect inconsistencies. Review subsequent thermal
drift and recovery visually against cell-specific evidence.
