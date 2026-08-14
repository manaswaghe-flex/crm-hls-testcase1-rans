# CRM-HLS HRLES/DDES Temporal-Convergence Package

This package assesses the existing fixed-angle, time-accurate F2_D HRLES/DDES
histories at AoA 10, 15, 20, 25, 30, and 35 degrees. It is paper-guided but
does not claim dynamic-stall convergence, formal temporal order, or inner
residual convergence where the required evidence is absent.

## Interpretation

- `01_full_histories/`: complete unsmoothed CL, CD, and corrected CMy histories.
- `02_running_statistics/`: cumulative and 0.5-CT running statistics.
- `03_averaging_window_convergence/`: terminal-window mean sensitivity and autocorrelation-adjusted uncertainty.
- `04_block_stationarity/`: consecutive 0.5-CT and 1-CT mean/RMS diagnostics.
- `05_frequency_content/`: Welch spectra and defensible phase-folded cycles only.
- `06_inner_subiteration_convergence/`: partial coefficient and nonlinear-residual endpoint evidence; every inner subiteration is unavailable.
- `07_time_step_convergence/`: audit showing that only one physical dt is available.
- `08_surface_statistics/`: surface-file audit and explicit unsupported-window records.
- `09_presentation_figures/`: compact comparison and dashboard figures.
- `csv/`: clean physical histories and numerical metrics.

All pitching moments are corrected exactly once from the historical 72-inch
reference length to the required 30-inch MAC using `CMy_corrected = CMy_raw * 2.4`.
Raw files are never modified.

## Reproduction

```bash
python scripts/analyze_hrles_temporal_convergence.py --output-root outputs/hrles_temporal_convergence --aoa 10 15 20 25 30 35 --nominal-grid F2_D --reporting-window-ct 3.0 --block-lengths-ct 0.25 0.5 1.0 --overwrite
```

The analysis requires numpy, pandas, scipy, matplotlib, PyYAML, and Pillow.
