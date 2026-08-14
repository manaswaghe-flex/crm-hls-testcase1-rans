# Selection Re-lock and Submission Regeneration

Generated: 2026-08-10T12:46:10-04:00

## Audit blockers addressed

The seven pre-relock blocking requirements are resolved:

| requirement | prior status | resolution | final status |
| --- | --- | --- | --- |
| FS-CL | STALE | Regenerated from the authoritative lock and exact public commit. | PASS |
| FS-CD | STALE | Regenerated from the authoritative lock and exact public commit. | PASS |
| FS-CMY | STALE | Regenerated with centralized one-time 30-inch-MAC CMy normalization. | PASS |
| GC-CL | STALE | Regenerated from the authoritative lock with all six AoA. | PASS |
| GC-CD | STALE | Regenerated from the authoritative lock with all six AoA. | PASS |
| GC-CMY | STALE | Regenerated with corrected Flow360 CMy and unchanged external CMy. | PASS |
| SUBMISSION-SELECTION-CONSISTENCY | INVALID | Rebuilt, reconciled, validated, and promoted one lock-consistent package. | PASS |

The pre-relock evidence is preserved in `outputs/submission_validation/relock/pre_relock_audit_snapshot.md`.

## Authoritative selection lock

- Path: `outputs/submission_validation/final_submission_case_selection.csv`
- Metadata: `outputs/submission_validation/final_submission_case_selection_metadata.json`
- Selection version: `relock-2026-08-10T12:13:11-04:00`
- Rows: 120 total; 48 primary Pointwise validation rows
- Families: 1, 2, 3, and 4 in the submission; families 3 and 4 in primary validation
- Primary grids: F1_A, F1_B, F1_C, F1_D, F2_A, F2_B, F2_C, and F2_D
- AoA: 10, 15, 20, 25, 30, and 35 deg
- Documented fallbacks: 4
- Unresolved ambiguities: 0
- RANS repository commit at lock time: `d271327982984224c3beff0bc47915b1b786decd`
- Public repository commit: `566d364dc6d59091125c83ab20c58ded6f0c3a5b`
- Exact detached public worktree: `/tmp/HLPW6-TC1-566d364d`
- Backward-compatible provenance alias: `/tmp/HLPW6-TC1-latest`

The shared strict loader is `scripts/submission_selection.py`. It rejects duplicate or missing keys, missing source files, non-finite coefficients, loose substring lookup, and untraceable fallbacks.

## New F1 continuation leaves

All four candidates match the exact family/grid/AoA key, have verified parentage, are completed terminal leaves, have readable finite force/residual histories, and show no parent-child CMy discontinuity. They are retained as `HEALTHY_CONTINUATION` with `PROVISIONAL_ICC_FAIL`, not falsely labeled as formal ICC passes.

### F1_A AoA 25

- Old: `tc1_f3_F1_A_aoa25_icc30k` (`case-e8be2340-ee0e-413f-80d0-bc7a61f3af44`), 32,000 cumulative steps
- New: `tc1_f3_F1_A_aoa25_icc50k` (`case-759bb9eb-4fcc-47e2-a3cb-9e93f6d87f24`), 52,000 cumulative steps
- Chain: `aoa10 -> aoa15 -> aoa20 -> aoa25 -> icc10k -> icc30k -> icc50k`
- CL: 1.89094295113 -> 1.89049219834 (delta -0.000450752790)
- CD: 0.378665315430 -> 0.378510340315 (delta -0.000154975115)
- Corrected CMy: -0.000717208370 -> -0.000363053516 (delta +0.000354154854)
- Boundary evidence: `|delta CMy|=1.15103127e-05`; finite histories; no branch change.
- Selection reason: intended terminal continuation with 20,000 additional cumulative steps and documented convergence evidence.

### F1_B AoA 25

- Old: `tc1_f3_F1_B_aoa25_clf05_10k_icc30k` (`case-66eaf8fc-3783-4f7a-917e-c468eefc8d33`), 42,000 cumulative steps
- New: `tc1_f3_F1_B_aoa25_clf05_10k_icc50k` (`case-a31e9518-8b83-4f1f-8775-1d97b2d65658`), 62,000 cumulative steps
- Chain: `aoa10 -> aoa10_clf05 -> aoa15_clf05 -> aoa20_clf05 -> aoa25_clf05 -> 10k -> icc10k -> icc30k -> icc50k`
- CL: 1.88882829771 -> 1.88867590770 (delta -0.000152390013)
- CD: 0.379477440835 -> 0.379418009425 (delta -0.000059431410)
- Corrected CMy: 0.001691395507 -> 0.001680905643 (delta -0.000010489863)
- Boundary evidence: `|delta CMy|=2.87666188e-05`; finite histories; slope gate improved while SD remains advisory.
- Selection reason: intended terminal continuation with 20,000 additional cumulative steps and no alternate aerodynamic branch.

### F1_B AoA 35

- Old: `tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc20k` (`case-a8e70872-1b13-43b0-9a79-9bea8426ed9a`), 47,000 cumulative steps
- New: `tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc40k` (`case-9908cbcd-7859-4a87-a3ee-7ea6d44badaf`), 67,000 cumulative steps
- Chain: `aoa10 -> aoa10_clf05 -> aoa15_clf05 -> aoa20_clf05 -> aoa25_clf05 -> aoa30_clf05 -> aoa35_clf05 -> 10k -> 15k_from10k -> icc10k -> icc20k -> icc40k`
- CL: 1.59354148645 -> 1.59200640767 (delta -0.001535078780)
- CD: 0.593926131440 -> 0.593582181685 (delta -0.000343949755)
- Corrected CMy: 0.090244946377 -> 0.089797369194 (delta -0.000447577183)
- Boundary evidence: `|delta CMy|=1.58247829e-05`; finite histories; the same branch is continued.
- Selection reason: intended terminal continuation with 20,000 additional cumulative steps; advisory ICC slope/SD gates remain disclosed.

### F1_C AoA 25

- Old: `tc1_f3_F1_C_aoa25_clf05_10k_icc30k` (`case-72041d4c-ddf3-4783-8d61-30bc95c2450c`), 42,000 cumulative steps
- New: `tc1_f3_F1_C_aoa25_clf05_10k_icc50k` (`case-390034fa-5057-4f2f-9041-b3d72bfad0a3`), 62,000 cumulative steps
- Chain: `aoa10 -> aoa15 -> aoa20 -> aoa25 -> 10k -> icc10k -> icc30k -> icc50k`
- CL: 1.88784089176 -> 1.88808311828 (delta +0.000242226515)
- CD: 0.380651460316 -> 0.380726837211 (delta +0.000075376896)
- Corrected CMy: 0.002724762288 -> 0.002511958729 (delta -0.000212803559)
- Boundary evidence: `|delta CMy|=8.25142411e-06`; finite histories; slope gate improved while SD remains advisory.
- Selection reason: intended terminal continuation with 20,000 additional cumulative steps and no alternate aerodynamic branch.

Full evidence is in `outputs/submission_validation/relock/f1_new_continuation_candidate_audit.csv`.

## Six stale figures

The old PNG/PDF files and supporting manifests were copied to `outputs/submission_validation/archive_pre_relock/20260810_121312/` before regeneration. Originals were not deleted.

| requirement | archived old PNG | regenerated PNG | result |
| --- | --- | --- | --- |
| FS-CL | `outputs/submission_validation/archive_pre_relock/20260810_121312/outputs/submission_validation/01_force_sweeps/CL_vs_AoA_Pointwise_F1_F2_with_RANS_references.png` | `outputs/submission_validation/01_force_sweeps/CL_vs_AoA_Pointwise_F1_F2_with_RANS_references.png` | PASS |
| FS-CD | `outputs/submission_validation/archive_pre_relock/20260810_121312/outputs/submission_validation/01_force_sweeps/CD_vs_AoA_Pointwise_F1_F2_with_RANS_references.png` | `outputs/submission_validation/01_force_sweeps/CD_vs_AoA_Pointwise_F1_F2_with_RANS_references.png` | PASS |
| FS-CMY | `outputs/submission_validation/archive_pre_relock/20260810_121312/outputs/submission_validation/01_force_sweeps/CMy_vs_AoA_Pointwise_F1_F2_with_RANS_references_corrected.png` | `outputs/submission_validation/01_force_sweeps/CMy_vs_AoA_Pointwise_F1_F2_with_RANS_references_corrected.png` | PASS |
| GC-CL | `outputs/submission_validation/archive_pre_relock/20260810_121312/outputs/submission_validation/02_grid_convergence/CL_grid_convergence_Pointwise_F1_F2_all_AoA.png` | `outputs/submission_validation/02_grid_convergence/CL_grid_convergence_Pointwise_F1_F2_all_AoA.png` | PASS |
| GC-CD | `outputs/submission_validation/archive_pre_relock/20260810_121312/outputs/submission_validation/02_grid_convergence/CD_grid_convergence_Pointwise_F1_F2_all_AoA.png` | `outputs/submission_validation/02_grid_convergence/CD_grid_convergence_Pointwise_F1_F2_all_AoA.png` | PASS |
| GC-CMY | `outputs/submission_validation/archive_pre_relock/20260810_121312/outputs/submission_validation/02_grid_convergence/CMy_grid_convergence_Pointwise_F1_F2_all_AoA_corrected.png` | `outputs/submission_validation/02_grid_convergence/CMy_grid_convergence_Pointwise_F1_F2_all_AoA_corrected.png` | PASS |

Every regenerated figure also has a PDF. The common selection lock is `outputs/submission_validation/final_submission_case_selection.csv`; the public-data commit is `566d364dc6d59091125c83ab20c58ded6f0c3a5b`. The visual contact sheets and pixel checks pass.

## Submission files

- Relocked staging: `outputs/submission_validation/06_submission_files/relocked_staging/004_FlexCompute_Flow360/004_TC1_R_01/`
- Relocked diagnostics: `outputs/submission_validation/06_submission_files/relocked_diagnostics/`
- Active: `outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/`
- Historical clean-package path at relock time: `outputs/hlpw6_submission/clean_package/submission_only/004_FlexCompute_Flow360/004_TC1_R_01/` (retired after promotion; canonical files now live under `outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/`).
- Package/diagnostic backup: `outputs/submission_validation/archive_pre_relock/20260810_123313/`
- Prior completeness-audit backup: `outputs/submission_validation/archive_pre_relock/20260810_123313/completeness_audit/`
- Promotion status: active yes; clean yes

Regenerated and promoted files: `FM.dat`, `gridconvergence_FM.dat`, `nominalgrid_iterative.dat`, and `nominalgrid_cpcf.dat`.

## Package consistency

- Active vs clean: byte-identical for all four `.dat` files.
- Active vs relocked staging: byte-identical for all four `.dat` files.
- Reconciliation rows: 252/252 PASS.
- Export-manifest rows: 252/252 PASS.
- Rows representing the four newer leaves: 8 (FM and grid-convergence rows).
- Lock vs force plots: 48/48 Flow360 points per coefficient match exact lock case names, IDs, source paths, and values.
- Lock vs grid plots: 48/48 Flow360 points per coefficient match exact lock case names, IDs, source paths, node counts, and values.
- Public plot rows: exact commit and TC1_R only; external CMy unchanged.
- Unexplained differences: 0.
- The old staged package remains preserved for provenance and is not treated as the current staging package.

## CMy validation

- Required factor: 2.4 from historical 72-inch reference to the HLPW6 30-inch MAC.
- Observed lock ratio range: 2.399999999999955 to 2.400000000001322 (passes absolute tolerance `1e-10`).
- No ratio near 5.76; no double scaling detected.
- Corrected/raw signs match for every nonzero row.
- CL and CD remain finite and unchanged from selected source rows.
- Raw force/residual CSV files were not edited.
- Four native-30-inch source rows retain the native value as `source_CMy`/`CMy_corrected`; the lock's canonical historical-equivalent `CMy_raw` is recorded separately for the required invariant.
- Active future-case generation uses `[72, 30, 72]` inches. Old `[30, 72, 30]` matches remain only in detection logic and historical documentation.
- Tests: 12 passed (`test_cmy_normalization.py` and `test_submission_selection.py`).

## Final audit

- Force-sweep requirements: 4/4
- Grid-convergence requirements: 6/6
- Complete cumulative histories: 12/12
- Full ICC analyses: 12/12 cases, 36/36 coefficient rows
- F2_D Cp: 6/6
- F2_D scalar Cf: 6/6
- CMy correction consistent: yes
- Public RANS references valid: yes
- Selection consistency: PASS
- Blocking requirements: 0
- Readiness: `READY_WITH_DOCUMENTED_CAVEATS`
- Audit summary: `outputs/submission_validation/completeness_audit/audit_summary.md`

## Remaining caveats

- The numerical threshold for an "essentially zero" W20 slope remains provisional; ICC outcomes are advisory.
- F2_D FlowViz uses disclosed completed-ancestor surface archives when an exact selected-leaf archive is unavailable.
- F1_D Cp is absent, and the existing CfVec candidates need magnitude confirmation and a `|CfVec|` label; this is preferred but nonblocking.
- NASA USM3D 005 remains intentionally excluded from the focused force references; Embraer 027 and 033 remain distinct submissions.
- No optional HeldenMesh family is recommended without a documented slat-wake surface/topology review.
