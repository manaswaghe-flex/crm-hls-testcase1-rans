# TC1 HRLES/DDES Handoff

This directory is the curated continuation workspace for the Flow360
HRLES/DDES portion of HLPW6 Test Case 1. It was imported from the local
`tc1-hrles-hybridrans` workspace on 2026-08-14 without modifying that source
directory.

The retained data are sufficient to inspect the completed histories, reproduce
the reviewed plots, continue the cloud cases, and rebuild a future hybrid
submission. Large ParaView archives, extracted VTK files, virtual environments,
and stale one-off scripts are deliberately excluded.

## Read This First

1. The RANS package in the repository root is locked and validated separately.
2. The HRLES evidence is not yet a final temporal-convergence claim. Read
   `outputs/hrles_temporal_convergence/temporal_convergence_summary.md` and
   `outputs/hrles_temporal_convergence/missing_evidence.md`.
3. The retained `004_TC1_H_01/FM.dat` is a historical draft generated from
   shorter histories. Do not submit it without refreshing the production cases,
   rebuilding the selected aggregate, and reviewing the final averaging window.
4. Cloud statuses in this snapshot were last documented on 2026-08-11. Query
   Flow360 before assuming that an extension is still running or complete.

## Workspace Map

| Path | Purpose |
| --- | --- |
| `config/flow360_cases.yaml` | Project, mesh, production chains, visualization endpoints, and time-step-study IDs |
| `scripts/` | Active submission, continuation, pull, analysis, export, rendering, and presentation tools |
| `results/` | Raw force/residual histories used by the completed stitched analyses plus compact comparison data |
| `outputs/hrles_force_histories_best_available/` | Reviewed CL/CD/CMy histories and source selection |
| `outputs/hrles_residual_histories_best_available/` | Reviewed residual plots and segment provenance |
| `outputs/hrles_temporal_convergence/` | Temporal-convergence metrics, evidence matrix, plots, and limitations |
| `outputs/skin_friction/` | Six retained top-view CfVec images and render provenance |
| `outputs/hlpw6_submission/` | Historical hybrid FM draft and diagnostics; not final |
| `outputs/run_submission/` | Submitted extension and time-step-study ledger |
| `outputs/presentation/` | Editable HRLES force/residual deck and PDF |
| `HANDOFF_MANIFEST.csv` | Size and SHA256 inventory of imported source files |
| `HANDOFF_EXCLUSIONS.md` | Material intentionally left outside Git and how to recover it |

## Completed Histories Used By The Snapshot

All production cases use the nominal Pointwise `R.1.TC1.04.F2_D` mesh,
Flow360 project `prj-28f73a2f-547a-4f1c-a9ae-b5391dd7c8a8`, and volume mesh
`vm-b5aaf082-acac-4fb8-82bc-b8efbd192046`.

| AoA | Completed chain represented locally | Stitched duration |
| ---: | --- | ---: |
| 10 | `case-c86e7a6d-ef7f-4ab2-be63-80112449db5d` -> `case-a32c1629-8ef5-4240-95e3-0af9b7978ec1` | 7,000 steps / 17.5 CT |
| 15 | `case-98b75fdf-f507-4b53-9efb-f626845458cf` -> `case-5d0216aa-ba18-49b5-b88e-ed061362aa1a` | 7,000 steps / 17.5 CT |
| 20 | `case-fb985faf-696f-4c98-833b-6c771864760f` -> `case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8` | 7,000 steps / 17.5 CT |
| 25 | `case-7c0813fb-8490-469a-a78e-f3cb4058b349` -> `case-e5835a3b-269f-4af2-91f2-e8daa320c253` | 7,000 steps / 17.5 CT |
| 30 | `case-649f918f-11e0-459f-8ffb-e680662e68ce` -> `case-de1205d9-1f15-433c-a150-4d459e2e6c1e` | 7,000 steps / 17.5 CT |
| 35 | `case-c458eba8-a86d-4861-acc9-8f7b95ae61c0` -> `case-93a84659-26fa-4d3b-9491-d563ab938598` -> `case-8431ae18-88d3-45f3-a8c9-4672cae8a513` | 12,500 steps / 31.25 CT |

The final reported statistics in the reviewed history plots use the last 3 CT.
Pitching moment is converted from the Flow360 72-inch reference to the required
30-inch reference exactly once with a factor of `72 / 30 = 2.4`.

## Submitted Follow-On Work

The configuration and run ledger record production extensions for AoA 20, 25,
30, and 35, plus matched AoA 35 runs at 200, 400, and 800 steps/CT. These were
described as in progress in the 2026-08-11 analysis. Their IDs are retained in
`config/flow360_cases.yaml`; current cloud status and result completeness must be
checked before they are promoted into an analysis or submission.

## Setup And Safe Validation

Use the repository's shared Python environment:

```bash
source .flow_env/bin/activate
python hrles/scripts/analyze_hrles_temporal_convergence.py --help
python hrles/scripts/export_hlpw6_hybrid_fm_dat.py --help
python hrles/scripts/fork_unsteady_extend_cases.py --help
make check
```

Scripts discover this `hrles/` directory from their own location, so they can
be invoked from the repository root. RANS/HRLES comparison scripts discover the
enclosing RANS repository automatically.

## Cloud Safety

- `run_unsteady_ddes_400tpc_meters_3500steps.py` submits six cases immediately;
  it has no dry-run mode.
- `fork_unsteady_extend_cases.py` creates continuation cases unless `--dry-run`
  is supplied.
- `pull_new_results_and_regenerate_plots.py` contacts Flow360 unless
  `--local-results-only` is supplied.
- `render_hrles_cfvec_top_views.py` can download large surface archives.

Read `scripts/README.md` before running any cloud-capable command.
