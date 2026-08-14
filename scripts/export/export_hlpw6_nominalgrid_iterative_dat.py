#!/usr/bin/env python3
"""Export HLPW6 TC1 nominal-grid iterative convergence histories."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import re
import sys


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import REPO_ROOT
from cmy_normalization import (
    CMY_CORRECTION_FACTOR,
    correction_metadata,
    correct_cmy_value,
    write_correction_metadata,
)
from submission_selection import (
    DEFAULT_SELECTION_LOCK,
    get_selected_case,
    load_submission_selection,
)

FORCE_DIR = REPO_ROOT / "outputs" / "convergence" / "csv" / "forces"
RESIDUAL_DIR = REPO_ROOT / "outputs" / "convergence" / "csv" / "residuals"
SUBMISSION_DIR = (
    REPO_ROOT / "outputs" / "hlpw6_submission" / "004_FlexCompute_Flow360" / "004_TC1_R_01"
)
OUTPUT_PATH = SUBMISSION_DIR / "nominalgrid_iterative.dat"
DIAGNOSTIC_PATH = (
    REPO_ROOT
    / "outputs"
    / "hlpw6_submission"
    / "_diagnostics"
    / "nominalgrid_iterative_selection.csv"
)

TITLE = "004_TC1_R_01"
PARTICIPANT_ID = "004"
NOMINAL_GRID_LABEL = "R.1.TC1.04.F2_D"
MISSING = "-999"
AOAS = [10, 15, 20, 25, 30, 35]

CASE_CANDIDATES = {
    10: ["tc1_f4_F2_D_aoa10"],
    15: ["tc1_f4_F2_D_aoa15"],
    20: ["tc1_f4_F2_D_aoa20"],
    25: ["tc1_f4_F2_D_aoa25"],
    30: ["tc1_f4_F2_D_aoa30"],
    35: [
        "tc1_f4_F2_D_aoa35_20k",
        "tc1_f4_F2_D_aoa35_10k",
        "tc1_f4_F2_D_aoa35",
    ],
}
SOURCE_CMY_FACTOR_BY_AOA = {aoa: CMY_CORRECTION_FACTOR for aoa in AOAS}
SELECTION_LOCK_PATH = ""

FORCE_COLUMNS = ["pseudo_step", "CL", "CD", "CMy"]
RESIDUAL_COLUMNS = [
    "pseudo_step",
    "0_cont",
    "1_momx",
    "2_momy",
    "3_momz",
    "4_energ",
    "5_nuHat",
]
RESIDUAL_VALUE_COLUMNS = RESIDUAL_COLUMNS[1:]

VARIABLES = [
    "ITER",
    "TIME",
    "CL",
    "CD",
    "CM",
    "RESIDM-1",
    "RESIDM-2",
    "RESIDM-3",
    "RESIDM-4",
    "RESIDM-5",
    "RESIDT-1",
    "RESIDT-2",
    "RESIDT-3",
    "RESIDT-4",
    "RESIDT-5",
    "RESIDT-6",
    "RESIDT-7",
]

ZONE_RE = re.compile(r'^ZONE\s+T="([^"]+)"')

HEADER = f"""#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
#   HLPW-6 Iterative Convergence DATA SUBMITTAL FORM for Test Case 1, March 3rd 2026, RevNew
#   Author: DJH, adapted from HLPW-5 submission files
#
#       NOMENCLATURE:
#               ITER:   nonlinear solver pseudo_step from Flow360 histories
#               TIME:   convective time for time-dependent cases; -999 for these steady/local-time runs
#                 CL:   coefficient of lift from the force history
#                 CD:   coefficient of drag from the force history
#                 CM:   coefficient of pitching moment (CMy) from the force history
#           RESIDM-1:   continuity residual, mapped from 0_cont
#           RESIDM-2:   x-momentum residual, mapped from 1_momx
#           RESIDM-3:   y-momentum residual, mapped from 2_momy
#           RESIDM-4:   z-momentum residual, mapped from 3_momz
#           RESIDM-5:   energy residual, mapped from 4_energ
#           RESIDT-1:   turbulence residual, mapped from 5_nuHat
#       RESIDT-2..7:   unavailable for this solver export; filled with -999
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
#                     2. Please use at least 5 decimal places in the numerical values for CL CD CM
#                     3. If data are NOT provided, please fill data fields with a numerical value of "-999"
#                     4. Nominal grid is {NOMINAL_GRID_LABEL}, matching the NOMINAL zone in FM.dat
#
#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

TITLE = "{TITLE}"
VARIABLES = {" ".join(f'"{name}"' for name in VARIABLES)}
"""


@dataclass
class CsvRows:
    path: Path
    rows_by_step: dict[int, dict[str, str]]
    row_count: int


@dataclass
class ZoneExport:
    aoa: int
    selected_case: str
    force_path: Path
    residual_path: Path
    force_rows: int
    residual_rows: int
    merged_rows: int
    max_pseudo_step: int | str
    residual_status: str
    rows: list[list[str]]


def force_csv_path(case_name: str) -> Path:
    return FORCE_DIR / f"{case_name}_total_forces.csv"


def residual_csv_path(case_name: str) -> Path:
    return RESIDUAL_DIR / f"{case_name}_nonlinear_residuals.csv"


def relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def parse_pseudo_step(value: str) -> int:
    value = value.strip()
    if not value:
        raise ValueError("empty pseudo_step")
    numeric_value = float(value)
    integer_value = int(round(numeric_value))
    if abs(numeric_value - integer_value) > 1e-8:
        raise ValueError(f"non-integer pseudo_step: {value}")
    return integer_value


def numeric_field(value: object, *, fixed: bool = False) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        return MISSING
    try:
        numeric_value = float(text)
    except ValueError:
        return MISSING

    if fixed:
        return f"{numeric_value:.8f}"
    if numeric_value == 0:
        return "0.00000000"
    abs_value = abs(numeric_value)
    if abs_value < 1.0e-4 or abs_value >= 1.0e6:
        return f"{numeric_value:.8e}"
    return f"{numeric_value:.8f}"


def validate_columns(path: Path, fieldnames: list[str] | None, required: list[str]) -> None:
    missing = [column for column in required if column not in (fieldnames or [])]
    if missing:
        raise ValueError(f"{path} is missing required columns: {', '.join(missing)}")


def read_csv_rows(path: Path, required_columns: list[str]) -> CsvRows:
    rows_by_step: dict[int, dict[str, str]] = {}
    row_count = 0
    with path.open(newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        validate_columns(path, reader.fieldnames, required_columns)
        for row in reader:
            if not any((value or "").strip() for value in row.values()):
                continue
            pseudo_step = parse_pseudo_step(row["pseudo_step"])
            rows_by_step[pseudo_step] = row
            row_count += 1
    return CsvRows(path=path, rows_by_step=rows_by_step, row_count=row_count)


def select_case(aoa: int) -> str:
    candidates = CASE_CANDIDATES[aoa]
    for candidate in candidates:
        if force_csv_path(candidate).exists():
            return candidate
    return candidates[0]


def placeholder_row() -> list[str]:
    return [MISSING] * len(VARIABLES)


def joined_row(
    pseudo_step: int,
    force_row: dict[str, str],
    residual_row: dict[str, str] | None,
    cmy_factor: float,
) -> list[str]:
    residual_values = (
        [numeric_field(residual_row[column]) for column in RESIDUAL_VALUE_COLUMNS]
        if residual_row is not None
        else [MISSING] * len(RESIDUAL_VALUE_COLUMNS)
    )
    return [
        str(pseudo_step),
        MISSING,
        numeric_field(force_row["CL"], fixed=True),
        numeric_field(force_row["CD"], fixed=True),
        numeric_field(float(force_row["CMy"]) * cmy_factor, fixed=True),
        *residual_values,
        MISSING,
        MISSING,
        MISSING,
        MISSING,
        MISSING,
        MISSING,
    ]


def build_zone_export(aoa: int) -> ZoneExport:
    selected_case = select_case(aoa)
    force_path = force_csv_path(selected_case)
    residual_path = residual_csv_path(selected_case)

    if not force_path.exists():
        residual_rows = 0
        if residual_path.exists():
            residual_rows = read_csv_rows(residual_path, RESIDUAL_COLUMNS).row_count
        return ZoneExport(
            aoa=aoa,
            selected_case=selected_case,
            force_path=force_path,
            residual_path=residual_path,
            force_rows=0,
            residual_rows=residual_rows,
            merged_rows=1,
            max_pseudo_step=MISSING,
            residual_status="force_missing_placeholder",
            rows=[placeholder_row()],
        )

    force_rows = read_csv_rows(force_path, FORCE_COLUMNS)
    if residual_path.exists():
        residual_rows = read_csv_rows(residual_path, RESIDUAL_COLUMNS)
        pseudo_steps = sorted(set(force_rows.rows_by_step).intersection(residual_rows.rows_by_step))
        residual_status = "joined"
        output_rows = [
            joined_row(
                pseudo_step,
                force_rows.rows_by_step[pseudo_step],
                residual_rows.rows_by_step[pseudo_step],
                SOURCE_CMY_FACTOR_BY_AOA[aoa],
            )
            for pseudo_step in pseudo_steps
        ]
        residual_row_count = residual_rows.row_count
    else:
        pseudo_steps = sorted(force_rows.rows_by_step)
        residual_status = "residual_missing_filled"
        output_rows = [
            joined_row(
                pseudo_step,
                force_rows.rows_by_step[pseudo_step],
                None,
                SOURCE_CMY_FACTOR_BY_AOA[aoa],
            )
            for pseudo_step in pseudo_steps
        ]
        residual_row_count = 0

    if residual_path.exists() and not output_rows:
        residual_status = "joined_no_overlap"

    return ZoneExport(
        aoa=aoa,
        selected_case=selected_case,
        force_path=force_path,
        residual_path=residual_path,
        force_rows=force_rows.row_count,
        residual_rows=residual_row_count,
        merged_rows=len(output_rows),
        max_pseudo_step=max(pseudo_steps) if pseudo_steps else MISSING,
        residual_status=residual_status,
        rows=output_rows,
    )


def write_nominalgrid_iterative(zones: list[ZoneExport]) -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", newline="\n") as out_file:
        out_file.write(HEADER)
        for zone in zones:
            out_file.write(
                f'\nZONE T="{PARTICIPANT_ID} TC1, {NOMINAL_GRID_LABEL} AoA {zone.aoa}"\n'
            )
            for row in zone.rows:
                out_file.write(" ".join(row) + "\n")
    write_correction_metadata(OUTPUT_PATH)


def write_diagnostics(zones: list[ZoneExport]) -> None:
    DIAGNOSTIC_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "aoa_deg",
        "selected_case_name",
        "force_csv",
        "residual_csv",
        "force_rows",
        "residual_rows",
        "merged_rows",
        "max_pseudo_step",
        "residual_status",
        "source_cmy_to_corrected_factor",
        "selection_lock",
        *correction_metadata().keys(),
    ]
    with DIAGNOSTIC_PATH.open("w", newline="") as diagnostic_file:
        writer = csv.DictWriter(diagnostic_file, fieldnames=fieldnames)
        writer.writeheader()
        for zone in zones:
            writer.writerow(
                {
                    "aoa_deg": zone.aoa,
                    "selected_case_name": zone.selected_case,
                    "force_csv": relative_path(zone.force_path) if zone.force_path.exists() else "",
                    "residual_csv": (
                        relative_path(zone.residual_path) if zone.residual_path.exists() else ""
                    ),
                    "force_rows": zone.force_rows,
                    "residual_rows": zone.residual_rows,
                    "merged_rows": zone.merged_rows,
                    "max_pseudo_step": zone.max_pseudo_step,
                    "residual_status": zone.residual_status,
                    "source_cmy_to_corrected_factor": SOURCE_CMY_FACTOR_BY_AOA[zone.aoa],
                    "selection_lock": SELECTION_LOCK_PATH,
                    **correction_metadata(),
                }
            )


def data_tokens(line: str) -> list[str]:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return []
    if not stripped[0].isdigit() and stripped[0] != "-":
        return []
    return stripped.split()


def validate_output(zones: list[ZoneExport]) -> tuple[int, int]:
    if not OUTPUT_PATH.exists():
        raise FileNotFoundError(OUTPUT_PATH)

    zone_count = 0
    total_rows = 0
    for line_number, line in enumerate(OUTPUT_PATH.read_text().splitlines(), start=1):
        if ZONE_RE.match(line.strip()):
            zone_count += 1
            continue
        tokens = data_tokens(line)
        if not tokens:
            continue
        total_rows += 1
        if len(tokens) != len(VARIABLES):
            raise ValueError(
                f"Expected {len(VARIABLES)} numeric fields at "
                f"{OUTPUT_PATH}:{line_number}, found {len(tokens)}"
            )
        for token in tokens:
            try:
                float(token)
            except ValueError as exc:
                raise ValueError(
                    f"Non-numeric token at {OUTPUT_PATH}:{line_number}: {token}"
                ) from exc
        if tokens[1] != MISSING:
            raise ValueError(f"TIME column is not -999 at {OUTPUT_PATH}:{line_number}")

    if zone_count != len(AOAS):
        raise ValueError(f"Expected {len(AOAS)} zones, found {zone_count}")

    for zone in zones:
        expected_case = select_case(zone.aoa)
        if zone.selected_case != expected_case:
            raise ValueError(
                f"AoA {zone.aoa} selected {zone.selected_case}, expected "
                f"configured case {expected_case}"
            )

    return zone_count, total_rows


def print_summary(zones: list[ZoneExport], zone_count: int, total_rows: int) -> None:
    print("Wrote nominalgrid_iterative.dat")
    print(f"zones: {zone_count}")
    print(f"total rows: {total_rows}")
    print("selected cases:")
    for zone in zones:
        print(f"  AoA {zone.aoa} {zone.selected_case}")


def run_export() -> None:
    zones = [build_zone_export(aoa) for aoa in AOAS]
    write_nominalgrid_iterative(zones)
    write_diagnostics(zones)
    zone_count, total_rows = validate_output(zones)
    print_summary(zones, zone_count, total_rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-lock", type=Path, default=DEFAULT_SELECTION_LOCK)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--diagnostic", type=Path, default=DIAGNOSTIC_PATH)
    return parser.parse_args()


def main() -> None:
    global OUTPUT_PATH, DIAGNOSTIC_PATH, CASE_CANDIDATES
    global SOURCE_CMY_FACTOR_BY_AOA, SELECTION_LOCK_PATH
    args = parse_args()
    OUTPUT_PATH = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    DIAGNOSTIC_PATH = (
        args.diagnostic if args.diagnostic.is_absolute() else REPO_ROOT / args.diagnostic
    )
    lock_path = (
        args.selection_lock
        if args.selection_lock.is_absolute()
        else REPO_ROOT / args.selection_lock
    )
    lock = load_submission_selection(lock_path, verify_sources=True)
    CASE_CANDIDATES = {
        aoa: [str(get_selected_case(lock, 4, "F2_D", aoa)["selected_case_name"])] for aoa in AOAS
    }
    SOURCE_CMY_FACTOR_BY_AOA = {
        aoa: float(get_selected_case(lock, 4, "F2_D", aoa)["source_cmy_to_corrected_factor"])
        for aoa in AOAS
    }
    SELECTION_LOCK_PATH = str(lock_path.relative_to(REPO_ROOT))
    run_export()


if __name__ == "__main__":
    main()
