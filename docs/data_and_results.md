# Data And Results

## Active Data

| File | Meaning |
| --- | --- |
| `data/processed/run_matrix.csv` | Planned baseline combinations of family, grid, and AoA |
| `data/processed/case_registry.csv` | All known Flow360 case IDs and parent relationships |
| `data/processed/final_submission_case_selection.csv` | Locked source of truth for the 120 submitted conditions |
| `data/processed/final_submission_case_selection_metadata.json` | Lock version and generation metadata |
| `data/processed/lift_coefficients.csv` | Processed final coefficient summary for available cases |
| `data/reference/hlpw6_tc1/TC1_Pressure_Rows.xlsx` | Workshop pressure-row definition used by CPCF export |

Historical registry snapshots and partial summaries were removed from the Git
handoff. Git history and the active registry preserve the useful provenance.

The registry's `status` column records that each row was submitted and
registered; it is not a live cloud-status cache. Use
`scripts/operations/check_case_status.py` when current Flow360 state matters.

## Selected Histories

`outputs/convergence/csv/forces/` and `outputs/convergence/csv/residuals/`
contain exactly the paths referenced by the locked selection: 120 force files
and 120 residual files. They total about 78 MiB.

Each continuation CSV contains the history emitted by that cloud case. Full
histories are stitched using the parent chain and offsets recorded in the
validation package; do not concatenate files without that metadata.

## Curated Outputs

- `outputs/lift_coefficients/`: compact best-available summaries and plots.
- `outputs/external_comparison/`: selected public RANS and RANS/HRLES comparison
  products with provenance tables.
- `outputs/submission_validation/`: authoritative validation package.
- `outputs/volume_slices/`: AoA 15 rendered slice evidence and presentation.
- `outputs/run_submission/`: cloud-operation audit trail.

## Regenerable Outputs

The following are intentionally ignored:

- raw/extracted surface files
- raw/extracted volume files
- individual convergence plots
- broad comparison plot sweeps
- temporary presentation render directories
- cleanup inventories

Regenerate only the subset needed for a specific review. Do not force-add these
caches to Git.

## HRLES/DDES Data

`hrles/results/` retains the parent and continuation force/residual segments
behind the completed 7,000-step AoA 10-30 histories and 12,500-step AoA 35
history. `hrles/outputs/` retains compact reviewed plots, metrics, provenance,
and the editable history presentation.

The HRLES source workspace's 12+ GB of ParaView surface archives and raw
VTU/PVTU time sequences are excluded. Case IDs, render provenance, and recovery
instructions are in `hrles/config/flow360_cases.yaml` and
`hrles/HANDOFF_EXCLUSIONS.md`.
