# Family 4 Mesh D Source Audit

## Verdict
NO: current plot used wrong/older/non-long-run files for at least AoA 35. AoA 10-30 appear to match the selected F2_D originals, but AoA 35 used the original 2k file instead of the 20k continuation selected by the repo diagnostics.

## Current plotting scripts inspected
| path |
| --- |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/scripts/pull_forces_results.py |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/scripts/plot_hrles_vs_rans_f4_mesh_d_errorbars_last3ct.py |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/scripts/plot_hrles_vs_rans_f4_mesh_d.py |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/scripts/upload_mesh.py |


## Existing plot data inspected
| path |
| --- |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/results/hrles_errorbar_stats_last3ct.csv |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/results/hrles_vs_rans_f4_mesh_d_plot_data.csv |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/results/unsteady_total_forces_summary.csv |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/results/total_forces_aoa_35_case-c458eba8-a86d-4861-acc9-8f7b95ae61c0.csv |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/results/hrles_vs_rans_f4_mesh_d_errorbar_plot_data_last3ct.csv |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/results/unsteady_total_forces_all_aoa.csv |
| /home/manaswaghe/VScode/tc1-hrles-hybridrans/results/total_forces_aoa_25_case-7c0813fb-8490-469a-a78e-f3cb4058b349.csv |


## RANS files currently used by the plots
| AoA | CL | CD | source file | inferred run length / steps | notes |
| --- | --- | --- | --- | --- | --- |
| 10 | 1.24435 | 0.156313 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa10_total_forces.csv | 1999 | Plot CSV source is summary; script filtered out _10k/_20k and therefore used tc1_f4_F2_D_aoa10. |
| 15 | 1.55528 | 0.215942 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa15_total_forces.csv | 1999 | Plot CSV source is summary; script filtered out _10k/_20k and therefore used tc1_f4_F2_D_aoa15. |
| 20 | 1.84756 | 0.287675 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa20_total_forces.csv | 1999 | Plot CSV source is summary; script filtered out _10k/_20k and therefore used tc1_f4_F2_D_aoa20. |
| 25 | 2.11873 | 0.371386 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa25_total_forces.csv | 1999 | Plot CSV source is summary; script filtered out _10k/_20k and therefore used tc1_f4_F2_D_aoa25. |
| 30 | 2.31608 | 0.449775 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa30_total_forces.csv | 1999 | Plot CSV source is summary; script filtered out _10k/_20k and therefore used tc1_f4_F2_D_aoa30. |
| 35 | 2.31199 | 0.510887 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_total_forces.csv | 1999 | Plot CSV source is summary; script filtered out _10k/_20k and therefore used tc1_f4_F2_D_aoa35. |


## All candidate Family 4 Mesh D RANS files found
| rank | AoA | CL | CD | steps/iterations/run length if available | source file | why candidate is relevant |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 10 | 1.24435 | 0.156313 | 1999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa10_total_forces.csv | explicit tc1_f4_F2_D case; original sweep / 2k residual axis; residual max pseudo_step 1999 |
| 3 | 15 | 1.55528 | 0.215942 | 1999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa15_total_forces.csv | explicit tc1_f4_F2_D case; original sweep / 2k residual axis; residual max pseudo_step 1999 |
| 3 | 20 | 1.84756 | 0.287675 | 1999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa20_total_forces.csv | explicit tc1_f4_F2_D case; original sweep / 2k residual axis; residual max pseudo_step 1999 |
| 3 | 25 | 2.11873 | 0.371386 | 1999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa25_total_forces.csv | explicit tc1_f4_F2_D case; original sweep / 2k residual axis; residual max pseudo_step 1999 |
| 3 | 30 | 2.31608 | 0.449775 | 1999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa30_total_forces.csv | explicit tc1_f4_F2_D case; original sweep / 2k residual axis; residual max pseudo_step 1999 |
| 1 | 35 | 1.58971 | 0.58612 | 19999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_20k_total_forces.csv | explicit tc1_f4_F2_D case; 20k continuation / longest available; residual max pseudo_step 19999 |
| 2 | 35 | 1.68341 | 0.580271 | 9999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_10k_total_forces.csv | explicit tc1_f4_F2_D case; 10k continuation |
| 3 | 35 | 2.31199 | 0.510887 | 1999 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_total_forces.csv | explicit tc1_f4_F2_D case; original sweep / 2k residual axis; residual max pseudo_step 1999 |


Additional selection evidence from `cl_vs_aoa_family4_best_available_selection.csv`:

| AoA | selected_case_name | reason | CL_final |
| --- | --- | --- | --- |
| 10 | tc1_f4_F2_D_aoa10 | original | 1.24435 |
| 15 | tc1_f4_F2_D_aoa15 | original | 1.55528 |
| 20 | tc1_f4_F2_D_aoa20 | original | 1.84756 |
| 25 | tc1_f4_F2_D_aoa25 | original | 2.11873 |
| 30 | tc1_f4_F2_D_aoa30 | original | 2.31608 |
| 35 | tc1_f4_F2_D_aoa35_20k | 20k continuation | 1.58971 |


## Recommended correct RANS source files
| AoA | recommended file | reason | CL | CD | steps/run length |
| --- | --- | --- | --- | --- | --- |
| 10 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa10_total_forces.csv | HLPW/FM diagnostic selected this case; candidate order: tc1_f4_F2_D_aoa10 | 1.24435 | 0.156313 | 1999 |
| 15 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa15_total_forces.csv | HLPW/FM diagnostic selected this case; candidate order: tc1_f4_F2_D_aoa15 | 1.55528 | 0.215942 | 1999 |
| 20 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa20_total_forces.csv | HLPW/FM diagnostic selected this case; candidate order: tc1_f4_F2_D_aoa20 | 1.84756 | 0.287675 | 1999 |
| 25 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa25_total_forces.csv | HLPW/FM diagnostic selected this case; candidate order: tc1_f4_F2_D_aoa25 | 2.11873 | 0.371386 | 1999 |
| 30 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa30_total_forces.csv | HLPW/FM diagnostic selected this case; candidate order: tc1_f4_F2_D_aoa30 | 2.31608 | 0.449775 | 1999 |
| 35 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_20k_total_forces.csv | HLPW/FM diagnostic selected this case; candidate order: tc1_f4_F2_D_aoa35_20k;tc1_f4_F2_D_aoa35_10k;tc1_f4_F2_D_aoa35 | 1.58971 | 0.58612 | 19999 |


## Mismatches
| AoA | currently used file | recommended file | likely consequence |
| --- | --- | --- | --- |
| 35 | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_total_forces.csv | /home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/convergence/csv/forces/tc1_f4_F2_D_aoa35_20k_total_forces.csv | CL/CD currently 2.31199/0.510887; recommended 1.58971/0.58612. |


## Next action
Do not trust the existing HRLES-vs-RANS plots for AoA 35. The next prompt should regenerate the plots and overwrite the old plot CSVs/PNGs using the recommended Family 4 Mesh D source selection, especially `tc1_f4_F2_D_aoa35_20k_total_forces.csv` for AoA 35. AoA 10-30 appear consistent with the current recommended originals.

## Audit notes
- Both existing HRLES/RANS plot-data CSVs list `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/lift_coefficients/all_available_force_summary.csv` as the RANS source for every RANS point.
- The inspected plotting scripts filter out `_10k` and `_20k` RANS cases before selecting Family 4 F2_D rows, so they cannot choose the 20k AoA 35 continuation.
- `FM_selection.csv` and `cl_vs_aoa_family4_best_available_selection.csv` independently identify `tc1_f4_F2_D_aoa35_20k` as the best/selected AoA 35 F2_D case.
- The force CSV evidence shows original AoA 35 reaches pseudo_step 1999, while the 20k continuation reaches pseudo_step 19999.
