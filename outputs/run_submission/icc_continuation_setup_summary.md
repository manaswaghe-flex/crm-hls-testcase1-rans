# ICC Continuation Setup Summary

This is a setup-only manifest. No Flow360 case was submitted, forked, polled, or downloaded.

## Decision Rule

- Audit source: `outputs/convergence/icc/icc_case_summary.csv`.
- The audit is explicitly provisional/advisory (`PROVISIONAL_ICC`).
- Cases that remain `FAIL/NEEDS_MORE_ITERATIONS` or `MIXED` are proposed for one additional 10,000-step child.
- Cases that pass are kept at their current best available result.
- Continuations use the existing `scripts/operations/submit_fork_from_case.py` workflow with convergence limiting factor 0.5, matching prior long-run continuation setup.
- `_icc10k` denotes 10,000 additional child iterations. It is not a cumulative target.
- The existing fork script now accepts the reviewed plan CSV and one `--family` filter, so the 113 independent cloud cases can be launched through four controlled family-level invocations.

## Counts

- Audited grid/AoA cases: 120
- Proposed continuations: 113
- Passed and retained without continuation: 7
- Proposed child-name collisions with registry: 0
- Existing longer histories substituted for stale audit selections: 10

## Passed Cases Kept

- `tc1_f1_3a_aoa10` (1/3a, AoA 10)
- `tc1_f2_4a_aoa10` (2/4a, AoA 10)
- `tc1_f2_4a_aoa35` (2/4a, AoA 35)
- `tc1_f2_4b_aoa10` (2/4b, AoA 10)
- `tc1_f2_4c_aoa10` (2/4c, AoA 10)
- `tc1_f4_F2_A_aoa15` (4/F2_A, AoA 15)
- `tc1_f4_F2_D_aoa15` (4/F2_D, AoA 15)

## Existing Longer Histories Used As Parents

- `tc1_f3_F1_B_aoa10` -> `tc1_f3_F1_B_aoa10_clf05` (4,000 cumulative steps locally available)
- `tc1_f3_F1_B_aoa25` -> `tc1_f3_F1_B_aoa25_clf05_10k` (12,000 cumulative steps locally available)
- `tc1_f3_F1_C_aoa25` -> `tc1_f3_F1_C_aoa25_clf05_10k` (12,000 cumulative steps locally available)
- `tc1_f3_F1_C_aoa30` -> `tc1_f3_F1_C_aoa30_clf05_10k` (12,000 cumulative steps locally available)
- `tc1_f3_F1_C_aoa35` -> `tc1_f3_F1_C_aoa35_10k` (12,000 cumulative steps locally available)
- `tc1_f4_F2_B_aoa10` -> `tc1_f4_F2_B_aoa10_clf05` (4,000 cumulative steps locally available)
- `tc1_f4_F2_B_aoa25` -> `tc1_f4_F2_B_aoa25_10k` (10,000 cumulative steps locally available)
- `tc1_f4_F2_C_aoa25` -> `tc1_f4_F2_C_aoa25_clf05_10k` (12,000 cumulative steps locally available)
- `tc1_f4_F2_C_aoa30` -> `tc1_f4_F2_C_aoa30_clf05_10k` (12,000 cumulative steps locally available)
- `tc1_f4_F2_C_aoa35` -> `tc1_f4_F2_C_aoa35_10k` (12,000 cumulative steps locally available)

Every substituted current-best history was checked locally with the same provisional ICC logic and still requires more iterations.

## Files

- Continuation plan: `outputs/run_submission/icc_failed_case_continuation_plan.csv`
- Four family preflight commands and four commented submission commands: `outputs/run_submission/icc_failed_case_fork_commands.txt`
- Future status/pull/value workflow: `outputs/run_submission/icc_continuation_future_workflow.txt`
- Merged staged/future values: `outputs/run_submission/icc_post_extension_best_available_values.csv`

## Safety

The command file is plain text and was not executed. Its submission commands are commented out. Actual cloud submission still requires removing the comment from one family command and retaining the explicit `--submit` flag. The proposed child names are absent from the active registry as of setup time.

## Validation

- Existing ICC audit script compiles successfully.
- Plan contains 120 unique family/grid/AoA keys: 113 extensions and 7 retained passes.
- All proposed parent case IDs match the active registry.
- All 113 proposed child names are unique and have no active-registry collision.
- Command manifest contains four safe family preflight commands and four commented family submission commands; none were executed.
- Staged values CSV contains 120 rows and finite CL/CD/CMy final and final-5% mean values.
- An isolated temporary-data test confirmed that the plan-aware values workflow switches from the current parent to a registered child result and stitches the chain correctly once that child CSV exists.
- Batch preflight selection was validated without importing Flow360: Family 1 selects 35 children, Family 2 selects 32, Family 3 selects 24, and Family 4 selects 22.
- Batch safety tests confirmed that an existing child is skipped on resume, a mismatched parent case ID rejects the full preflight, and legacy single-case arguments remain accepted.
