import sys
from pathlib import Path

import pandas as pd
import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from submission_selection import (  # noqa: E402
    DEFAULT_SELECTION_LOCK,
    SelectionValidationError,
    get_selected_case,
    load_submission_selection,
    validate_submission_selection,
)


@pytest.fixture()
def valid_lock() -> pd.DataFrame:
    return load_submission_selection(DEFAULT_SELECTION_LOCK)


def test_valid_lock_loads(valid_lock: pd.DataFrame) -> None:
    assert len(valid_lock) == 120
    assert int(valid_lock["included_in_primary_validation"].sum()) == 48


def test_duplicate_keys_fail(valid_lock: pd.DataFrame) -> None:
    duplicate = pd.concat([valid_lock, valid_lock.iloc[[0]]], ignore_index=True)
    with pytest.raises(SelectionValidationError, match="Duplicate selection-lock keys"):
        validate_submission_selection(duplicate, verify_sources=False)


def test_missing_required_primary_row_fails(valid_lock: pd.DataFrame) -> None:
    primary_index = valid_lock.index[valid_lock["included_in_primary_validation"]][0]
    incomplete = valid_lock.drop(index=primary_index)
    with pytest.raises(SelectionValidationError, match="Primary Pointwise scope mismatch"):
        validate_submission_selection(incomplete, verify_sources=False)


def test_nonexistent_force_source_fails(valid_lock: pd.DataFrame) -> None:
    broken = valid_lock.copy()
    broken.loc[broken.index[0], "force_csv"] = "outputs/does-not-exist/forces.csv"
    with pytest.raises(SelectionValidationError, match="do not exist"):
        validate_submission_selection(broken, verify_sources=True)


def test_selected_case_lookup_is_exact(valid_lock: pd.DataFrame) -> None:
    row = get_selected_case(valid_lock, 3, "F1_A", 25)
    assert row["grid_id"] == "F1_A"
    assert int(row["aoa_deg"]) == 25

    with pytest.raises(SelectionValidationError, match="found 0"):
        get_selected_case(valid_lock, 3, "F1", 25)

    with pytest.raises(SelectionValidationError, match="found 0"):
        get_selected_case(valid_lock, 3, "F1_A", 2)


def test_fallback_rows_remain_traceable(valid_lock: pd.DataFrame) -> None:
    fallback = valid_lock[valid_lock["fallback_used"]]
    assert len(fallback) == 4
    assert fallback["fallback_reason"].fillna("").str.strip().ne("").all()
    assert fallback["selection_reason"].fillna("").str.strip().ne("").all()
    assert fallback["selected_case_name"].str.strip().ne("").all()
