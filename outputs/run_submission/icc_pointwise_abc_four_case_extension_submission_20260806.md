# Pointwise A/B/C ICC Follow-Up Continuations

Submitted: 2026-08-06

All four cases were submitted asynchronously with 20,000 additional pseudo steps and convergence limiting factor 0.5. The active case registry was updated after each successful cloud submission. The first post-submit status check reported `PREPROCESSING` for every case.

| Grid | AoA | Parent case | Parent ID | Child case | Child ID | Projected cumulative steps | Initial status |
| --- | ---: | --- | --- | --- | --- | ---: | --- |
| F1_A | 25 | `tc1_f3_F1_A_aoa25_icc30k` | `case-e8be2340-ee0e-413f-80d0-bc7a61f3af44` | `tc1_f3_F1_A_aoa25_icc50k` | `case-759bb9eb-4fcc-47e2-a3cb-9e93f6d87f24` | 52,000 | PREPROCESSING |
| F1_B | 25 | `tc1_f3_F1_B_aoa25_clf05_10k_icc30k` | `case-66eaf8fc-3783-4f7a-917e-c468eefc8d33` | `tc1_f3_F1_B_aoa25_clf05_10k_icc50k` | `case-a31e9518-8b83-4f1f-8775-1d97b2d65658` | 62,000 | PREPROCESSING |
| F1_B | 35 | `tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc20k` | `case-a8e70872-1b13-43b0-9a79-9bea8426ed9a` | `tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc40k` | `case-9908cbcd-7859-4a87-a3ee-7ea6d44badaf` | 67,000 | PREPROCESSING |
| F1_C | 25 | `tc1_f3_F1_C_aoa25_clf05_10k_icc30k` | `case-72041d4c-ddf3-4783-8d61-30bc95c2450c` | `tc1_f3_F1_C_aoa25_clf05_10k_icc50k` | `case-390034fa-5057-4f2f-9041-b3d72bfad0a3` | 62,000 | PREPROCESSING |

## Result Pull Targets

- `outputs/convergence/csv/forces/tc1_f3_F1_A_aoa25_icc50k_total_forces.csv`
- `outputs/convergence/csv/forces/tc1_f3_F1_B_aoa25_clf05_10k_icc50k_total_forces.csv`
- `outputs/convergence/csv/forces/tc1_f3_F1_B_aoa35_clf05_15k_from10k_icc40k_total_forces.csv`
- `outputs/convergence/csv/forces/tc1_f3_F1_C_aoa25_clf05_10k_icc50k_total_forces.csv`
- Corresponding residual files use the suffix `_nonlinear_residuals.csv` under `outputs/convergence/csv/residuals/`.

## Recheck

After completion, stitch each child onto its exact parent chain and rerun the mean, W20 slope, steady W20 SD, and established-oscillation SD-stability checks. F1_A AoA 25 should retain a caution that its relative CMy mean metric is sensitive because the mean is nearly zero.
