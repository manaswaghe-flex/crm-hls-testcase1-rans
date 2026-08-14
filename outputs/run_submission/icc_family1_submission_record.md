# Family 1 ICC Continuation Submission Record

Generated: 2026-07-15

## Outcome

- Family submitted: 1 only
- Planned continuations: 35
- Cloud submissions accepted: 35
- Registry rows appended: 35
- Submission failures: 0
- Registry-write failures: 0
- Existing child names skipped: 0
- Solver version: `release-25.9`
- Child run length: 10,000 additional pseudo steps
- Convergence limiting factor: 0.5
- Active registry grew from 156 to 191 rows.
- Family 1 grid `3a`, AoA 10 was not submitted because it passed the provisional ICC audit; its existing best-available case remains the selected result.

The authoritative per-case record is `icc_failed_case_batch_submission_family1.csv`. It contains every parent and child case name/ID, family, grid, AoA, mesh path, volume mesh ID, project ID, requested steps, convergence limiting factor, expected force CSV, expected residual CSV, and submission result.

## Commands Run

Preflight:

```bash
.flow_env/bin/python scripts/operations/submit_fork_from_case.py \
  --plan-csv outputs/run_submission/icc_failed_case_continuation_plan.csv \
  --family 1 \
  --dry-run
```

Submission:

```bash
.flow_env/bin/python scripts/operations/submit_fork_from_case.py \
  --plan-csv outputs/run_submission/icc_failed_case_continuation_plan.csv \
  --family 1 \
  --submit
```

## Grid Provenance

| Grid | Cases | AoA [deg] | Volume mesh ID | Project ID |
| --- | ---: | --- | --- | --- |
| 3a | 5 | 15, 20, 25, 30, 35 | `vm-8620828d-b07a-4e87-bc01-fd7c634098a4` | `prj-d9074f91-8d32-438c-aeb4-4d8c865c6178` |
| 3b | 6 | 10, 15, 20, 25, 30, 35 | `vm-4c70d97b-7763-446e-95dd-15699c8d16b6` | `prj-6c587570-6e6e-434c-b0fd-13bac9be71ac` |
| 3c | 6 | 10, 15, 20, 25, 30, 35 | `vm-abc3e09f-8ae3-4af1-9c1f-1bcdf6546854` | `prj-f4625911-43ee-4674-98c2-e0f3d7c3ea74` |
| 3d | 6 | 10, 15, 20, 25, 30, 35 | `vm-f881011b-de29-4d5e-abed-ad81e6716bae` | `prj-587f21cb-d7b6-4255-baa8-da0f513aa4f3` |
| 3e | 6 | 10, 15, 20, 25, 30, 35 | `vm-645422de-149d-4f0e-9745-a4aab5acc83e` | `prj-65b781a6-9195-443a-82c0-314a47424cab` |
| 3f | 6 | 10, 15, 20, 25, 30, 35 | `vm-29a5da39-b54b-400b-b890-f0fb5e66627c` | `prj-2e547046-7bc3-42a0-8260-567e77bdcc27` |

The `3f`, AoA 35 child correctly forks from the prior 10k continuation `tc1_f1_3f_aoa35_10k` (`case-ad220e1a-b49d-48c6-afcc-4bc07a97c62f`), producing `tc1_f1_3f_aoa35_10k_icc10k` (`case-d3bb98f3-1f10-450a-be3c-e80dcf020f51`).

## Validation

The submission CSV was joined against the active registry and reviewed continuation plan. All checks passed:

- 35 unique child names and 35 unique child IDs
- all child IDs match their active registry rows
- all parent IDs match the reviewed plan and active registry
- all family, grid, AoA, mesh, volume mesh, and project values match
- all 35 expected force paths are unique
- all 35 expected residual paths are unique
- all statuses in the submission CSV are `submitted`

Immediate cloud status snapshot: 3 running, 32 pending, 0 status-read failures. This is only a point-in-time snapshot and is expected to change.

## Artifacts

- Preflight: `outputs/run_submission/icc_failed_case_batch_preflight_family1.csv`
- Canonical submission and ID record: `outputs/run_submission/icc_failed_case_batch_submission_family1.csv`
- Immediate cloud status: `outputs/run_submission/icc_failed_case_batch_submission_family1_initial_status.txt`
- Active registry: `data/processed/case_registry.csv`
- Follow-up commands: `outputs/run_submission/icc_family1_followup_commands.txt`

SHA-256 checksums at validation time:

```text
99c742384a27d9a8c7ca700828213a1e5e27c4e90c0b8f5e58614ace324a42f8  outputs/run_submission/icc_failed_case_batch_preflight_family1.csv
66e7d3fb931f266a77376a0980cee00469276ea3809538d59a4720d656b708b3  outputs/run_submission/icc_failed_case_batch_submission_family1.csv
df907ac209cddd45f74605dfde8afa376d76f6dc56b3f2c6448962924cd352f3  outputs/run_submission/icc_failed_case_batch_submission_family1_initial_status.txt
324c0652fcedc217ea3e4abc5e0064213e061e8df72a9774cd5b88dfc65f6c44  data/processed/case_registry.csv
```

## Later Result Extraction

Wait until all 35 cases report completion. Then use the commands in `icc_family1_followup_commands.txt`. The pull command selects Family 1 registry rows containing `_icc10k`, writes force and residual histories under the exact paths recorded in the canonical submission CSV, and can generate individual convergence plots. The plan-aware audit command then selects completed extension results while retaining the existing best result for the one Family 1 point that was not extended.
