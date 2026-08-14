# HRLES Retained Results

This directory contains the compact source data needed to reconstruct the
completed HRLES history analysis.

- `total_forces_aoa_*_case-*.csv`: 13 parent/continuation force segments used
  by the 7,000-step and 12,500-step stitched histories.
- `nonlinear_residuals_aoa_*_case-*.csv`: 13 matching residual segments.
- `unsteady_total_forces_all_aoa.csv`: aggregate of the longest completed
  continuation segment available for each AoA when the snapshot was built. It
  retains pressure and skin-friction force components for FM export.
- `unsteady_total_forces_summary.csv`: compact case summary.
- `FM_summary_last3ct.csv`, `hrles_errorbar_stats_last3ct.csv`, and the plot-data
  CSVs: selected last-3-CT and RANS-comparison tables.
- `plots/`: six compact RANS-vs-HRLES comparison plots.

Raw files retain Flow360's original CMy normalization. Derived and submitted
CMy values use the 2.4 correction documented in `scripts/cmy_normalization.py`.

The large surface/volume payloads are not retained. Recover them from Flow360
using the project and case IDs in `config/flow360_cases.yaml`.
