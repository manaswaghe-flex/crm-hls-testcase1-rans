#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
source .flow_env/bin/activate
export MPLCONFIGDIR=/tmp/matplotlib
python scripts/plotting_analysis/build_submission_validation_package.py --public-root /tmp/HLPW6-TC1-latest --selection-lock outputs/submission_validation/final_submission_case_selection.csv --overwrite
python -m py_compile scripts/cmy_normalization.py scripts/submission_selection.py scripts/export/*.py scripts/plotting_analysis/*.py
pytest -q tests/test_cmy_normalization.py tests/test_submission_selection.py
