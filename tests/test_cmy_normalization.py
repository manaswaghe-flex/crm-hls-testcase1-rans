import math
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from cmy_normalization import (  # noqa: E402
    AlreadyCorrectedError,
    CMY_CORRECTION_FACTOR,
    correct_cmy_columns,
    correct_cmy_series,
    correct_cmy_value,
)


def test_reference_values_are_scaled_by_2p4() -> None:
    assert math.isclose(correct_cmy_value(-0.048), -0.1152)
    assert math.isclose(correct_cmy_value(0.04), 0.096)
    assert CMY_CORRECTION_FACTOR == 2.4


def test_only_explicit_pitching_moment_aliases_are_corrected() -> None:
    source = pd.DataFrame(
        {
            "CL": [1.5],
            "CD": [0.2],
            "CMx": [0.01],
            "CMy": [-0.048],
            "CMz": [0.03],
            "CMyPressure": [-0.04],
            "CMySkinFriction": [-0.008],
            "CMy_pressure": [-0.03],
            "CMy_viscous": [-0.006],
            "CM": [-0.048],
            "CMp": [-0.04],
            "CMv": [-0.008],
        }
    )

    corrected = correct_cmy_columns(source)

    assert corrected.loc[0, "CL"] == source.loc[0, "CL"]
    assert corrected.loc[0, "CD"] == source.loc[0, "CD"]
    assert corrected.loc[0, "CMx"] == source.loc[0, "CMx"]
    assert corrected.loc[0, "CMz"] == source.loc[0, "CMz"]
    assert math.isclose(corrected.loc[0, "CMy"], -0.1152)
    assert math.isclose(corrected.loc[0, "CMyPressure"], -0.096)
    assert math.isclose(corrected.loc[0, "CMySkinFriction"], -0.0192)
    assert math.isclose(corrected.loc[0, "CMy_pressure"], -0.072)
    assert math.isclose(corrected.loc[0, "CMy_viscous"], -0.0144)
    assert corrected.loc[0, "CM"] == source.loc[0, "CM"]
    assert corrected.loc[0, "CMp"] == source.loc[0, "CMp"]
    assert corrected.loc[0, "CMv"] == source.loc[0, "CMv"]
    assert source.loc[0, "CMy"] == -0.048


def test_generic_pitching_moment_aliases_require_confirmation() -> None:
    source = pd.DataFrame({"CM": [-0.048], "CMp": [-0.04], "CMv": [-0.008]})

    corrected = correct_cmy_columns(
        source,
        confirm_generic_pitching_moment=True,
    )

    assert math.isclose(corrected.loc[0, "CM"], -0.1152)
    assert math.isclose(corrected.loc[0, "CMp"], -0.096)
    assert math.isclose(corrected.loc[0, "CMv"], -0.0192)


def test_corrected_dataframe_cannot_be_silently_corrected_twice() -> None:
    corrected = correct_cmy_columns(pd.DataFrame({"CMy": [-0.048]}))

    with pytest.raises(AlreadyCorrectedError):
        correct_cmy_columns(corrected)


def test_nan_values_remain_nan() -> None:
    corrected_value = correct_cmy_value(float("nan"))
    corrected_series = correct_cmy_series(pd.Series([float("nan"), -0.048]))

    assert math.isnan(corrected_value)
    assert math.isnan(corrected_series.iloc[0])
    assert math.isclose(corrected_series.iloc[1], -0.1152)


def test_zero_is_preserved() -> None:
    assert correct_cmy_value(0.0) == 0.0
