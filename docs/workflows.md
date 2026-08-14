# Workflow Guide

Run commands from the repository root after activating `.flow_env`.

## Safety Classes

- **Local/read-only:** reads local CSVs and produces local analysis.
- **Cloud read:** queries or downloads from an existing Flow360 case.
- **Cloud write:** creates projects, cases, forks, or registry entries.

Always inspect `--help` before a cloud command. Never test a submission command
by omitting arguments and hoping it is a dry run.

## Repository Validation

```bash
make check
```

This runs Black in check mode, compiles every active Python file, and executes
the unit tests.

## Status And Registry

Cloud read:

```bash
python scripts/operations/check_case_status.py --case-name CASE_NAME
python scripts/operations/register_cloud_cases_auto.py --help
```

Cloud write:

```bash
python scripts/operations/register_manual_case.py --help
```

The registry is `data/processed/case_registry.csv`. Preserve case names and
parent IDs because the continuation chain is required for stitched histories.

## Submission And Continuation

Cloud write:

```bash
python scripts/operations/submit_cases.py --help
python scripts/operations/submit_aoa_chain.py --help
python scripts/operations/submit_family_chain.py --help
python scripts/operations/submit_fork_from_case.py --help
```

Use the generic fork command for one-off extensions. Record every child case in
the registry and add a CSV/TXT record under `outputs/run_submission/`.

## Pull And Analyze Histories

Cloud read and local write:

```bash
python scripts/plotting_analysis/plot_convergence_histories.py --help
python scripts/plotting_analysis/collect_lift_coeffs.py
```

The handoff retains only histories referenced by the locked selection. A new
selection may require downloading additional histories first.

## Build Validation Evidence

Local/read-only when all referenced histories and public data are present:

```bash
python scripts/plotting_analysis/build_submission_validation_package.py \
  --selection-lock data/processed/final_submission_case_selection.csv \
  --overwrite
```

External public HLPW6 comparisons require a separate clone of `HLPW6-TC1` and
the script's `--public-root` option.

## Export HLPW6 Files

Local write:

```bash
python scripts/export/export_hlpw6_fm_dat.py --help
python scripts/export/export_hlpw6_gridconvergence_fm_dat.py --help
python scripts/export/export_hlpw6_nominalgrid_iterative_dat.py --help
python scripts/export/export_hlpw6_nominalgrid_cpcf_dat.py --help
```

Export into staging first. Compare checksums and diagnostics before replacing
anything under `outputs/hlpw6_submission/`.

## Surface And Volume Visualization

Cloud read:

```bash
python scripts/operations/export_surface_outputs.py --help
```

Local ParaView rendering:

```bash
pvpython scripts/plotting_analysis/render_aoa15_d_grid_volume_slices_paraview.py --help
```

Raw archives and extracted VTK files are intentionally ignored. Curated PNGs,
manifests, and the final presentation are tracked.

## HRLES/DDES Workflow

The HRLES mini-workspace has its own path-stable tools and case configuration:

```bash
# Local analysis only.
python hrles/scripts/analyze_hrles_temporal_convergence.py --help
python hrles/scripts/plot_hrles_best_available_force_histories.py --help

# Local export into an explicit staging path.
python hrles/scripts/export_hlpw6_hybrid_fm_dat.py --help

# Cloud continuation. Always inspect and use --dry-run first.
python hrles/scripts/fork_unsteady_extend_cases.py --help

# Inspect the local-only result-rebuild option without a Flow360 query.
python hrles/scripts/pull_new_results_and_regenerate_plots.py \
  --local-results-only --help
```

`hrles/scripts/run_unsteady_ddes_400tpc_meters_3500steps.py` submits cases as
soon as it is executed and has no dry-run mode. It is retained to document the
base numerical setup, not as a smoke-test command.

The HRLES hybrid FM file is not locked. Export to a temporary or staging path,
review its diagnostics and temporal window, and only then consider replacing
the historical draft.
