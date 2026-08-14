# Handoff Validation

Validated on 2026-08-14 before publication.

## Repository Checks

| Check | Result |
| --- | --- |
| Black formatting | PASS for every retained Python file |
| Python compilation | PASS for `scripts/` and `tests/` |
| Unit/integrity tests | PASS, 16 tests |
| Safe CLI help checks | PASS, 34 of 34 applicable argparse commands |
| ParaView CLI help | SKIPPED under CPython; requires `pvpython` |
| YAML parsing | PASS for all four files under `configs/` |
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

## Scope Reduction

The Git handoff is approximately 323 MB before Git compression. More than 48 GB
of raw volume/surface products and broad regenerable output trees were excluded
from Git. Their original local copies were moved to the ignored quarantine at
`.local/handoff_archive/2026-08-14/` for reversible cleanup.
