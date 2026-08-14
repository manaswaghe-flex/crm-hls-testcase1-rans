# HLPW6 TC1 Flow360 RANS Submission-Validation Package

This package validates the exact latest-valid Pointwise F1/F2 force selections,
formal W20/W10/W05 iterative evidence, public `TC1_R` context, F2_D FlowViz,
and staged HLPW6 files. The workflow reads the locked histories and does not
replace the canonical submission files.

## Directory map

- `00_data_audit/`: repository, CMy, case-selection, and public-source provenance.
- `01_force_sweeps/`: CL/CD/corrected-CMy AoA plots and curve manifest.
- `02_grid_convergence/`: six-AoA grid plots and sequence metrics.
- `03_iterative_convergence/`: stitched histories and ICC-overlay figures.
- `04_icc_audit/`: exact window metrics and every pass/fail gate.
- `05_flowviz/`: F2_D Cp/Cf top views, paired figures, contact sheets, and manifest.
- `06_submission_files/`: staged `.dat` files, comparisons, diagnostics, and checksums.
- `scripts_and_logs/`: reproducibility scripts, searches, commands, and logs.

## Regeneration

```bash
cd /path/to/crm-hls-testcase1-rans
source .flow_env/bin/activate
export MPLCONFIGDIR=/tmp/matplotlib
python scripts/plotting_analysis/build_submission_validation_package.py --public-root /tmp/HLPW6-TC1-latest --selection-lock data/processed/final_submission_case_selection.csv --overwrite
```

## Interpretation cautions

- ICC is advisory and labeled provisional because no official executable zero-slope threshold was found.
- Grid flattening does not by itself prove asymptotic convergence; AoA 35 is post-stall.
- External CMy values are never multiplied by the Flow360 2.4 correction.
- FlowViz fallback sources are explicit in `05_flowviz/flowviz_source_manifest.csv`.
- The canonical submission under `outputs/hlpw6_submission/` is not overwritten
  by this workflow.

Public repository commit: `566d364dc6d59091125c83ab20c58ded6f0c3a5b`.
