"""HLPW6 TC1 pitching-moment normalization correction.

Existing CRM-HLS cases normalized CMy with a 72-inch reference length.
HLPW6 TC1 requires the 30-inch mean aerodynamic chord, so existing CMy
values must be multiplied by 72 / 30. This module deliberately recognizes
only explicit pitching-moment aliases so CMx and CMz cannot be changed.
"""

from __future__ import annotations

import json
import math
import warnings
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pandas as pd

OLD_CMY_REFERENCE_LENGTH_IN = 72.0
CORRECT_CMY_REFERENCE_LENGTH_IN = 30.0
CMY_CORRECTION_FACTOR = OLD_CMY_REFERENCE_LENGTH_IN / CORRECT_CMY_REFERENCE_LENGTH_IN

CMY_NORMALIZATION_STATUS_COLUMN = "cmy_normalization_status"
CMY_NORMALIZATION_SOURCE_COLUMN = "cmy_normalization_source_length_in"
CMY_NORMALIZATION_TARGET_COLUMN = "cmy_normalization_target_length_in"
CMY_NORMALIZATION_FACTOR_COLUMN = "cmy_normalization_factor"

_CORRECTED_STATUS = "corrected"
_EXPLICIT_CMY_ALIASES = frozenset(
    {
        "cmy",
        "cmypressure",
        "cmyskinfriction",
        "cmy_pressure",
        "cmy_viscous",
    }
)
_GENERIC_PITCHING_MOMENT_ALIASES = frozenset({"cm", "cmp", "cmv"})


class AlreadyCorrectedError(ValueError):
    """Raised when data marked as corrected would be scaled a second time."""


def _is_cmy_column(column: Any, *, confirm_generic_pitching_moment: bool) -> bool:
    normalized = str(column).strip().casefold()
    if normalized in _EXPLICIT_CMY_ALIASES:
        return True
    return confirm_generic_pitching_moment and normalized in _GENERIC_PITCHING_MOMENT_ALIASES


def correction_metadata() -> dict[str, float | str]:
    """Return the standard provenance fields for corrected derived data."""

    return {
        CMY_NORMALIZATION_SOURCE_COLUMN: OLD_CMY_REFERENCE_LENGTH_IN,
        CMY_NORMALIZATION_TARGET_COLUMN: CORRECT_CMY_REFERENCE_LENGTH_IN,
        CMY_NORMALIZATION_FACTOR_COLUMN: CMY_CORRECTION_FACTOR,
        CMY_NORMALIZATION_STATUS_COLUMN: _CORRECTED_STATUS,
    }


def correct_cmy_value(value: Any) -> Any:
    """Scale one numeric pitching-moment value while preserving missing data."""

    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return value
    if isinstance(value, str) and not value.strip():
        return value
    return float(value) * CMY_CORRECTION_FACTOR


def correct_cmy_series(series: pd.Series) -> pd.Series:
    """Return a corrected copy of a pitching-moment series."""

    corrected = series.copy(deep=True)
    numeric = pd.to_numeric(corrected, errors="coerce")
    missing = corrected.isna()
    invalid = numeric.isna() & ~missing
    if invalid.any():
        examples = corrected[invalid].astype(str).head(3).tolist()
        raise ValueError(f"Non-numeric CMy values cannot be corrected: {examples}")
    return numeric * CMY_CORRECTION_FACTOR


def detect_likely_already_corrected(data: Any) -> bool:
    """Detect the explicit correction marker on a DataFrame or mapping."""

    if isinstance(data, pd.DataFrame):
        if CMY_NORMALIZATION_STATUS_COLUMN not in data.columns:
            return False
        statuses = (
            data[CMY_NORMALIZATION_STATUS_COLUMN].dropna().astype(str).str.strip().str.casefold()
        )
        return bool((statuses == _CORRECTED_STATUS).any())
    if isinstance(data, Mapping):
        status = data.get(CMY_NORMALIZATION_STATUS_COLUMN)
        return str(status).strip().casefold() == _CORRECTED_STATUS
    return False


def write_correction_metadata(
    target: pd.DataFrame | str | Path,
    *,
    inplace: bool = False,
    extra: Mapping[str, Any] | None = None,
) -> pd.DataFrame | Path:
    """Add DataFrame provenance columns or write a JSON sidecar for a file."""

    metadata: dict[str, Any] = correction_metadata()
    if extra:
        metadata.update(extra)

    if isinstance(target, pd.DataFrame):
        output = target if inplace else target.copy(deep=True)
        if detect_likely_already_corrected(output):
            raise AlreadyCorrectedError("DataFrame is already marked as CMy-corrected")
        for column, value in metadata.items():
            output[column] = value
        return output

    output_path = Path(target)
    sidecar = output_path.with_name(f"{output_path.name}.cmy_normalization.json")
    if sidecar.exists():
        existing = json.loads(sidecar.read_text(encoding="utf-8"))
        if detect_likely_already_corrected(existing):
            warnings.warn(
                f"Replacing existing CMy correction sidecar: {sidecar}",
                RuntimeWarning,
                stacklevel=2,
            )
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return sidecar


def correct_cmy_columns(
    df: pd.DataFrame,
    source_is_raw: bool = True,
    *,
    inplace: bool = False,
    add_metadata: bool = True,
    confirm_generic_pitching_moment: bool = False,
) -> pd.DataFrame:
    """Return a copy with explicitly recognized pitching moments scaled once.

    ``source_is_raw=False`` is allowed for exceptional derived-only sources,
    but emits a warning because a missing marker cannot prove that such data
    have not already been corrected.
    """

    if detect_likely_already_corrected(df):
        raise AlreadyCorrectedError("Refusing to apply the CMy correction twice")
    if not source_is_raw:
        warnings.warn(
            "Correcting an unmarked derived source; verify its provenance first",
            RuntimeWarning,
            stacklevel=2,
        )

    output = df if inplace else df.copy(deep=True)
    cmy_columns = [
        column
        for column in output.columns
        if _is_cmy_column(
            column,
            confirm_generic_pitching_moment=confirm_generic_pitching_moment,
        )
    ]
    for column in cmy_columns:
        output[column] = correct_cmy_series(output[column])

    if cmy_columns and add_metadata:
        for column, value in correction_metadata().items():
            output[column] = value
    return output


def ratio_is_corrected(original: Any, corrected: Any, *, tolerance: float = 1e-10) -> bool:
    """Return whether one finite value has the expected 2.4 relationship."""

    if pd.isna(original) and pd.isna(corrected):
        return True
    original_value = float(original)
    corrected_value = float(corrected)
    if original_value == 0.0:
        return corrected_value == 0.0
    return math.isclose(
        corrected_value / original_value,
        CMY_CORRECTION_FACTOR,
        rel_tol=tolerance,
        abs_tol=tolerance,
    )
