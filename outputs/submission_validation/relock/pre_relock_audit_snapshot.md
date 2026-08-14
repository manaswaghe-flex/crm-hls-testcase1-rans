# Pre-Re-lock Audit Snapshot

Generated: 2026-08-10T12:03:07-04:00

## Exact blocking requirements

| requirement_id | status | missing_items | recommended_action |
| --- | --- | --- | --- |
| FS-CL | STALE | Four later F1 A/B/C extension endpoints are absent. | Refresh the explicit latest-valid selection lock, then rerun the existing submission-validation package builder; no CFD run/download is required. |
| FS-CD | STALE | Four later F1 A/B/C extension endpoints are absent. | Refresh the explicit latest-valid selection lock, then rerun the existing submission-validation package builder; no CFD run/download is required. |
| FS-CMY | STALE | Four later F1 A/B/C extension endpoints are absent. | Refresh the explicit latest-valid selection lock, then rerun the existing submission-validation package builder; no CFD run/download is required. |
| GC-CL | STALE | Four later F1 A/B/C extension endpoints are absent. | Refresh the explicit latest-valid selection lock, then rerun the existing submission-validation package builder; no CFD run/download is required. |
| GC-CD | STALE | Four later F1 A/B/C extension endpoints are absent. | Refresh the explicit latest-valid selection lock, then rerun the existing submission-validation package builder; no CFD run/download is required. |
| GC-CMY | STALE | Four later F1 A/B/C extension endpoints are absent. | Refresh the explicit latest-valid selection lock, then rerun the existing submission-validation package builder; no CFD run/download is required. |
| SUBMISSION-SELECTION-CONSISTENCY | INVALID | Active/clean FM, gridconvergence_FM, and nominalgrid_iterative differ from staging; staging/plots also predate four latest Pointwise leaves. | Freeze one reviewed latest-valid selection, rebuild staging and figures, validate, then explicitly promote approved staged files. |

## Exact stale figures

| requirement_id | stale_figure_path | stale_reason |
| --- | --- | --- |
| FS-CL | outputs/submission_validation/01_force_sweeps/CL_vs_AoA_Pointwise_F1_F2_with_RANS_references.png | Four later F1 A/B/C extension endpoints are absent. |
| FS-CD | outputs/submission_validation/01_force_sweeps/CD_vs_AoA_Pointwise_F1_F2_with_RANS_references.png | Four later F1 A/B/C extension endpoints are absent. |
| FS-CMY | outputs/submission_validation/01_force_sweeps/CMy_vs_AoA_Pointwise_F1_F2_with_RANS_references_corrected.png | Four later F1 A/B/C extension endpoints are absent. |
| GC-CL | outputs/submission_validation/02_grid_convergence/CL_grid_convergence_Pointwise_F1_F2_all_AoA.png | Four later F1 A/B/C extension endpoints are absent. |
| GC-CD | outputs/submission_validation/02_grid_convergence/CD_grid_convergence_Pointwise_F1_F2_all_AoA.png | Four later F1 A/B/C extension endpoints are absent. |
| GC-CMY | outputs/submission_validation/02_grid_convergence/CMy_grid_convergence_Pointwise_F1_F2_all_AoA_corrected.png | Four later F1 A/B/C extension endpoints are absent. |

## Package paths

- Active: `outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/`
- Historical clean-package path at audit time: `outputs/hlpw6_submission/clean_package/submission_only/004_FlexCompute_Flow360/004_TC1_R_01/` (retired after promotion; canonical files now live under `outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/`).
- Old staging: `outputs/submission_validation/06_submission_files/staging/004_FlexCompute_Flow360/004_TC1_R_01/`
- Active selection diagnostics: `outputs/hlpw6_submission/_diagnostics/FM_selection.csv`
- Old-staging selection diagnostics: `outputs/submission_validation/06_submission_files/diagnostics/FM_selection.csv`

Active and clean `.dat` files have identical hashes. Active/clean and old staging disagree in 47 selected FM rows.

## Exact active/clean versus old-staged inconsistent selection rows

| family | grid | alpha | selected_case_active_clean | force_csv_path_active_clean | selected_case_old_staged | force_csv_path_old_staged |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | F1_A | 10 | tc1_f3_F1_A_aoa10 | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa10_total_forces.csv | tc1_f3_F1_A_aoa10_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa10_icc20k_total_forces.csv |
| 3 | F1_A | 15 | tc1_f3_F1_A_aoa15 | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa15_total_forces.csv | tc1_f3_F1_A_aoa15_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa15_icc20k_total_forces.csv |
| 3 | F1_A | 20 | tc1_f3_F1_A_aoa20 | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa20_total_forces.csv | tc1_f3_F1_A_aoa20_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa20_icc20k_total_forces.csv |
| 3 | F1_A | 25 | tc1_f3_F1_A_aoa25 | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa25_total_forces.csv | tc1_f3_F1_A_aoa25_icc30k | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa25_icc30k_total_forces.csv |
| 3 | F1_A | 30 | tc1_f3_F1_A_aoa30 | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa30_total_forces.csv | tc1_f3_F1_A_aoa30_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa30_icc20k_total_forces.csv |
| 3 | F1_A | 35 | tc1_f3_F1_A_aoa35 | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa35_total_forces.csv | tc1_f3_F1_A_aoa35_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_A_aoa35_icc20k_total_forces.csv |
| 3 | F1_B | 10 | tc1_f3_F1_B_aoa10_clf05 | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa10_clf05_total_forces.csv | tc1_f3_F1_B_aoa10_clf05_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa10_clf05_icc20k_total_forces.csv |
| 3 | F1_B | 15 | tc1_f3_F1_B_aoa15_clf05 | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa15_clf05_total_forces.csv | tc1_f3_F1_B_aoa15_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa15_icc20k_total_forces.csv |
| 3 | F1_B | 20 | tc1_f3_F1_B_aoa20_clf05 | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa20_clf05_total_forces.csv | tc1_f3_F1_B_aoa20_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa20_icc20k_total_forces.csv |
| 3 | F1_B | 25 | tc1_f3_F1_B_aoa25_clf05_10k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa25_clf05_10k_total_forces.csv | tc1_f3_F1_B_aoa25_clf05_10k_icc30k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa25_clf05_10k_icc30k_total_forces.csv |
| 3 | F1_B | 30 | tc1_f3_F1_B_aoa30_clf05_10k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa30_clf05_10k_total_forces.csv | tc1_f3_F1_B_aoa30_clf05_10k_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa30_clf05_10k_icc20k_total_forces.csv |
| 3 | F1_B | 35 | tc1_f3_F1_B_aoa35_clf05_15k_from10k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa35_clf05_15k_from10k_total_forces.csv | tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc20k_total_forces.csv |
| 3 | F1_C | 10 | tc1_f3_F1_C_aoa10 | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa10_total_forces.csv | tc1_f3_F1_C_aoa10_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa10_icc10k_total_forces.csv |
| 3 | F1_C | 15 | tc1_f3_F1_C_aoa15 | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa15_total_forces.csv | tc1_f3_F1_C_aoa15_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa15_icc10k_total_forces.csv |
| 3 | F1_C | 20 | tc1_f3_F1_C_aoa20 | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa20_total_forces.csv | tc1_f3_F1_C_aoa20_icc20k | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa20_icc20k_total_forces.csv |
| 3 | F1_C | 25 | tc1_f3_F1_C_aoa25 | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa25_total_forces.csv | tc1_f3_F1_C_aoa25_clf05_10k_icc30k | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa25_clf05_10k_icc30k_total_forces.csv |
| 3 | F1_C | 30 | tc1_f3_F1_C_aoa30 | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa30_total_forces.csv | tc1_f3_F1_C_aoa30_clf05_10k_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa30_clf05_10k_icc10k_total_forces.csv |
| 3 | F1_C | 35 | tc1_f3_F1_C_aoa35_10k | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa35_10k_total_forces.csv | tc1_f3_F1_C_aoa35_10k_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_C_aoa35_10k_icc10k_total_forces.csv |
| 3 | F1_D | 10 | tc1_f3_F1_D_aoa10 | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa10_total_forces.csv | tc1_f3_F1_D_aoa10_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa10_icc10k_total_forces.csv |
| 3 | F1_D | 15 | tc1_f3_F1_D_aoa15 | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa15_total_forces.csv | tc1_f3_F1_D_aoa15_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa15_icc10k_total_forces.csv |
| 3 | F1_D | 20 | tc1_f3_F1_D_aoa20 | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa20_total_forces.csv | tc1_f3_F1_D_aoa20_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa20_icc10k_total_forces.csv |
| 3 | F1_D | 25 | tc1_f3_F1_D_aoa25 | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa25_total_forces.csv | tc1_f3_F1_D_aoa25_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa25_icc10k_total_forces.csv |
| 3 | F1_D | 30 | tc1_f3_F1_D_aoa30 | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa30_total_forces.csv | tc1_f3_F1_D_aoa30_icc10k | outputs/convergence/csv/forces/tc1_f3_F1_D_aoa30_icc10k_total_forces.csv |
| 4 | F2_A | 10 | tc1_f4_F2_A_aoa10 | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa10_total_forces.csv | tc1_f4_F2_A_aoa10_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa10_icc20k_total_forces.csv |
| 4 | F2_A | 15 | tc1_f4_F2_A_aoa15 | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa15_total_forces.csv | tc1_f4_F2_A_aoa15_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa15_icc20k_total_forces.csv |
| 4 | F2_A | 20 | tc1_f4_F2_A_aoa20 | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa20_total_forces.csv | tc1_f4_F2_A_aoa20_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa20_icc20k_total_forces.csv |
| 4 | F2_A | 25 | tc1_f4_F2_A_aoa25 | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa25_total_forces.csv | tc1_f4_F2_A_aoa25_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa25_icc10k_total_forces.csv |
| 4 | F2_A | 30 | tc1_f4_F2_A_aoa30 | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa30_total_forces.csv | tc1_f4_F2_A_aoa30_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa30_icc20k_total_forces.csv |
| 4 | F2_A | 35 | tc1_f4_F2_A_aoa35 | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa35_total_forces.csv | tc1_f4_F2_A_aoa35_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_A_aoa35_icc20k_total_forces.csv |
| 4 | F2_B | 10 | tc1_f4_F2_B_aoa10_clf05 | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa10_clf05_total_forces.csv | tc1_f4_F2_B_aoa10_clf05_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa10_clf05_icc20k_total_forces.csv |
| 4 | F2_B | 15 | tc1_f4_F2_B_aoa15_clf05 | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa15_clf05_total_forces.csv | tc1_f4_F2_B_aoa15_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa15_icc20k_total_forces.csv |
| 4 | F2_B | 20 | tc1_f4_F2_B_aoa20_clf05 | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa20_clf05_total_forces.csv | tc1_f4_F2_B_aoa20_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa20_icc20k_total_forces.csv |
| 4 | F2_B | 25 | tc1_f4_F2_B_aoa25_clf05 | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa25_clf05_total_forces.csv | tc1_f4_F2_B_aoa25_10k_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa25_10k_icc20k_total_forces.csv |
| 4 | F2_B | 30 | tc1_f4_F2_B_aoa30_clf05_10k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa30_clf05_10k_total_forces.csv | tc1_f4_F2_B_aoa30_clf05_10k_icc30k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa30_clf05_10k_icc30k_total_forces.csv |
| 4 | F2_B | 35 | tc1_f4_F2_B_aoa35_clf05_10k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa35_clf05_10k_total_forces.csv | tc1_f4_F2_B_aoa35_clf05_10k_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_B_aoa35_clf05_10k_icc20k_total_forces.csv |
| 4 | F2_C | 10 | tc1_f4_F2_C_aoa10 | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa10_total_forces.csv | tc1_f4_F2_C_aoa10_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa10_icc10k_total_forces.csv |
| 4 | F2_C | 15 | tc1_f4_F2_C_aoa15 | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa15_total_forces.csv | tc1_f4_F2_C_aoa15_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa15_icc10k_total_forces.csv |
| 4 | F2_C | 20 | tc1_f4_F2_C_aoa20 | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa20_total_forces.csv | tc1_f4_F2_C_aoa20_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa20_icc10k_total_forces.csv |
| 4 | F2_C | 25 | tc1_f4_F2_C_aoa25 | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa25_total_forces.csv | tc1_f4_F2_C_aoa25_clf05_10k_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa25_clf05_10k_icc10k_total_forces.csv |
| 4 | F2_C | 30 | tc1_f4_F2_C_aoa30 | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa30_total_forces.csv | tc1_f4_F2_C_aoa30_clf05_10k_icc30k | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa30_clf05_10k_icc30k_total_forces.csv |
| 4 | F2_C | 35 | tc1_f4_F2_C_aoa35_10k | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa35_10k_total_forces.csv | tc1_f4_F2_C_aoa35_10k_icc20k | outputs/convergence/csv/forces/tc1_f4_F2_C_aoa35_10k_icc20k_total_forces.csv |
| 4 | F2_D | 10 | tc1_f4_F2_D_aoa10 | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa10_total_forces.csv | tc1_f4_F2_D_aoa10_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa10_icc10k_total_forces.csv |
| 4 | F2_D | 15 | tc1_f4_F2_D_aoa15 | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa15_total_forces.csv | tc1_f4_F2_D_aoa15_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa15_icc10k_total_forces.csv |
| 4 | F2_D | 20 | tc1_f4_F2_D_aoa20 | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa20_total_forces.csv | tc1_f4_F2_D_aoa20_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa20_icc10k_total_forces.csv |
| 4 | F2_D | 25 | tc1_f4_F2_D_aoa25 | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa25_total_forces.csv | tc1_f4_F2_D_aoa25_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa25_icc10k_total_forces.csv |
| 4 | F2_D | 30 | tc1_f4_F2_D_aoa30 | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa30_total_forces.csv | tc1_f4_F2_D_aoa30_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa30_icc10k_total_forces.csv |
| 4 | F2_D | 35 | tc1_f4_F2_D_aoa35_20k | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_20k_total_forces.csv | tc1_f4_F2_D_aoa35_20k_icc10k | outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_20k_icc10k_total_forces.csv |

## Four newer F1 continuation candidates

| family | grid_id | aoa_deg | selected_case_name_before | selected_case_id_before | selected_case_name_after | selected_case_id_after | history_segments | cumulative_final_pseudo_step | overall_status_before | overall_status_after |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | F1_A | 25.0 | tc1_f3_F1_A_aoa25_icc30k | case-e8be2340-ee0e-413f-80d0-bc7a61f3af44 | tc1_f3_F1_A_aoa25_icc50k | case-759bb9eb-4fcc-47e2-a3cb-9e93f6d87f24 | tc1_f3_F1_A_aoa25;tc1_f3_F1_A_aoa25_icc10k;tc1_f3_F1_A_aoa25_icc30k;tc1_f3_F1_A_aoa25_icc50k | 51999.0 | FAIL | FAIL |
| 3 | F1_B | 25.0 | tc1_f3_F1_B_aoa25_clf05_10k_icc30k | case-66eaf8fc-3783-4f7a-917e-c468eefc8d33 | tc1_f3_F1_B_aoa25_clf05_10k_icc50k | case-a31e9518-8b83-4f1f-8775-1d97b2d65658 | tc1_f3_F1_B_aoa25_clf05;tc1_f3_F1_B_aoa25_clf05_10k;tc1_f3_F1_B_aoa25_clf05_10k_icc10k;tc1_f3_F1_B_aoa25_clf05_10k_icc30k;tc1_f3_F1_B_aoa25_clf05_10k_icc50k | 61999.0 | FAIL | FAIL |
| 3 | F1_B | 35.0 | tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc20k | case-a8e70872-1b13-43b0-9a79-9bea8426ed9a | tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc40k | case-9908cbcd-7859-4a87-a3ee-7ea6d44badaf | tc1_f3_F1_B_aoa35_clf05;tc1_f3_F1_B_aoa35_clf05_10k;tc1_f3_F1_B_aoa35_clf05_15k_from10k;tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc10k;tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc20k;tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc40k | 66999.0 | FAIL | FAIL |
| 3 | F1_C | 25.0 | tc1_f3_F1_C_aoa25_clf05_10k_icc30k | case-72041d4c-ddf3-4783-8d61-30bc95c2450c | tc1_f3_F1_C_aoa25_clf05_10k_icc50k | case-390034fa-5057-4f2f-9041-b3d72bfad0a3 | tc1_f3_F1_C_aoa25;tc1_f3_F1_C_aoa25_clf05_10k;tc1_f3_F1_C_aoa25_clf05_10k_icc10k;tc1_f3_F1_C_aoa25_clf05_10k_icc30k;tc1_f3_F1_C_aoa25_clf05_10k_icc50k | 61999.0 | FAIL | FAIL |

All four post-lock histories were previously classified healthy and finite. None is represented here as an ICC pass; the relock must separately apply the documented terminal-leaf and convergence-evidence rules.

## Source audit files

- `outputs/submission_validation/completeness_audit/requirements_matrix.csv`
- `outputs/submission_validation/completeness_audit/missing_or_invalid_items.csv`
- `outputs/submission_validation/completeness_audit/submission_selection_audit.csv`
- `outputs/convergence/icc/pointwise_abc_four_case_extension_recheck_20260806/before_after.csv`
