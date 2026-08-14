# All-Case ICC Three-Requirement Table

The slope requirement uses only `abs(W20 normalized slope) <= 1e-4`; W20/W10/W5 slope ordering is intentionally ignored.

| Family | Grid | AoA | Selected case | Mean | W20 slope | SD | Overall |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3a | 10 | `tc1_f1_3a_aoa10` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 1 | 3a | 15 | `tc1_f1_3a_aoa15_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3a | 20 | `tc1_f1_3a_aoa20_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3a | 25 | `tc1_f1_3a_aoa25_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3a | 30 | `tc1_f1_3a_aoa30_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3a | 35 | `tc1_f1_3a_aoa35_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3b | 10 | `tc1_f1_3b_aoa10_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3b | 15 | `tc1_f1_3b_aoa15_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3b | 20 | `tc1_f1_3b_aoa20_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3b | 25 | `tc1_f1_3b_aoa25_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3b | 30 | `tc1_f1_3b_aoa30_icc30k` | PASS | FAIL (CL,CMy) | FAIL (CMy) | FAIL |
| 1 | 3b | 35 | `tc1_f1_3b_aoa35_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3c | 10 | `tc1_f1_3c_aoa10_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3c | 15 | `tc1_f1_3c_aoa15_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3c | 20 | `tc1_f1_3c_aoa20_icc30k` | PASS | PASS | PASS | PASS_OSCILLATORY |
| 1 | 3c | 25 | `tc1_f1_3c_aoa25_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3c | 30 | `tc1_f1_3c_aoa30_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3c | 35 | `tc1_f1_3c_aoa35_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 1 | 3d | 10 | `tc1_f1_3d_aoa10_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3d | 15 | `tc1_f1_3d_aoa15_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 1 | 3d | 20 | `tc1_f1_3d_aoa20_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3d | 25 | `tc1_f1_3d_aoa25_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3d | 30 | `tc1_f1_3d_aoa30_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3d | 35 | `tc1_f1_3d_aoa35_icc30k` | FAIL (CMy) | FAIL (CL,CD,CMy) | FAIL (CMy) | FAIL |
| 1 | 3e | 10 | `tc1_f1_3e_aoa10_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3e | 15 | `tc1_f1_3e_aoa15_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 1 | 3e | 20 | `tc1_f1_3e_aoa20_icc30k` | PASS | PASS | PASS | PASS_STEADY |
| 1 | 3e | 25 | `tc1_f1_3e_aoa25_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 1 | 3e | 30 | `tc1_f1_3e_aoa30_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 1 | 3e | 35 | `tc1_f1_3e_aoa35_icc30k` | FAIL (CMy) | FAIL (CL,CD,CMy) | FAIL (CMy) | FAIL |
| 1 | 3f | 10 | `tc1_f1_3f_aoa10_icc10k` | PASS | FAIL (CL) | PASS | FAIL |
| 1 | 3f | 15 | `tc1_f1_3f_aoa15_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 1 | 3f | 20 | `tc1_f1_3f_aoa20_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 1 | 3f | 25 | `tc1_f1_3f_aoa25_icc10k` | FAIL (CMy) | FAIL (CL,CD,CMy) | FAIL (CMy) | FAIL |
| 1 | 3f | 30 | `tc1_f1_3f_aoa30_icc10k` | PASS | FAIL (CL,CD,CMy) | FAIL (CMy) | FAIL |
| 1 | 3f | 35 | `tc1_f1_3f_aoa35_10k_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 2 | 4a | 10 | `tc1_f2_4a_aoa10` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 2 | 4a | 15 | `tc1_f2_4a_aoa15_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4a | 20 | `tc1_f2_4a_aoa20_icc30k` | PASS | FAIL (CL,CD) | FAIL (CMy) | FAIL |
| 2 | 4a | 25 | `tc1_f2_4a_aoa25_icc30k` | PASS | PASS | PASS | PASS_OSCILLATORY |
| 2 | 4a | 30 | `tc1_f2_4a_aoa30_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4a | 35 | `tc1_f2_4a_aoa35` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 2 | 4b | 10 | `tc1_f2_4b_aoa10` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 2 | 4b | 15 | `tc1_f2_4b_aoa15_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4b | 20 | `tc1_f2_4b_aoa20_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4b | 25 | `tc1_f2_4b_aoa25_icc30k` | PASS | FAIL (CL) | FAIL (CMy) | FAIL |
| 2 | 4b | 30 | `tc1_f2_4b_aoa30_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4b | 35 | `tc1_f2_4b_aoa35_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 2 | 4c | 10 | `tc1_f2_4c_aoa10` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 2 | 4c | 15 | `tc1_f2_4c_aoa15_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4c | 20 | `tc1_f2_4c_aoa20_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4c | 25 | `tc1_f2_4c_aoa25_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4c | 30 | `tc1_f2_4c_aoa30_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4c | 35 | `tc1_f2_4c_aoa35_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4d | 10 | `tc1_f2_4d_aoa10_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4d | 15 | `tc1_f2_4d_aoa15_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 2 | 4d | 20 | `tc1_f2_4d_aoa20_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4d | 25 | `tc1_f2_4d_aoa25_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4d | 30 | `tc1_f2_4d_aoa30_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4d | 35 | `tc1_f2_4d_aoa35_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4e | 10 | `tc1_f2_4e_aoa10_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 2 | 4e | 15 | `tc1_f2_4e_aoa15_icc20k` | PASS | FAIL (CL,CD) | PASS | FAIL |
| 2 | 4e | 20 | `tc1_f2_4e_aoa20_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4e | 25 | `tc1_f2_4e_aoa25_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4e | 30 | `tc1_f2_4e_aoa30_icc30k` | PASS | PASS | FAIL (CMy) | FAIL |
| 2 | 4e | 35 | `tc1_f2_4e_aoa35_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 2 | 4f | 10 | `tc1_f2_4f_aoa10_icc10k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4f | 15 | `tc1_f2_4f_aoa15_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 2 | 4f | 20 | `tc1_f2_4f_aoa20_icc10k` | PASS | PASS | PASS | PASS_STEADY |
| 2 | 4f | 25 | `tc1_f2_4f_aoa25_icc10k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 2 | 4f | 30 | `tc1_f2_4f_aoa30_icc10k` | PASS | FAIL (CL) | FAIL (CMy) | FAIL |
| 2 | 4f | 35 | `tc1_f2_4f_aoa35_10k_icc10k` | PASS | FAIL (CL,CD) | PASS | FAIL |
| 3 | F1_A | 10 | `tc1_f3_F1_A_aoa10_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 3 | F1_A | 15 | `tc1_f3_F1_A_aoa15_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 3 | F1_A | 20 | `tc1_f3_F1_A_aoa20_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 3 | F1_A | 25 | `tc1_f3_F1_A_aoa25_icc30k` | FAIL (CMy) | PASS | PASS | FAIL |
| 3 | F1_A | 30 | `tc1_f3_F1_A_aoa30_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 3 | F1_A | 35 | `tc1_f3_F1_A_aoa35_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 3 | F1_B | 10 | `tc1_f3_F1_B_aoa10_clf05_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 3 | F1_B | 15 | `tc1_f3_F1_B_aoa15_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 3 | F1_B | 20 | `tc1_f3_F1_B_aoa20_icc20k` | PASS | FAIL (CL,CD) | PASS | FAIL |
| 3 | F1_B | 25 | `tc1_f3_F1_B_aoa25_clf05_10k_icc30k` | PASS | FAIL (CL,CD) | FAIL (CMy) | FAIL |
| 3 | F1_B | 30 | `tc1_f3_F1_B_aoa30_clf05_10k_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 3 | F1_B | 35 | `tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc20k` | PASS | FAIL (CL,CD,CMy) | FAIL (CMy) | FAIL |
| 3 | F1_C | 10 | `tc1_f3_F1_C_aoa10_icc10k` | PASS | FAIL (CL) | PASS | FAIL |
| 3 | F1_C | 15 | `tc1_f3_F1_C_aoa15_icc10k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 3 | F1_C | 20 | `tc1_f3_F1_C_aoa20_icc20k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 3 | F1_C | 25 | `tc1_f3_F1_C_aoa25_clf05_10k_icc30k` | PASS | FAIL (CL,CD) | FAIL (CMy) | FAIL |
| 3 | F1_C | 30 | `tc1_f3_F1_C_aoa30_clf05_10k_icc10k` | PASS | FAIL (CL) | PASS | FAIL |
| 3 | F1_C | 35 | `tc1_f3_F1_C_aoa35_10k_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 3 | F1_D | 10 | `tc1_f3_F1_D_aoa10_icc10k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 3 | F1_D | 15 | `tc1_f3_F1_D_aoa15_icc10k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 3 | F1_D | 20 | `tc1_f3_F1_D_aoa20_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 3 | F1_D | 25 | `tc1_f3_F1_D_aoa25_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 3 | F1_D | 30 | `tc1_f3_F1_D_aoa30_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 3 | F1_D | 35 | `tc1_f3_F1_D_aoa35_20k` | FAIL (CMy) | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_A | 10 | `tc1_f4_F2_A_aoa10_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 4 | F2_A | 15 | `tc1_f4_F2_A_aoa15_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_A | 20 | `tc1_f4_F2_A_aoa20_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 4 | F2_A | 25 | `tc1_f4_F2_A_aoa25_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_A | 30 | `tc1_f4_F2_A_aoa30_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 4 | F2_A | 35 | `tc1_f4_F2_A_aoa35_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_B | 10 | `tc1_f4_F2_B_aoa10_clf05_icc20k` | PASS | PASS | PASS | PASS_STEADY |
| 4 | F2_B | 15 | `tc1_f4_F2_B_aoa15_icc20k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 4 | F2_B | 20 | `tc1_f4_F2_B_aoa20_icc20k` | PASS | FAIL (CL) | PASS | FAIL |
| 4 | F2_B | 25 | `tc1_f4_F2_B_aoa25_10k_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_B | 30 | `tc1_f4_F2_B_aoa30_clf05_10k_icc30k` | PASS | PASS | PASS | PASS_STEADY |
| 4 | F2_B | 35 | `tc1_f4_F2_B_aoa35_clf05_10k_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_C | 10 | `tc1_f4_F2_C_aoa10_icc10k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 4 | F2_C | 15 | `tc1_f4_F2_C_aoa15_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_C | 20 | `tc1_f4_F2_C_aoa20_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_C | 25 | `tc1_f4_F2_C_aoa25_clf05_10k_icc10k` | PASS | FAIL (CL) | PASS | FAIL |
| 4 | F2_C | 30 | `tc1_f4_F2_C_aoa30_clf05_10k_icc30k` | PASS | PASS | PASS | PASS_OSCILLATORY |
| 4 | F2_C | 35 | `tc1_f4_F2_C_aoa35_10k_icc20k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_D | 10 | `tc1_f4_F2_D_aoa10_icc10k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 4 | F2_D | 15 | `tc1_f4_F2_D_aoa15_icc10k` | PASS | FAIL (CL,CMy) | PASS | FAIL |
| 4 | F2_D | 20 | `tc1_f4_F2_D_aoa20_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_D | 25 | `tc1_f4_F2_D_aoa25_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
| 4 | F2_D | 30 | `tc1_f4_F2_D_aoa30_icc10k` | PASS | FAIL (CL,CD,CMy) | FAIL (CMy) | FAIL |
| 4 | F2_D | 35 | `tc1_f4_F2_D_aoa35_20k_icc10k` | PASS | FAIL (CL,CD,CMy) | PASS | FAIL |
