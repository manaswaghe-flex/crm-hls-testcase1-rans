"""Authoritative HLPW6 TC1 submission-selection lock helpers.

The lock is deliberately strict: case lookup uses the exact
``(family, grid_id, aoa_deg)`` key and never falls back to filename or case-name
substring matching.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Iterable

import numpy as np
import pandas as pd


SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from cmy_normalization import CMY_CORRECTION_FACTOR
from common_paths import REPO_ROOT


DEFAULT_SELECTION_LOCK = REPO_ROOT / "data" / "processed" / "final_submission_case_selection.csv"

KEY_COLUMNS = ("family", "grid_id", "aoa_deg")
AOAS = (10, 15, 20, 25, 30, 35)
POINTWISE_GRIDS = {
    3: ("F1_A", "F1_B", "F1_C", "F1_D"),
    4: ("F2_A", "F2_B", "F2_C", "F2_D"),
}
REQUIRED_COLUMNS = {
    "selection_version",
    "family",
    "family_label",
    "grid_id",
    "grid_name",
    "aoa_deg",
    "included_in_primary_validation",
    "included_in_submission",
    "selected_case_name",
    "selected_case_id",
    "selected_case_status",
    "selected_parent_case_name",
    "parent_chain",
    "terminal_leaf",
    "force_csv",
    "residual_csv",
    "surface_case_name",
    "surface_case_id",
    "surface_output_source",
    "unique_total_iterations",
    "CL",
    "CD",
    "CMy_raw",
    "CMy_corrected",
    "CMy_correction_factor",
    "ICC_status",
    "health_status",
    "fallback_used",
    "fallback_reason",
    "selection_reason",
    "source_selection_file",
    "selection_timestamp",
    "notes",
}


class SelectionValidationError(ValueError):
    """Raised when a submission-selection lock is incomplete or inconsistent."""


def _as_bool(series: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False)
    return series.fillna("").astype(str).str.strip().str.casefold().isin({"1", "true", "yes", "y"})


def _repo_path(value: object) -> Path:
    path = Path(str(value))
    return path if path.is_absolute() else REPO_ROOT / path


def _required_pointwise_keys() -> set[tuple[int, str, int]]:
    return {
        (family, grid, aoa)
        for family, grids in POINTWISE_GRIDS.items()
        for grid in grids
        for aoa in AOAS
    }


def validate_submission_selection(
    frame: pd.DataFrame,
    *,
    verify_sources: bool = True,
    require_pointwise: bool = True,
) -> pd.DataFrame:
    """Validate and return a normalized copy of a selection lock."""

    missing_columns = sorted(REQUIRED_COLUMNS.difference(frame.columns))
    if missing_columns:
        raise SelectionValidationError(
            "Selection lock is missing columns: " + ", ".join(missing_columns)
        )

    output = frame.copy(deep=True)
    output["family"] = pd.to_numeric(output["family"], errors="raise").astype(int)
    output["aoa_deg"] = pd.to_numeric(output["aoa_deg"], errors="raise").astype(int)
    output["grid_id"] = output["grid_id"].astype(str).str.strip()
    for column in (
        "included_in_primary_validation",
        "included_in_submission",
        "terminal_leaf",
        "fallback_used",
    ):
        output[column] = _as_bool(output[column])

    duplicate = output.duplicated(list(KEY_COLUMNS), keep=False)
    if duplicate.any():
        keys = output.loc[duplicate, list(KEY_COLUMNS)].drop_duplicates().to_dict("records")
        raise SelectionValidationError(f"Duplicate selection-lock keys: {keys}")

    for column in ("selected_case_name", "selected_case_id", "force_csv"):
        blank = output[column].isna() | output[column].astype(str).str.strip().eq("")
        if blank.any():
            keys = output.loc[blank, list(KEY_COLUMNS)].to_dict("records")
            raise SelectionValidationError(f"Missing {column} for keys: {keys}")

    for column in ("CL", "CD", "CMy_raw", "CMy_corrected", "CMy_correction_factor"):
        output[column] = pd.to_numeric(output[column], errors="coerce")
        bad = ~np.isfinite(output[column].to_numpy(float))
        if bad.any():
            keys = output.loc[bad, list(KEY_COLUMNS)].to_dict("records")
            raise SelectionValidationError(f"Non-finite {column} for keys: {keys}")

    if not np.allclose(
        output["CMy_correction_factor"].to_numpy(float),
        CMY_CORRECTION_FACTOR,
        rtol=0,
        atol=1.0e-12,
    ):
        raise SelectionValidationError("CMy_correction_factor is not uniformly 2.4")

    nonzero = output["CMy_raw"].abs() > 1.0e-15
    ratio = output.loc[nonzero, "CMy_corrected"] / output.loc[nonzero, "CMy_raw"]
    if not np.allclose(ratio.to_numpy(float), CMY_CORRECTION_FACTOR, rtol=0, atol=1.0e-10):
        raise SelectionValidationError("CMy_corrected/CMy_raw is not exactly 2.4")
    if np.isclose(ratio.to_numpy(float), CMY_CORRECTION_FACTOR**2, atol=1.0e-10).any():
        raise SelectionValidationError("Detected a likely double CMy correction (ratio near 5.76)")
    sign_matches = np.sign(output.loc[nonzero, "CMy_corrected"]) == np.sign(
        output.loc[nonzero, "CMy_raw"]
    )
    if not bool(sign_matches.all()):
        raise SelectionValidationError("CMy correction changed sign")

    if require_pointwise:
        primary = output[output["included_in_primary_validation"]]
        actual = set(primary[list(KEY_COLUMNS)].itertuples(index=False, name=None))
        required = _required_pointwise_keys()
        missing = sorted(required.difference(actual))
        extra = sorted(actual.difference(required))
        if missing or extra:
            raise SelectionValidationError(
                f"Primary Pointwise scope mismatch; missing={missing}, extra={extra}"
            )

    if verify_sources:
        missing_paths = [
            str(path) for path in output["force_csv"].map(_repo_path) if not path.is_file()
        ]
        if missing_paths:
            raise SelectionValidationError(
                "Selected force CSVs do not exist: " + ", ".join(missing_paths)
            )

    return output.sort_values(list(KEY_COLUMNS)).reset_index(drop=True)


def load_submission_selection(
    path: str | Path = DEFAULT_SELECTION_LOCK,
    *,
    verify_sources: bool = True,
    require_pointwise: bool = True,
) -> pd.DataFrame:
    """Load and validate the authoritative selection lock."""

    lock_path = Path(path)
    if not lock_path.is_absolute():
        lock_path = REPO_ROOT / lock_path
    if not lock_path.is_file():
        raise FileNotFoundError(lock_path)
    return validate_submission_selection(
        pd.read_csv(lock_path),
        verify_sources=verify_sources,
        require_pointwise=require_pointwise,
    )


def get_selected_rows(
    frame: pd.DataFrame,
    *,
    family: int | None = None,
    grid_id: str | Iterable[str] | None = None,
    aoa_deg: int | Iterable[int] | None = None,
    included_in_submission: bool | None = None,
    included_in_primary_validation: bool | None = None,
) -> pd.DataFrame:
    """Return rows matched by exact structured fields."""

    selected = frame
    if family is not None:
        selected = selected[selected["family"] == int(family)]
    if grid_id is not None:
        grids = {grid_id} if isinstance(grid_id, str) else {str(value) for value in grid_id}
        selected = selected[selected["grid_id"].isin(grids)]
    if aoa_deg is not None:
        aoas = (
            {int(aoa_deg)}
            if isinstance(aoa_deg, (int, np.integer))
            else {int(value) for value in aoa_deg}
        )
        selected = selected[selected["aoa_deg"].isin(aoas)]
    if included_in_submission is not None:
        selected = selected[selected["included_in_submission"] == included_in_submission]
    if included_in_primary_validation is not None:
        selected = selected[
            selected["included_in_primary_validation"] == included_in_primary_validation
        ]
    return selected.copy()


def get_selected_case(
    frame: pd.DataFrame,
    family: int,
    grid_id: str,
    aoa_deg: int,
) -> pd.Series:
    """Return the one exact lock row for a family/grid/AoA key."""

    selected = get_selected_rows(
        frame,
        family=family,
        grid_id=grid_id,
        aoa_deg=aoa_deg,
    )
    if len(selected) != 1:
        raise SelectionValidationError(
            "Expected one selection for "
            f"family={family}, grid_id={grid_id}, aoa_deg={aoa_deg}; found {len(selected)}"
        )
    return selected.iloc[0]


def verify_selected_sources_exist(frame: pd.DataFrame) -> None:
    """Raise when any selected force source or declared residual source is missing."""

    missing: list[str] = []
    for _, row in frame.iterrows():
        for column in ("force_csv", "residual_csv"):
            value = str(row.get(column, "")).strip()
            if value and not _repo_path(value).is_file():
                missing.append(f"{column}: {value}")
    if missing:
        raise SelectionValidationError("Missing selected sources: " + "; ".join(missing))
