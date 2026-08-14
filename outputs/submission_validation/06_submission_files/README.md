# Submission Staging Evidence

This directory contains a reviewed staging copy of the four HLPW6 `.dat` files,
the exporter diagnostics, and row/checksum comparisons produced by the final
selection lock.

- `relocked_staging/` is a validation copy, not the canonical submission.
- `relocked_diagnostics/` records exporter selections and CMy normalization.
- `relocked_submission_before_after.csv` compares the prior and relocked rows.
- `relocked_submission_row_manifest.csv` identifies each staged data row.
- `relocked_submission_manifest_sha256.txt` records staging checksums.

The canonical deliverables are in:

```text
outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/
```

Do not replace canonical files until the staging diff, manifests, diagnostics,
and CMy sidecars have been reviewed together.
