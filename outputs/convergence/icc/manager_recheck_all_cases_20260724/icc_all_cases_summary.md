# All-Case ICC Recheck Summary

Generated: 2026-07-24

## Scope And Refresh

- Physical Family/Grid/AoA cases evaluated: 120.
- Candidate baseline/continuation cases refreshed from Flow360: 132.
- Cloud status: 128 completed, 4 error, 0 case-uploaded/non-completed.
- Newer candidates rejected in favor of the last valid completed history: 4.
- Selected histories with a data warning: 1.
- Missing selected histories: 0.
- Completed candidates with non-finite residual values: 0.
- Completed candidates with non-positive residual values: 0.
- Completed candidates with force/residual endpoint mismatch: 0.
- Completed candidates with an adjacent residual jump above four decades in W20: 0.

Only actual residual fields (`0_cont` through `5_nuHat`) were used for residual quality checks. Step/index metadata were excluded from positivity and log-jump checks.

## Three ICC Requirements Used

1. **Mean:** the spread among W20, W10, and W5 means is below 1% for CL, CD, and CMy.
2. **W20 slope:** `abs(W20 normalized slope) <= 1e-4` for CL, CD, and CMy. Slope ordering is ignored.
3. **SD:** either W20 relative SD is below 1% for all coefficients (steady path), or W20/W10/W5 SD spread is below 1% for all coefficients with established oscillation evidence (oscillatory path).

## Outcome

- Total pass: 41 / 120.
- PASS_STEADY: 38.
- PASS_OSCILLATORY: 3.
- FAIL: 79.
- Cases failing mean: 5.
- Cases failing W20 slope: 68.
- Cases failing both available SD paths: 22.
- Cases passing mean and SD when slope is ignored: 96 / 120.

### Passing Cases

- Family 1 (21): `3a@15`, `3a@20`, `3a@25`, `3a@30`, `3a@35`, `3b@10`, `3b@15`, `3b@20`, `3b@25`, `3b@35`, `3c@10`, `3c@15`, `3c@20`, `3c@25`, `3c@30`, `3d@10`, `3d@20`, `3d@25`, `3d@30`, `3e@10`, `3e@20`
- Family 2 (12): `4a@25`, `4a@30`, `4b@15`, `4b@20`, `4b@30`, `4c@15`, `4c@35`, `4d@10`, `4d@35`, `4e@20`, `4f@10`, `4f@20`
- Family 3 (3): `F1_A@10`, `F1_A@30`, `F1_B@10`
- Family 4 (5): `F2_A@10`, `F2_A@30`, `F2_B@10`, `F2_B@30`, `F2_C@30`

### Failure Patterns

| Failed requirements | Cases |
| --- | --- |
| W20_SLOPE | 55 |
| NONE | 41 |
| SD | 10 |
| W20_SLOPE+SD | 9 |
| MEAN+W20_SLOPE+SD | 3 |
| MEAN | 1 |
| MEAN+W20_SLOPE | 1 |

### Coefficient-Level Failure Counts

| Requirement | Coefficient | Failures |
| --- | --- | --- |
| Mean | CL | 0 |
| Mean | CD | 0 |
| Mean | CMy | 5 |
| W20 slope | CL | 68 |
| W20 slope | CD | 42 |
| W20 slope | CMy | 47 |
| Steady W20 SD | CL | 0 |
| Steady W20 SD | CD | 0 |
| Steady W20 SD | CMy | 26 |
| Oscillatory SD stability | CL | 94 |
| Oscillatory SD stability | CD | 98 |
| Oscillatory SD stability | CMy | 94 |

## Rejected Newer Continuations

| Family | Grid | AoA | Rejected newer case | Cloud status | Rows | Final step | Why rejected |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3f | 25.0 | tc1_f1_3f_aoa25_icc30k | ERROR | 1949 | 19480.0 | cloud_status=ERROR; cloud_success=false |
| 2 | 4f | 30.0 | tc1_f2_4f_aoa30_icc30k | ERROR | 69 | 680.0 | cloud_status=ERROR; cloud_success=false |
| 3 | F1_D | 35.0 | tc1_f3_F1_D_aoa35_20k_icc10k | ERROR | 34 | 330.0 | cloud_status=ERROR; cloud_success=false |
| 4 | F2_D | 30.0 | tc1_f4_F2_D_aoa30_icc30k | ERROR | 156 | 1550.0 | cloud_status=ERROR; cloud_success=false |

These histories were pulled and retained locally for diagnosis, but were not used as the best available result because their cloud run was not completed successfully.

## Selected-History Warnings

| Family | Grid | AoA | Selected case | Warning |
| --- | --- | --- | --- | --- |
| 4 | F2_A | 10.0 | tc1_f4_F2_A_aoa10_icc20k | completed result has fewer than 10 direct force rows; completed result has fewer than 10 direct residual rows; stitched metrics are dominated by completed parent history |

The two-row F2_A AoA 10 child is a completed zero-step continuation with finite, positive, low residuals. It is retained as a completed endpoint, but its ICC metrics are effectively determined by the stitched parent histories; this is an anomaly warning, not proof of data corruption.

## Output Tables

- `latest_valid_selection.csv`: one selected completed history per physical case.
- `rejected_newer_candidates.csv`: incomplete/error descendants and fallback reasons.
- `icc_three_requirement_case_table.csv`: per-case pass/fail for all three requirements.
- `icc_coefficient_details.csv`: all coefficient metrics and gates.
- `icc_mean_criterion_breakdown.csv`: W20/W10/W5 mean details and reasons.
- `icc_slope_criterion_breakdown.csv`: W20 slope details and reasons.
- `icc_sd_criterion_breakdown.csv`: steady and oscillatory SD details and reasons.
- `icc_passing_cases.csv` and `icc_failing_cases.csv`: convenient subsets.

## Validation

- Selection rows: 120 (expected 120).
- Case table rows: 120 (expected 120).
- Coefficient rows: 360 (expected 360).
- Window rows: 1080 expected from three windows per coefficient.
- Slope ordering used in verdict: False.
- Selected cloud statuses not completed: 0.
