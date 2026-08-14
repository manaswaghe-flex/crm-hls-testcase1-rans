# ICC Mean/SD Failed 10k Continuation Submissions

Generated: 2026-07-20

Exactly seven completed `icc10k` cases that failed the mean-and-SD-only audit were continued. The slope criterion was not used to select these cases.

## Run Settings

- Parent: each failed completed `icc10k` case.
- Child: corresponding `icc30k` case.
- Additional pseudo steps per child: 20,000.
- Convergence limiting factor: 0.5.
- Submission mode: asynchronous Flow360 fork.
- Initial Flow360 response: `pending` for all seven children.

## Submitted Cases

| Family/Grid | AoA | Child case | Child case ID |
| --- | ---: | --- | --- |
| Family 1 / 3e | 20 | `tc1_f1_3e_aoa20_icc30k` | `case-a275c6a4-c6ba-4507-9bc8-6d7f50b7d0ee` |
| Family 1 / 3e | 25 | `tc1_f1_3e_aoa25_icc30k` | `case-42355d37-259d-4714-b29d-b19ee77b927a` |
| Family 1 / 3e | 35 | `tc1_f1_3e_aoa35_icc30k` | `case-7e91a605-0791-4ac5-9458-d9d4c58f1d39` |
| Family 1 / 3f | 25 | `tc1_f1_3f_aoa25_icc30k` | `case-22f4c769-bac2-4307-9ccf-ffb88cc93428` |
| Family 2 / 4f | 30 | `tc1_f2_4f_aoa30_icc30k` | `case-bec19247-0564-435b-8d29-3f7bc591577b` |
| Family 4 / F2_C | 30 | `tc1_f4_F2_C_aoa30_clf05_10k_icc30k` | `case-f2dfc36d-ed46-4b4c-a930-f8714ce0e3c3` |
| Family 4 / F2_D | 30 | `tc1_f4_F2_D_aoa30_icc30k` | `case-5fd0e078-3836-4bec-a951-b5009c0d6ab5` |

## Validation

- Preflight selected exactly 7 cases: Family 1 = 4, Family 2 = 1, Family 4 = 2.
- No proposed child name existed in the active registry before submission.
- All seven cloud submissions succeeded.
- All seven child IDs were appended to `data/processed/case_registry.csv` with the expected parent IDs.
- No submission or registry-write failure was reported.

The consolidated machine-readable record is `outputs/run_submission/icc_mean_sd_failed_10k_extension_submissions_20260720.csv`.
