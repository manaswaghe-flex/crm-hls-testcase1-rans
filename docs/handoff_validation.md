# Handoff Validation

Validated on 2026-08-14 before publication.

## Repository Checks

| Check | Result |
| --- | --- |
| Black formatting | PASS for every retained RANS and HRLES Python file |
| Python compilation | PASS for `scripts/`, `hrles/scripts/`, and `tests/` |
| Unit/integrity tests | PASS, 22 tests |
| Safe CLI help checks | PASS, 34 RANS commands and 11 HRLES commands |
| ParaView CLI help | SKIPPED under CPython; requires `pvpython` |
| YAML parsing | PASS for all four files under `configs/` and the HRLES case registry |
| Python environment consistency | PASS, `pip check` found no broken requirements |
| Credential/secret pattern scan | PASS, no candidate secrets found |
| GitHub individual-file limit | PASS, no retained file exceeds 100 MB |

## Data Closure

| Item | Validated value |
| --- | ---: |
| Registry rows | 371 unique case names and IDs |
| Run-matrix rows | 132 unique family/grid/AoA combinations |
| Locked submission rows | 120 |
| Completed selected cases | 120 |
| Primary Pointwise validation rows | 48 |
| Explicit fallback rows | 4 |
| Retained selected force histories | 120 |
| Retained selected residual histories | 120 |
| FlowViz images | 24, all size- and SHA256-validated |

## HRLES Closure

| Item | Validated value |
| --- | ---: |
| Completed parent/continuation force segments | 13 |
| Matching nonlinear-residual segments | 13 |
| AoAs represented by longest-completed aggregate | 6 |
| Reviewed force-history plots | 6 |
| Reviewed top-view CfVec images | 6 |
| HRLES manifest entries | 232 imported/documentation files |

The HRLES config preserves the project ID, mesh ID, completed chains, four
production-extension IDs, and three matched AoA 35 time-step-study IDs. The
hybrid FM draft has six AoA rows and a validated 2.4 CMy-normalization sidecar,
but it is intentionally not classified as a final submission lock.

ICC labels in the lock are 38 `PASS_STEADY`, 3 `PASS_OSCILLATORY`, and 79
`PROVISIONAL_ICC_FAIL`. The provisional label is retained intentionally because
the workshop's "essentially zero slope" language does not provide a numerical
threshold.

## Submission Closure

The canonical submission contains exactly four top-level `.dat` files:

- `FM.dat`
- `gridconvergence_FM.dat`
- `nominalgrid_iterative.dat`
- `nominalgrid_cpcf.dat`

Each canonical file is byte-identical to its reviewed copy under
`outputs/submission_validation/06_submission_files/relocked_staging/` before
Git line-ending normalization. CMy sidecars and exporter diagnostics are
retained next to the canonical package.

This closure applies to `004_TC1_R_01`. The separate `004_TC1_H_01` file under
`hrles/` is a historical draft with a documented mismatch against the longest
completed histories and must be rebuilt after HRLES follow-on cases are
resolved.

## Scope Reduction

The combined Git handoff is approximately 508 MB before Git compression. More
than 48 GB of RANS raw volume/surface products and about 12 GB of HRLES
ParaView/surface products were excluded. The RANS originals are in the ignored
quarantine at `.local/handoff_archive/2026-08-14/`; HRLES recovery uses the
recorded Flow360 case IDs and the separate source workspace when still present.
