# Curated Outputs

This directory contains only outputs that help reproduce, review, or continue
Test Case 1. Broad generated plot trees and raw solver archives are excluded.

| Directory | Contents |
| --- | --- |
| `convergence/csv/` | 120 locked force histories and 120 residual histories |
| `external_comparison/` | Selected public comparison plots and source metadata |
| `hlpw6_submission/` | Canonical `.dat` deliverables, diagnostics, and FlowViz |
| `lift_coefficients/` | Compact best-available coefficient plots and tables |
| `run_submission/` | Case submission, continuation, and visualization-fork records |
| `submission_validation/` | Authoritative validation package and presentation |
| `volume_slices/` | AoA 15 HeldenMesh D and Pointwise A ParaView products |

Raw surface and volume downloads are reproducible from case IDs and are ignored
by Git.

HRLES/DDES results live under `hrles/outputs/` so their draft submission state
and time-accurate provenance remain distinct from the locked RANS package.
