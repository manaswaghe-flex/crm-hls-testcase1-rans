#!/usr/bin/env python3
"""Transpose HLPW6 TC1 FM.dat into gridconvergence_FM.dat."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import REPO_ROOT
from cmy_normalization import write_correction_metadata
from submission_selection import (
    DEFAULT_SELECTION_LOCK,
    get_selected_case,
    load_submission_selection,
)

SUBMISSION_DIR = (
    REPO_ROOT / "outputs" / "hlpw6_submission" / "004_FlexCompute_Flow360" / "004_TC1_R_01"
)
FM_PATH = SUBMISSION_DIR / "FM.dat"
GRIDCONVERGENCE_PATH = SUBMISSION_DIR / "gridconvergence_FM.dat"
SELECTION_LOCK_PATH = ""

TITLE = "004_TC1_R_01"
PARTICIPANT_ID = "004"
AOAS = [10, 15, 20, 25, 30, 35]
MISSING_ROW_VALUES = ["-999"] * 11

GRID_LABELS = [
    "R.1.TC1.01.3a",
    "R.1.TC1.01.3b",
    "R.1.TC1.01.3c",
    "R.1.TC1.01.3d",
    "R.1.TC1.01.3e",
    "R.1.TC1.01.3f",
    "R.2.TC1.02.4a",
    "R.2.TC1.02.4b",
    "R.2.TC1.02.4c",
    "R.2.TC1.02.4d",
    "R.2.TC1.02.4e",
    "R.2.TC1.02.4f",
    "R.1.TC1.03.F1_A",
    "R.1.TC1.03.F1_B",
    "R.1.TC1.03.F1_C",
    "R.1.TC1.03.F1_D",
    "R.1.TC1.04.F2_A",
    "R.1.TC1.04.F2_B",
    "R.1.TC1.04.F2_C",
    "R.1.TC1.04.F2_D",
]
GRID_KEYS = [
    *((1, grid) for grid in ("3a", "3b", "3c", "3d", "3e", "3f")),
    *((2, grid) for grid in ("4a", "4b", "4c", "4d", "4e", "4f")),
    *((3, grid) for grid in ("F1_A", "F1_B", "F1_C", "F1_D")),
    *((4, grid) for grid in ("F2_A", "F2_B", "F2_C", "F2_D")),
]

ZONE_RE = re.compile(r'^ZONE\s+T="([^"]+)"')
AOA_ZONE_RE = re.compile(r"AoA\s+(\d+(?:\.\d+)?)")

HEADER = f"""#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
#   HLPW-6 Force/Moment Grid Convergence DATA SUBMITTAL FORM for Test Case 1, March 3rd 2026, RevNew
#   Author: DJH, adapted from HLPW-5 submission files
#
#       NOMENCLATURE:
#               GRID:   Integer grid index, mapped in the comments below
#                  N:   Number of unknowns (grid points for node-centered code, grid cells for cell-centered code)
#                 CL:   Coefficient of lift (total)
#                 CD:   Coefficient of drag (total)
#                 CM:   Coefficient of pitching moment (CMy) about moment reference center (MRC) (total)
#                 DT:   nondimensional time step if run time-accurately (dt*U_freestream/MAC);
#                         enter -1 if run in steady-state mode (non-time-accurately)
#             TSTART:   if run time-accurately and averaged in time, this is the starting time when time-averaging
#                       began = (time after run initiation)*U_freestream/MAC
#               TAVG:   if run time-accurately and averaged in time, this is the averaging time =
#                       (averaging time)*U_freestream/MAC
#                CLp:   pressure component of lift coefficient
#                CLv:   viscous component of lift coefficient
#                CDp:   pressure component of drag coefficient
#                CDv:   viscous component of drag coefficient
#
#                MAC:   Mean aerodynamic chord = 30 inches
#                MRC:   x = 34.8082 inches, y = 0.0 inches, z = 0 inches
#
#    FLOW CONDITIONS:
#            Angles of Attack: 10, 15, 20, 25, 30, 35 deg
#                 Mach Number: 0.20
#             Reynolds Number: 3.55 million (based on MAC)
#             Freestream Temp: 518.67 R
#
#              NOTES: 1. All numerical data fields can be free-formatted
#                     2. If data are NOT provided, please fill data fields with a numerical value of "-999"
#                     3. This file is transposed directly from FM.dat to avoid force-history reselection drift
#
#       GRID INDEX MAP:
"""


def normalize_grid_label(zone_title: str) -> str:
    if "," in zone_title:
        label = zone_title.split(",", 1)[1].strip()
    else:
        label = zone_title.strip()
    if label.startswith("NOMINAL "):
        label = label.removeprefix("NOMINAL ").strip()
    return label


def is_numeric_token(token: str) -> bool:
    try:
        float(token)
    except ValueError:
        return False
    return True


def parse_aoa(alpha_token: str) -> int:
    alpha = float(alpha_token)
    rounded = round(alpha)
    if abs(alpha - rounded) > 1e-8:
        raise ValueError(f"Unexpected non-integer ALPHA value: {alpha_token}")
    return int(rounded)


def split_data_tokens(line: str) -> list[str]:
    content = line.split("#", 1)[0].strip()
    if not content:
        return []
    tokens = content.split()
    if not tokens or not is_numeric_token(tokens[0]):
        return []
    return tokens


def parse_fm_dat(path: Path) -> dict[str, dict[int, list[str]]]:
    if not path.exists():
        raise FileNotFoundError(path)

    data: dict[str, dict[int, list[str]]] = {}
    current_grid = ""
    for line_number, line in enumerate(path.read_text().splitlines(), start=1):
        zone_match = ZONE_RE.match(line.strip())
        if zone_match:
            current_grid = normalize_grid_label(zone_match.group(1))
            data.setdefault(current_grid, {})
            continue

        tokens = split_data_tokens(line)
        if not tokens:
            continue
        if not current_grid:
            raise ValueError(f"Data row before first ZONE at {path}:{line_number}")
        if len(tokens) != 12:
            raise ValueError(
                f"Expected 12 FM.dat fields at {path}:{line_number}, found {len(tokens)}"
            )
        alpha = parse_aoa(tokens[0])
        data[current_grid][alpha] = tokens

    return data


def row_tokens_for_grid(
    fm_data: dict[str, dict[int, list[str]]],
    grid_index: int,
    grid_label: str,
    aoa: int,
) -> list[str]:
    fm_row = fm_data.get(grid_label, {}).get(aoa)
    if fm_row is None:
        return [str(grid_index), *MISSING_ROW_VALUES]
    return [str(grid_index), *fm_row[1:]]


def build_grid_index_map() -> str:
    lines = []
    for grid_index, grid_label in enumerate(GRID_LABELS, start=1):
        lines.append(f"#          {grid_index:2d} = {grid_label}")
    return "\n".join(lines)


def write_gridconvergence_dat(fm_data: dict[str, dict[int, list[str]]]) -> None:
    GRIDCONVERGENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with GRIDCONVERGENCE_PATH.open("w", newline="\n") as out_file:
        out_file.write(HEADER)
        out_file.write(build_grid_index_map())
        out_file.write(
            f"""\n#
#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

TITLE = "{TITLE}"
#                                                           <----- Optional ----->
VARIABLES = "GRID" "N" "CL" "CD" "CM" "DT" "TSTART" "TAVG" "CLp" "CLv" "CDp" "CDv"
"""
        )

        for aoa in AOAS:
            out_file.write(f'\nZONE T="{PARTICIPANT_ID} TC1, AoA {aoa}"\n')
            for grid_index, grid_label in enumerate(GRID_LABELS, start=1):
                tokens = row_tokens_for_grid(fm_data, grid_index, grid_label, aoa)
                out_file.write(" ".join(tokens) + f"  # {grid_label}\n")
    write_correction_metadata(
        GRIDCONVERGENCE_PATH,
        extra={
            "source_file": str(FM_PATH.relative_to(REPO_ROOT)),
            "selection_lock": SELECTION_LOCK_PATH,
        },
    )


def parse_gridconvergence_dat(path: Path) -> dict[int, dict[int, list[str]]]:
    if not path.exists():
        raise FileNotFoundError(path)

    data: dict[int, dict[int, list[str]]] = {}
    current_aoa: int | None = None
    for line_number, line in enumerate(path.read_text().splitlines(), start=1):
        zone_match = ZONE_RE.match(line.strip())
        if zone_match:
            aoa_match = AOA_ZONE_RE.search(zone_match.group(1))
            if aoa_match is None:
                raise ValueError(f"Could not parse AoA zone at {path}:{line_number}")
            current_aoa = parse_aoa(aoa_match.group(1))
            data.setdefault(current_aoa, {})
            continue

        tokens = split_data_tokens(line)
        if not tokens:
            continue
        if current_aoa is None:
            raise ValueError(f"Data row before first AoA ZONE at {path}:{line_number}")
        if len(tokens) != 12:
            raise ValueError(
                f"Expected 12 gridconvergence fields at {path}:{line_number}, "
                f"found {len(tokens)}"
            )
        for token in tokens:
            if not is_numeric_token(token):
                raise ValueError(f"Non-numeric token at {path}:{line_number}: {token}")
        grid_index = int(float(tokens[0]))
        data[current_aoa][grid_index] = tokens

    return data


def expected_gridconvergence_data(
    fm_data: dict[str, dict[int, list[str]]],
) -> dict[int, dict[int, list[str]]]:
    expected: dict[int, dict[int, list[str]]] = {}
    for aoa in AOAS:
        expected[aoa] = {}
        for grid_index, grid_label in enumerate(GRID_LABELS, start=1):
            expected[aoa][grid_index] = row_tokens_for_grid(fm_data, grid_index, grid_label, aoa)
    return expected


def count_mismatches(
    expected: dict[int, dict[int, list[str]]],
    actual: dict[int, dict[int, list[str]]],
) -> int:
    mismatches = 0
    for aoa in AOAS:
        expected_rows = expected.get(aoa, {})
        actual_rows = actual.get(aoa, {})
        for grid_index in range(1, len(GRID_LABELS) + 1):
            if expected_rows.get(grid_index) != actual_rows.get(grid_index):
                mismatches += 1
    return mismatches


def validate_output(fm_data: dict[str, dict[int, list[str]]]) -> tuple[int, int, int]:
    actual = parse_gridconvergence_dat(GRIDCONVERGENCE_PATH)
    expected = expected_gridconvergence_data(fm_data)

    zones = len(actual)
    rows = sum(len(rows_by_grid) for rows_by_grid in actual.values())
    mismatches = count_mismatches(expected, actual)

    if set(actual) != set(AOAS):
        missing = sorted(set(AOAS) - set(actual))
        extra = sorted(set(actual) - set(AOAS))
        raise ValueError(f"Unexpected AoA zones. Missing: {missing}; extra: {extra}")
    for aoa in AOAS:
        row_count = len(actual[aoa])
        if row_count != len(GRID_LABELS):
            raise ValueError(f"AoA {aoa} has {row_count} rows, expected {len(GRID_LABELS)}")

    return zones, rows, mismatches


def validate_fm_against_lock(fm_data, lock) -> None:
    for grid_label, (family, grid_id) in zip(GRID_LABELS, GRID_KEYS):
        for aoa in AOAS:
            tokens = fm_data.get(grid_label, {}).get(aoa)
            if tokens is None:
                raise ValueError(f"FM.dat lacks {grid_label} AoA {aoa}")
            row = get_selected_case(lock, family, grid_id, aoa)
            expected = (
                int(row["node_count"]),
                float(row["CL"]),
                float(row["CD"]),
                float(row["CMy_corrected"]),
            )
            actual = (int(float(tokens[1])), *map(float, tokens[2:5]))
            if actual[0] != expected[0] or any(
                abs(left - right) > 5.0e-8 for left, right in zip(actual[1:], expected[1:])
            ):
                raise ValueError(
                    f"FM.dat differs from selection lock for {grid_label} AoA {aoa}: "
                    f"actual={actual}, expected={expected}"
                )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-lock", type=Path, default=DEFAULT_SELECTION_LOCK)
    parser.add_argument("--fm", type=Path, default=FM_PATH)
    parser.add_argument("--output", type=Path, default=GRIDCONVERGENCE_PATH)
    return parser.parse_args()


def main() -> None:
    global FM_PATH, GRIDCONVERGENCE_PATH, SELECTION_LOCK_PATH
    args = parse_args()
    FM_PATH = args.fm if args.fm.is_absolute() else REPO_ROOT / args.fm
    GRIDCONVERGENCE_PATH = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    lock_path = (
        args.selection_lock
        if args.selection_lock.is_absolute()
        else REPO_ROOT / args.selection_lock
    )
    lock = load_submission_selection(lock_path, verify_sources=True)
    SELECTION_LOCK_PATH = str(lock_path.relative_to(REPO_ROOT))
    fm_data = parse_fm_dat(FM_PATH)
    validate_fm_against_lock(fm_data, lock)
    write_gridconvergence_dat(fm_data)
    zones, rows, mismatches = validate_output(fm_data)

    print("Wrote gridconvergence_FM.dat")
    print(f"zones: {zones}")
    print(f"rows: {rows}")
    print(f"mismatches: {mismatches}")

    if zones != len(AOAS) or rows != len(AOAS) * len(GRID_LABELS) or mismatches != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
