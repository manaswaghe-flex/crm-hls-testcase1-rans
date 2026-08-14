# CRM-HLS / HLPW6 Test Case 1 RANS And HRLES/DDES

Flow360 workflow, provenance data, and submission-validation evidence for the
CRM High-Lift / HLPW6 Test Case 1 RANS and HRLES/DDES studies.

The repository covers four grid families at angles of attack from 10 to 35
degrees. It includes case submission and continuation tools, the active cloud
case registry, the locked submission selection, selected force and residual
histories, HLPW6 exporters, validation plots, FlowViz images, and presentation
material.

The RANS package is the reviewed, locked submission-validation workflow. The
separate [`hrles/`](hrles/README.md) mini-workspace contains the scale-resolving
case chains, completed histories, temporal-convergence evidence, visualization,
and follow-on run ledger needed to continue the HRLES study.

## Start Here

1. Read [the handoff note](docs/handoff.md) for the current technical state and
   known limitations.
2. Read [the workflow guide](docs/workflows.md) before running a script. It
   distinguishes local analysis from commands that create or query Flow360
   resources.
3. Read [the data and results guide](docs/data_and_results.md) before replacing
   a CSV or regenerating an output.
4. Read [the submission guide](docs/submission.md) before changing any HLPW6
   `.dat` file.
5. Read [the handoff validation](docs/handoff_validation.md) for the checks run
   immediately before publication.
6. Read [the HRLES handoff](hrles/README.md) before using any hybrid result or
   running a cloud-capable HRLES script.

## Quick Setup

Python 3.12 is the currently validated interpreter.

```bash
python3.12 -m venv .flow_env
source .flow_env/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
make check
```

ParaView is a separate system dependency. `pvpython` or `pvbatch` is required
only for the volume-slice rendering workflow.

Flow360 commands also require valid local Flow360 credentials. Credentials,
meshes, raw surface archives, and raw volume archives are deliberately not
stored in Git.

## Repository Map

| Path | Purpose |
| --- | --- |
| `configs/` | Flow conditions, boundaries, grid definitions, and AoA sweep |
| `data/processed/run_matrix.csv` | Intended 132-case baseline matrix, including optional 3g/4g grids |
| `data/processed/case_registry.csv` | Active registry of baseline, continuation, and visualization cases |
| `data/processed/final_submission_case_selection.csv` | Locked 120-case submission selection and provenance |
| `data/processed/lift_coefficients.csv` | Latest processed force summary |
| `data/reference/` | Workshop reference input used by the CPCF exporter |
| `scripts/operations/` | Flow360 status, registration, submission, continuation, and download tools |
| `scripts/export/` | HLPW6 `.dat` exporters |
| `scripts/plotting_analysis/` | Analysis, plotting, rendering, and presentation builders |
| `tests/` | Unit tests for CMy normalization and submission selection |
| `outputs/convergence/csv/` | The 120 locked force histories and 120 matching residual histories |
| `outputs/hlpw6_submission/` | Canonical HLPW6 submission files and FlowViz images |
| `outputs/submission_validation/` | Curated submission evidence, ICC metrics, manifests, and deck |
| `outputs/volume_slices/` | AoA 15 HeldenMesh D and Pointwise A rendered comparisons and deck |
| `outputs/run_submission/` | Cloud case-creation and continuation provenance |
| `hrles/` | Self-contained HRLES/DDES continuation workspace and curated evidence |

See [the script catalog](scripts/README.md) and [the output catalog](outputs/README.md)
for file-level guidance.

## Current Lock

- Selection version: `relock-2026-08-10T12:13:11-04:00`
- Selected submission cases: 120
- Primary Pointwise validation cases: 48
- Selected histories retained in Git: 120 force CSVs and 120 residual CSVs
- CMy conversion: Flow360's 72-inch reference is converted to the required
  30-inch reference with a factor of `72 / 30 = 2.4`
- ICC status in the lock: 38 steady passes, 3 oscillatory passes, and 79
  provisional failures under the documented criteria

ICC is advisory. A failure means more iterations may improve the convergence
evidence; it does not automatically invalidate a result.

## Current HRLES Snapshot

- Nominal grid: Pointwise `R.1.TC1.04.F2_D`
- Completed histories retained locally: 17.5 CT at AoA 10-30 and 31.25 CT at
  AoA 35
- Reporting convention in reviewed plots: mean over the final 3 CT
- Follow-on production and matched-time-step case IDs: retained in
  `hrles/config/flow360_cases.yaml`
- Temporal-convergence conclusion at snapshot: insufficient evidence for a
  final claim; several production extensions were still pending
- Hybrid `FM.dat`: retained as a historical draft and explicitly not locked

## Common Read-Only Commands

```bash
# Inspect a cloud case without submitting anything.
python scripts/operations/check_case_status.py --case-name tc1_f4_F2_D_aoa35_20k

# Regenerate the locked validation package.
python scripts/plotting_analysis/build_submission_validation_package.py \
  --selection-lock data/processed/final_submission_case_selection.csv \
  --overwrite

# Run tests and syntax checks.
make check
```

Run `python <script> --help` before any operation script. Submission scripts
have real cloud side effects unless a documented list-only or dry-run mode is
used.

## Result Policy

The repository tracks compact histories, provenance tables, final RANS
deliverables, the HRLES continuation dataset, and curated evidence. It does not
track meshes, credentials, extracted VTK trees, or Flow360 surface/volume
archives. Those products are reproducible from recorded case IDs.

The local cleanup quarantine is `.local/handoff_archive/2026-08-14/`. It is not
part of Git and can be removed after the handoff has been independently
verified.
