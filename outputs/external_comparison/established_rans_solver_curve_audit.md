# Established RANS Solver Curve Audit

Scope: verify the selected established-solver curves for the Flow360 RANS comparison plot.

Output plot: `outputs/external_comparison/cl_vs_aoa_flow360_vs_established_rans_solvers_with_family2.png`
Metadata CSV: `outputs/external_comparison/selected_established_rans_solver_curves_with_audit.csv`

## Verdict

PASS: all included external established-solver curves come from `TC1_R` folders, and no included external curve path contains `TC1_S` or `TC1_H`.

## Included Flow360 Curves

- Flow360 Family 1 / 3f fixed HeldenMesh branch: tc1_f1_3f_aoa10; tc1_f1_3f_aoa15; tc1_f1_3f_aoa20; tc1_f1_3f_aoa25; tc1_f1_3f_aoa30; tc1_f1_3f_aoa35_10k
- Flow360 Family 2 / 4f adapted HeldenMesh: tc1_f2_4f_aoa10; tc1_f2_4f_aoa15; tc1_f2_4f_aoa20; tc1_f2_4f_aoa25; tc1_f2_4f_aoa30; tc1_f2_4f_aoa35_10k
- Flow360 Family 3 / F1_D: tc1_f3_F1_D_aoa10; tc1_f3_F1_D_aoa15; tc1_f3_F1_D_aoa20; tc1_f3_F1_D_aoa25; tc1_f3_F1_D_aoa30; tc1_f3_F1_D_aoa35_20k
- Flow360 Family 4 / F2_D: tc1_f4_F2_D_aoa10; tc1_f4_F2_D_aoa15; tc1_f4_F2_D_aoa20; tc1_f4_F2_D_aoa25; tc1_f4_F2_D_aoa30; tc1_f4_F2_D_aoa35_20k

## Included External Curve Audit

| label_used_in_plot | participant | dataset | folder_type_from_path | method_label_used | zone | alpha_values_available | n_values | cl_at_35_if_available | validation_status | validation_notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NASA FUN3D RANS nominal/fine grid | 016_NASA_FUN3D | 016_TC1_R_03 | RANS | RANS, Spalart-Allmaras evidence | 016 TC1, NOMINAL, GRID R.1.TC1.02 LEVEL E | 10;15;20;25;30;35 | 30840679 | 1.675863281 | PASS | Dataset path is TC1_R and contains no excluded S/H folder token. |
| NASA LAVA RANS nominal/fine grid | 015_NASA_LAVA | 015_TC1_R_01 | RANS | RANS, Spalart-Allmaras evidence | 015 TC1, Structured Overset/Multiblock GRID 1 | 10;15;20;25;30;35 | 132160950 | 1.6884524974847872 | PASS | Dataset path is TC1_R and contains no excluded S/H folder token. |
| DLR/ONERA CODA RANS nominal/fine grid | 019_DLRONERA_CODA | 019_TC1_R_01 | RANS | RANS, Spalart-Allmaras evidence | 019 TC1, NOMINAL Fixed HeldenMesh D | 10;15;20;25;26;27;28;29;30 | 38396606 |  | PASS | Dataset path is TC1_R and contains no excluded S/H folder token. |
| ONERA elsA RANS nominal/fine grid | 034_ONERA_elsA | 034_TC1_R_01 | RANS | RANS | 034 TC1, NOMINAL FIXED OWN PW SOURCES GRID | 10;15;20;25;30;35 | 44145911 | 2.1875 | PASS | Dataset path is TC1_R and contains no excluded S/H folder token. |
| NASA USM3D RANS nominal/fine grid | 005_NASA_USM3D | 005_TC1_R_01 | RANS | RANS, Spalart-Allmaras evidence | 005 TC1 NOMINAL R.1.TC1.02 HL6_RANS_4f | 10;15;20;25;30;35 | 323271646 | 1.653428 | PASS | Dataset path is TC1_R and contains no excluded S/H folder token. |

## LAVA Candidate Check

| participant | dataset | classification | zone | path |
| --- | --- | --- | --- | --- |
| 013_NASA_LAVA | 013_TC1_S_01 | SRS | 013 TC1, LAVA Cartesian, Level 10 Cartesian AMR Grid | /home/manaswaghe/VScode/HLPW6-TC1/013_NASA_LAVA/013_TC1_S_01/FM.dat |
| 013_NASA_LAVA | 013_TC1_S_01 | SRS | 013 TC1, LAVA Cartesian, Level 9 Cartesian AMR Grid | /home/manaswaghe/VScode/HLPW6-TC1/013_NASA_LAVA/013_TC1_S_01/FM.dat |
| 013_NASA_LAVA | 013_TC1_S_01 | SRS | 013 TC1, NOMINAL LAVA Cartesian, Level 11 Cartesian AMR Grid | /home/manaswaghe/VScode/HLPW6-TC1/013_NASA_LAVA/013_TC1_S_01/FM.dat |
| 014_NASA_LAVA | 014_TC1_S_01 | SRS | 014 TC1, LAVA Unstructured, Level 10 Voronoi Grid | /home/manaswaghe/VScode/HLPW6-TC1/014_NASA_LAVA/014_TC1_S_01/FM.dat |
| 014_NASA_LAVA | 014_TC1_S_01 | SRS | 014 TC1, LAVA Unstructured, Level 9 Voronoi Grid | /home/manaswaghe/VScode/HLPW6-TC1/014_NASA_LAVA/014_TC1_S_01/FM.dat |
| 014_NASA_LAVA | 014_TC1_S_01 | SRS | 014 TC1, NOMINAL LAVA Unstructured, Level 11 Voronoi Grid | /home/manaswaghe/VScode/HLPW6-TC1/014_NASA_LAVA/014_TC1_S_01/FM.dat |
| 015_NASA_LAVA | 015_TC1_R_01 | RANS | 015 TC1, Structured Overset/Multiblock GRID 1 | /home/manaswaghe/VScode/HLPW6-TC1/015_NASA_LAVA/015_TC1_R_01/FM.dat |
| 015_NASA_LAVA | 015_TC1_S_01 | SRS | 015 TC1, Structured Overset/Multiblock GRID 1 | /home/manaswaghe/VScode/HLPW6-TC1/015_NASA_LAVA/015_TC1_S_01/FM.dat |

Included LAVA curve: `015_NASA_LAVA/015_TC1_R_01`. The `013_TC1_S_01`, `014_TC1_S_01`, and `015_TC1_S_01` LAVA curves are excluded from this RANS-only comparison.

## Excluded SRS / HRLES Curves

| participant | dataset | classification | zone | path |
| --- | --- | --- | --- | --- |
| 013_NASA_LAVA | 013_TC1_S_01 | SRS | 013 TC1, LAVA Cartesian, Level 10 Cartesian AMR Grid | /home/manaswaghe/VScode/HLPW6-TC1/013_NASA_LAVA/013_TC1_S_01/FM.dat |
| 013_NASA_LAVA | 013_TC1_S_01 | SRS | 013 TC1, LAVA Cartesian, Level 9 Cartesian AMR Grid | /home/manaswaghe/VScode/HLPW6-TC1/013_NASA_LAVA/013_TC1_S_01/FM.dat |
| 013_NASA_LAVA | 013_TC1_S_01 | SRS | 013 TC1, NOMINAL LAVA Cartesian, Level 11 Cartesian AMR Grid | /home/manaswaghe/VScode/HLPW6-TC1/013_NASA_LAVA/013_TC1_S_01/FM.dat |
| 014_NASA_LAVA | 014_TC1_S_01 | SRS | 014 TC1, LAVA Unstructured, Level 10 Voronoi Grid | /home/manaswaghe/VScode/HLPW6-TC1/014_NASA_LAVA/014_TC1_S_01/FM.dat |
| 014_NASA_LAVA | 014_TC1_S_01 | SRS | 014 TC1, LAVA Unstructured, Level 9 Voronoi Grid | /home/manaswaghe/VScode/HLPW6-TC1/014_NASA_LAVA/014_TC1_S_01/FM.dat |
| 014_NASA_LAVA | 014_TC1_S_01 | SRS | 014 TC1, NOMINAL LAVA Unstructured, Level 11 Voronoi Grid | /home/manaswaghe/VScode/HLPW6-TC1/014_NASA_LAVA/014_TC1_S_01/FM.dat |
| 015_NASA_LAVA | 015_TC1_S_01 | SRS | 015 TC1, Structured Overset/Multiblock GRID 1 | /home/manaswaghe/VScode/HLPW6-TC1/015_NASA_LAVA/015_TC1_S_01/FM.dat |

## Warnings / Failures

None.
