# Contributing

This repository is a technical handoff for HLPW6 Test Case 1. Changes should
preserve traceability from a plotted or submitted value back to a Flow360 case
ID and source history.

## Before Editing

1. Read `docs/handoff.md` and `docs/workflows.md`.
2. Create a branch; do not develop directly on the handoff branch.
3. Run `make check` from the repository root.
4. Confirm whether the command you intend to run has cloud-write side effects
   in `scripts/README.md`.

## Data Rules

- Treat `data/processed/final_submission_case_selection.csv` as the source of
  truth for the current 120-case submission selection.
- Keep every selected force and residual history paired and traceable.
- Do not alter raw coefficient histories to apply CMy normalization. Apply the
  documented 2.4 factor only in derived products and record a sidecar or
  manifest entry.
- Do not commit credentials, meshes, raw VTK trees, or surface/volume archives.
- Put compact provenance tables and final deliverables in Git; keep bulk,
  reproducible solver products outside Git.

## Code And Validation

```bash
source .flow_env/bin/activate
make check
```

Black is the repository formatter. Add focused tests when changing selection,
normalization, or exporter behavior. For plot-only changes, record the source
CSV and selection logic alongside the generated figure.

## Submission Changes

Never replace a canonical file under
`outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/` from an
unreviewed script run. Generate staging files, compare rows and checksums,
review CMy sidecars, and document the promotion in the pull request.
