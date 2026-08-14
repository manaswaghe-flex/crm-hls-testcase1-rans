#!/usr/bin/env python3
"""Export HLPW6 Test Case 1 force/moment data from Flow360 force CSVs."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Iterable


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import REPO_ROOT
from cmy_normalization import (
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
FM_PATH = (
    REPO_ROOT
    / "outputs"
    / "hlpw6_submission"
    / "004_FlexCompute_Flow360"
    / "004_TC1_R_01"
    / "FM.dat"
)
DIAGNOSTIC_PATH = REPO_ROOT / "outputs" / "hlpw6_submission" / "_diagnostics" / "FM_selection.csv"

PARTICIPANT_ID = "004"
TITLE = "004_TC1_R_01"
AOAS = [10, 15, 20, 25, 30, 35]
MISSING = -999

N_BY_GRID = {
    "3f": 134413941,
    "4f": 106917219,
    "F1_D": 180918004,
    "F2_D": 164250168,
}


@dataclass(frozen=True)
class GridSpec:
    family: int
    grid: str
    label: str
    nominal: bool = False


@dataclass
class Selection:
    grid: GridSpec
    aoa: int
    n_unknowns: int
    selected_case: str
    selected_path: Path | None
    candidates: list[str]
    missing_columns: list[str]
    values: dict[str, float | int]
    physical_step: str = ""
    pseudo_step: str = ""
    selection_lock: str = ""

    @property
    def status(self) -> str:
        if self.selected_path is None:
            return "missing_csv"
        if self.missing_columns:
            return "selected_missing_columns"
        return "selected"


GRIDS = [
    GridSpec(1, "3a", "R.1.TC1.01.3a"),
    GridSpec(1, "3b", "R.1.TC1.01.3b"),
    GridSpec(1, "3c", "R.1.TC1.01.3c"),
    GridSpec(1, "3d", "R.1.TC1.01.3d"),
    GridSpec(1, "3e", "R.1.TC1.01.3e"),
    GridSpec(1, "3f", "R.1.TC1.01.3f"),
    GridSpec(2, "4a", "R.2.TC1.02.4a"),
    GridSpec(2, "4b", "R.2.TC1.02.4b"),
    GridSpec(2, "4c", "R.2.TC1.02.4c"),
    GridSpec(2, "4d", "R.2.TC1.02.4d"),
    GridSpec(2, "4e", "R.2.TC1.02.4e"),
    GridSpec(2, "4f", "R.2.TC1.02.4f"),
    GridSpec(3, "F1_A", "R.1.TC1.03.F1_A"),
    GridSpec(3, "F1_B", "R.1.TC1.03.F1_B"),
    GridSpec(3, "F1_C", "R.1.TC1.03.F1_C"),
    GridSpec(3, "F1_D", "R.1.TC1.03.F1_D"),
    GridSpec(4, "F2_A", "R.1.TC1.04.F2_A"),
    GridSpec(4, "F2_B", "R.1.TC1.04.F2_B"),
    GridSpec(4, "F2_C", "R.1.TC1.04.F2_C"),
    GridSpec(4, "F2_D", "R.1.TC1.04.F2_D", nominal=True),
]

REPLACEMENTS = {
    (3, "F1_B", 10): ["tc1_f3_F1_B_aoa10_clf05"],
    (3, "F1_B", 15): ["tc1_f3_F1_B_aoa15_clf05"],
    (3, "F1_B", 20): ["tc1_f3_F1_B_aoa20_clf05"],
    (3, "F1_B", 25): [
        "tc1_f3_F1_B_aoa25_clf05_10k",
        "tc1_f3_F1_B_aoa25_clf05",
    ],
    (3, "F1_B", 30): [
        "tc1_f3_F1_B_aoa30_clf05_10k",
        "tc1_f3_F1_B_aoa30_clf05",
    ],
    (3, "F1_B", 35): [
        "tc1_f3_F1_B_aoa35_clf05_15k_from10k",
        "tc1_f3_F1_B_aoa35_clf05_10k",
        "tc1_f3_F1_B_aoa35_clf05",
    ],
    (3, "F1_C", 35): ["tc1_f3_F1_C_aoa35_10k"],
    (3, "F1_D", 35): [
        "tc1_f3_F1_D_aoa35_20k",
        "tc1_f3_F1_D_aoa35_10k",
    ],
    (4, "F2_B", 10): ["tc1_f4_F2_B_aoa10_clf05"],
    (4, "F2_B", 15): ["tc1_f4_F2_B_aoa15_clf05"],
    (4, "F2_B", 20): ["tc1_f4_F2_B_aoa20_clf05"],
    (4, "F2_B", 25): ["tc1_f4_F2_B_aoa25_clf05"],
    (4, "F2_B", 30): [
        "tc1_f4_F2_B_aoa30_clf05_10k",
        "tc1_f4_F2_B_aoa30_clf05",
    ],
    (4, "F2_B", 35): [
        "tc1_f4_F2_B_aoa35_clf05_10k",
        "tc1_f4_F2_B_aoa35_clf05",
    ],
    (4, "F2_C", 35): ["tc1_f4_F2_C_aoa35_10k"],
    (4, "F2_D", 35): [
        "tc1_f4_F2_D_aoa35_20k",
        "tc1_f4_F2_D_aoa35_10k",
    ],
}

VALUE_COLUMNS = {
    "CL": "CL",
    "CD": "CD",
    "CM": "CMy",
    "CLp": "CLPressure",
    "CLv": "CLSkinFriction",
    "CDp": "CDPressure",
    "CDv": "CDSkinFriction",
}

HEADER = f"""#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
#   HLPW-6 Force/Moment vs. Alpha DATA SUBMITTAL FORM for Test Case 1, March 3rd 2026, RevNew
#   Author: DJH, adapted from HLPW-5 submission files
#
#       NOMENCLATURE:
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
#        The next four variables are optional, dependent on solver capability to output
#                CLp:   pressure component of lift coefficient
#                CLv:   viscous component of lift coefficient
#                CDp:   pressure component of drag coefficient
#                CDv:   viscous component of drag coefficient
#
#                MAC:   Mean aerodynamic chord = 30 inches
#                MRC:   x = 34.8082 inches, y = 0.0 inches, z = 0 inches
#
#                XXX:   Participant ID (assigned by HLPW committee); e.g., 001, 020, 147
#                TFG:   TFG the submission should fall under (e.g. R, S, A, H)
#            DATASET:   Sequential number, should start at 01 for each participant and TFG

#    E.g. TITLE field could be: 001_TC1_S_20 for the 20th submission by participant 1 to the scale resolving TFG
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
#                     4. If not converged to steady-state (i.e., if run with a scale-resolving simulation
#                        or run time-accurately), give mean values of CL, CD, and CM
#
#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

TITLE = "{TITLE}"
#                                                           <----- Optional ----->
VARIABLES = "ALPHA" "N" "CL" "CD" "CM" "DT" "TSTART" "TAVG" "CLp" "CLv" "CDp" "CDv"

# Include one zone for each grid in the family that you are reporting (label them appropriately by
# changing, e.g., "NAMED GRID 1" to a description of the grid used (such as "GRID 2.R.02 R LEVEL")
# and include the word NOMINAL next to the result you feel is "best")
"""


def original_case_name(grid: GridSpec, aoa: int) -> str:
    return f"tc1_f{grid.family}_{grid.grid}_aoa{aoa}"


def candidate_case_names(grid: GridSpec, aoa: int) -> list[str]:
    original = original_case_name(grid, aoa)
    candidates = [*REPLACEMENTS.get((grid.family, grid.grid, aoa), []), original]
    deduped = []
    for candidate in candidates:
        if candidate not in deduped:
            deduped.append(candidate)
    return deduped


def force_csv_path(case_name: str) -> Path:
    return FORCE_DIR / f"{case_name}_total_forces.csv"


def final_non_empty_row(path: Path) -> dict[str, str] | None:
    final_row = None
    with path.open(newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            if any((value or "").strip() for value in row.values()):
                final_row = row
    return final_row


def parse_float(row: dict[str, str], column: str) -> float | int:
    value = (row.get(column) or "").strip()
    if not value:
        return MISSING
    try:
        return float(value)
    except ValueError:
        return MISSING


def read_values(path: Path) -> tuple[dict[str, float | int], list[str], str, str]:
    row = final_non_empty_row(path)
    if row is None:
        return missing_values(), list(VALUE_COLUMNS.values()), "", ""

    missing_columns = [
        source_column
        for source_column in VALUE_COLUMNS.values()
        if not (row.get(source_column) or "").strip()
    ]
    values = {
        target_column: parse_float(row, source_column)
        for target_column, source_column in VALUE_COLUMNS.items()
    }
    if values["CM"] != MISSING:
        values["CM"] = correct_cmy_value(values["CM"])
    return (
        values,
        missing_columns,
        (row.get("physical_step") or "").strip(),
        (row.get("pseudo_step") or "").strip(),
    )


def missing_values() -> dict[str, int]:
    return {column: MISSING for column in VALUE_COLUMNS}


def make_selection(grid: GridSpec, aoa: int) -> Selection:
    candidates = candidate_case_names(grid, aoa)
    n_unknowns = N_BY_GRID.get(grid.grid, MISSING)

    for candidate in candidates:
        path = force_csv_path(candidate)
        if path.exists():
            values, missing_columns, physical_step, pseudo_step = read_values(path)
            return Selection(
                grid=grid,
                aoa=aoa,
                n_unknowns=n_unknowns,
                selected_case=candidate,
                selected_path=path,
                candidates=candidates,
                missing_columns=missing_columns,
                values=values,
                physical_step=physical_step,
                pseudo_step=pseudo_step,
            )

    return Selection(
        grid=grid,
        aoa=aoa,
        n_unknowns=n_unknowns,
        selected_case="",
        selected_path=None,
        candidates=candidates,
        missing_columns=[],
        values=missing_values(),
    )


def make_locked_selection(grid: GridSpec, aoa: int, lock, lock_path: Path) -> Selection:
    row = get_selected_case(lock, grid.family, grid.grid, aoa)
    source_path = REPO_ROOT / str(row["force_csv"])
    values, missing_columns, physical_step, pseudo_step = read_values(source_path)
    values["CM"] = float(row["CMy_corrected"])
    return Selection(
        grid=grid,
        aoa=aoa,
        n_unknowns=int(row["node_count"]),
        selected_case=str(row["selected_case_name"]),
        selected_path=source_path,
        candidates=[str(row["selected_case_name"])],
        missing_columns=missing_columns,
        values=values,
        physical_step=physical_step,
        pseudo_step=pseudo_step,
        selection_lock=relative_path(lock_path),
    )


def format_value(value: float | int) -> str:
    if value == MISSING:
        return str(MISSING)
    return f"{float(value):.8f}"


def format_row(selection: Selection) -> str:
    values = selection.values
    return (
        f" {selection.aoa:.8f}"
        f" {selection.n_unknowns}"
        f" {format_value(values['CL'])}"
        f" {format_value(values['CD'])}"
        f" {format_value(values['CM'])}"
        f" -1"
        f" {MISSING}"
        f" {MISSING}"
        f" {format_value(values['CLp'])}"
        f" {format_value(values['CLv'])}"
        f" {format_value(values['CDp'])}"
        f" {format_value(values['CDv'])}"
    )


def zone_title(grid: GridSpec) -> str:
    label = f"NOMINAL {grid.label}" if grid.nominal else grid.label
    return f"{PARTICIPANT_ID} TC1, {label}"


def write_fm_dat(selections_by_grid: dict[str, list[Selection]]) -> None:
    FM_PATH.parent.mkdir(parents=True, exist_ok=True)
    with FM_PATH.open("w", newline="\n") as fm_file:
        fm_file.write(HEADER)
        for grid in GRIDS:
            fm_file.write(f'\nZONE T="{zone_title(grid)}"\n')
            for selection in selections_by_grid[grid.label]:
                fm_file.write(format_row(selection) + "\n")
    write_correction_metadata(FM_PATH)


def relative_path(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def write_diagnostics(selections: Iterable[Selection]) -> None:
    DIAGNOSTIC_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "zone_label",
        "family",
        "grid",
        "alpha",
        "n_unknowns",
        "status",
        "selected_case",
        "force_csv_path",
        "physical_step",
        "pseudo_step",
        "missing_columns",
        "candidate_cases",
        "selection_lock",
        *correction_metadata().keys(),
    ]
    with DIAGNOSTIC_PATH.open("w", newline="") as diagnostic_file:
        writer = csv.DictWriter(diagnostic_file, fieldnames=fieldnames)
        writer.writeheader()
        for selection in selections:
            writer.writerow(
                {
                    "zone_label": selection.grid.label,
                    "family": selection.grid.family,
                    "grid": selection.grid.grid,
                    "alpha": selection.aoa,
                    "n_unknowns": selection.n_unknowns,
                    "status": selection.status,
                    "selected_case": selection.selected_case,
                    "force_csv_path": relative_path(selection.selected_path),
                    "physical_step": selection.physical_step,
                    "pseudo_step": selection.pseudo_step,
                    "missing_columns": ";".join(selection.missing_columns),
                    "candidate_cases": ";".join(selection.candidates),
                    "selection_lock": selection.selection_lock,
                    **correction_metadata(),
                }
            )


def print_summary(selections_by_grid: dict[str, list[Selection]]) -> None:
    all_selections = [selection for grid in GRIDS for selection in selections_by_grid[grid.label]]
    selected = [selection for selection in all_selections if selection.selected_path]
    missing = [selection for selection in all_selections if selection.selected_path is None]
    replacement_count = sum(
        1
        for selection in selected
        if selection.selected_case != original_case_name(selection.grid, selection.aoa)
    )

    print(f"Wrote {FM_PATH.relative_to(REPO_ROOT)}")
    print(f"Wrote {DIAGNOSTIC_PATH.relative_to(REPO_ROOT)}")
    print(f"Selected force CSVs: {len(selected)}/{len(all_selections)}")
    print(f"Best-available replacements used: {replacement_count}")
    print(f"Missing force CSVs: {len(missing)}")
    print()
    print("Selected cases:")
    for grid in GRIDS:
        parts = []
        for selection in selections_by_grid[grid.label]:
            case_name = selection.selected_case or "MISSING"
            parts.append(f"{selection.aoa}:{case_name}")
        print(f"  {grid.label}: " + ", ".join(parts))

    if missing:
        print()
        print("Missing cases:")
        for selection in missing:
            print(
                f"  {selection.grid.label} AoA {selection.aoa}: "
                + " -> ".join(selection.candidates)
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--selection-lock",
        type=Path,
        default=DEFAULT_SELECTION_LOCK,
        help="Authoritative exact case-selection lock.",
    )
    parser.add_argument("--output", type=Path, default=FM_PATH)
    parser.add_argument("--diagnostic", type=Path, default=DIAGNOSTIC_PATH)
    return parser.parse_args()


def main() -> None:
    global FM_PATH, DIAGNOSTIC_PATH
    args = parse_args()
    FM_PATH = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    DIAGNOSTIC_PATH = (
        args.diagnostic if args.diagnostic.is_absolute() else REPO_ROOT / args.diagnostic
    )
    lock_path = (
        args.selection_lock
        if args.selection_lock.is_absolute()
        else REPO_ROOT / args.selection_lock
    )
    lock = load_submission_selection(lock_path, verify_sources=True)
    selections_by_grid = {
        grid.label: [make_locked_selection(grid, aoa, lock, lock_path) for aoa in AOAS]
        for grid in GRIDS
    }
    all_selections = [selection for grid in GRIDS for selection in selections_by_grid[grid.label]]

    write_fm_dat(selections_by_grid)
    write_diagnostics(all_selections)
    print_summary(selections_by_grid)


if __name__ == "__main__":
    main()
