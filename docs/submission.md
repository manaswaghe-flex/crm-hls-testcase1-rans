# HLPW6 Submission Guide

## Canonical Folder

The submission-ready files are under:

```text
outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/
```

Required data files:

- `FM.dat`
- `gridconvergence_FM.dat`
- `nominalgrid_iterative.dat`
- `nominalgrid_cpcf.dat`

`FlowViz/` contains the curated skin-friction views and their manifest. Sidecar
JSON files record the CMy normalization applied to applicable `.dat` files.

## Source Lock

All exported rows must trace to:

```text
data/processed/final_submission_case_selection.csv
```

The lock includes selected case IDs, terminal-leaf status, parent chains,
history paths, iteration counts, coefficients, mesh sizes, fallback reasons,
and ICC gates. A new continuation does not become a submission source until a
new reviewed lock is produced.

## Pitching-Moment Normalization

The required 30-inch reference produces:

```text
CMy_corrected = CMy_Flow360 * 2.4
```

The implementation and tests are in `scripts/cmy_normalization.py` and
`tests/test_cmy_normalization.py`. External solver CMy values must not receive
this Flow360-specific correction.

## Validation Package

`outputs/submission_validation/` contains the source manifests, public
comparison provenance, force sweeps, grid convergence, iterative histories,
ICC metrics, FlowViz, staged final files, completeness audit, and presentation.

Read `outputs/submission_validation/submission_readiness_summary.md` before any
submission. The current package preserves provisional ICC warnings rather than
hiding them.

## Change Procedure

1. Add or update cloud cases without overwriting existing cases.
2. Pull new histories and validate row counts and final pseudo steps.
3. Update the active registry.
4. Rerun selection and ICC analysis.
5. Review all fallback and health-status rows.
6. Create a new versioned selection lock.
7. Export to a staging directory.
8. Compare row manifests, checksums, and CMy sidecars.
9. Promote the staged files only after review.

## HRLES Hybrid Draft

The separate file under
`hrles/outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_H_01/` is not
part of the locked RANS package and is not submission-ready. Its values predate
the longest completed histories retained in the handoff, and additional
production/time-step cases were still pending in the latest local analysis.

Use `hrles/outputs/hlpw6_submission/README.md` as the required preflight note.
Do not copy the hybrid FM draft into an official workshop repository until the
cloud cases are refreshed, temporal convergence is reassessed, and a separate
hybrid selection lock is reviewed.
