#!/usr/bin/env python3
"""Export HLPW6 TC1 FM.dat for the HRLES/DDES hybrid nominal-grid runs."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from cmy_normalization import (
    correction_metadata,
    correct_cmy_columns,
    detect_likely_already_corrected,
    write_correction_metadata,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
TITLE = "004_TC1_H_01"
PARTICIPANT_ID = "004"
ZONE_LABEL = "NOMINAL R.1.TC1.04.F2_D HRLES/DDES"
N_UNKNOWNS = 164250168
AOAS = [10, 15, 20, 25, 30, 35]
STEPS_PER_CHORD = 400
CONVECTIVE_TIMES = 3
MISSING = -999

DEFAULT_INPUT = REPO_ROOT / "results" / "unsteady_total_forces_all_aoa.csv"
DEFAULT_OUTPUT = (
    REPO_ROOT / "outputs" / "hlpw6_submission" / "004_FlexCompute_Flow360" / TITLE / "FM.dat"
)
DEFAULT_DIAGNOSTIC = (
    REPO_ROOT / "outputs" / "hlpw6_submission" / "_diagnostics" / "hybrid_FM_selection.csv"
)
RESULTS_DIR = REPO_ROOT / "results"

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
#   FlexCompute note: HRLES/DDES rows below use the mean over the final {CONVECTIVE_TIMES}
#   convective times.  With {STEPS_PER_CHORD} time steps per chord, this is the final
#   {CONVECTIVE_TIMES * STEPS_PER_CHORD} physical steps for each AoA.
#
#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

TITLE = "{TITLE}"
#                                                           <----- Optional ----->
VARIABLES = "ALPHA" "N" "CL" "CD" "CM" "DT" "TSTART" "TAVG" "CLp" "CLv" "CDp" "CDv"

# Include one zone for each grid in the family that you are reporting (label them appropriately by
# changing, e.g., "NAMED GRID 1" to a description of the grid used (such as "GRID 2.R.02 R LEVEL")
# and include the word NOMINAL next to the result you feel is "best")
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export HLPW6 hybrid FM.dat from HRLES force histories."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--diagnostic", type=Path, default=DEFAULT_DIAGNOSTIC)
    parser.add_argument("--steps-per-chord", type=int, default=STEPS_PER_CHORD)
    parser.add_argument("--convective-times", type=float, default=CONVECTIVE_TIMES)
    return parser.parse_args()


def final_time_window(group: pd.DataFrame, window_steps: int) -> pd.DataFrame:
    working = group.copy()
    if "physical_step" in working.columns:
        working["_step"] = pd.to_numeric(working["physical_step"], errors="coerce")
        working = working.dropna(subset=["_step"])
        if "pseudo_step" in working.columns:
            working["_pseudo_step"] = pd.to_numeric(working["pseudo_step"], errors="coerce")
            working = (
                working.sort_values(["_step", "_pseudo_step"], na_position="first")
                .drop_duplicates(subset=["_step"], keep="last")
                .copy()
            )
        else:
            working = working.sort_values("_step")
        if working.empty:
            working = group.copy()
            working["_step"] = np.arange(len(working))
            return working.tail(window_steps).copy()
        max_step = float(working["_step"].max())
        return working.loc[working["_step"] >= max_step - window_steps + 1].copy()

    working["_step"] = np.arange(len(working))
    return working.tail(window_steps).copy()


def mean_or_missing(df: pd.DataFrame, column: str) -> float | int:
    if column not in df.columns:
        return MISSING
    values = pd.to_numeric(df[column], errors="coerce").dropna()
    if values.empty:
        return MISSING
    return float(values.mean())


def infer_source_file(aoa: int, selected: pd.DataFrame) -> str:
    if "source_file" in selected.columns:
        values = sorted(set(map(str, selected["source_file"].dropna())))
        if values:
            return ";".join(values)
    if "case_id" not in selected.columns or selected.empty:
        return ""
    case_ids = sorted(set(map(str, selected["case_id"].dropna())))
    paths = []
    for case_id in case_ids:
        candidate = RESULTS_DIR / f"total_forces_aoa_{aoa}_{case_id}.csv"
        paths.append(str(candidate))
    return ";".join(paths)


def format_value(value: float | int) -> str:
    if value == MISSING:
        return str(MISSING)
    return f"{float(value):.8f}"


def build_rows(
    df: pd.DataFrame, steps_per_chord: int, convective_times: float
) -> tuple[list[dict], list[dict]]:
    window_steps = int(round(steps_per_chord * convective_times))
    output_rows: list[dict] = []
    diagnostic_rows: list[dict] = []

    for aoa in AOAS:
        group = df.loc[pd.to_numeric(df["aoa"], errors="coerce") == aoa].copy()
        if group.empty:
            values = {target: MISSING for target in VALUE_COLUMNS}
            output_rows.append(
                {
                    "aoa": aoa,
                    "N": N_UNKNOWNS,
                    "DT": 1.0 / steps_per_chord,
                    "TSTART": MISSING,
                    "TAVG": MISSING,
                    **values,
                }
            )
            diagnostic_rows.append(
                {
                    "aoa": aoa,
                    "status": "missing_aoa",
                    "case_id": "",
                    "case_name": "",
                    "source_file": "",
                    "n_samples": 0,
                    "first_step": "",
                    "last_step": "",
                    "TSTART": MISSING,
                    "TAVG": MISSING,
                    **values,
                }
            )
            continue

        selected = final_time_window(group, window_steps)
        values = {
            target: mean_or_missing(selected, source) for target, source in VALUE_COLUMNS.items()
        }
        first_step = (
            float(selected["_step"].min()) if "_step" in selected and not selected.empty else np.nan
        )
        last_step = (
            float(selected["_step"].max()) if "_step" in selected and not selected.empty else np.nan
        )
        tstart = first_step / steps_per_chord if np.isfinite(first_step) else MISSING
        tavg = len(selected) / steps_per_chord if not selected.empty else MISSING
        case_id = ";".join(sorted(set(map(str, selected.get("case_id", pd.Series(dtype=str))))))
        case_name = ";".join(sorted(set(map(str, selected.get("case_name", pd.Series(dtype=str))))))
        source_file = infer_source_file(aoa, selected)

        output_rows.append(
            {
                "aoa": aoa,
                "N": N_UNKNOWNS,
                "DT": 1.0 / steps_per_chord,
                "TSTART": tstart,
                "TAVG": tavg,
                **values,
            }
        )
        diagnostic_rows.append(
            {
                "aoa": aoa,
                "status": "selected",
                "case_id": case_id,
                "case_name": case_name,
                "source_file": source_file,
                "n_samples": len(selected),
                "first_step": first_step,
                "last_step": last_step,
                "TSTART": tstart,
                "TAVG": tavg,
                **values,
            }
        )

    return output_rows, diagnostic_rows


def write_fm_dat(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [HEADER.rstrip(), "", f'ZONE T="{PARTICIPANT_ID} TC1, {ZONE_LABEL}"']
    for row in rows:
        fields = [
            f"{float(row['aoa']):.8f}",
            str(int(row["N"])),
            format_value(row["CL"]),
            format_value(row["CD"]),
            format_value(row["CM"]),
            format_value(row["DT"]),
            format_value(row["TSTART"]),
            format_value(row["TAVG"]),
            format_value(row["CLp"]),
            format_value(row["CLv"]),
            format_value(row["CDp"]),
            format_value(row["CDv"]),
        ]
        lines.append(" " + " ".join(fields))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_correction_metadata(path)


def validate_fm(path: Path) -> tuple[int, int]:
    zones = 0
    rows = 0
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("ZONE "):
            zones += 1
            continue
        if (
            not line
            or line.startswith("#")
            or line.startswith("TITLE")
            or line.startswith("VARIABLES")
        ):
            continue
        parts = line.split()
        if len(parts) == 12:
            [float(part) for part in parts]
            rows += 1
    return zones, rows


def main() -> None:
    args = parse_args()
    df = pd.read_csv(args.input)
    if not detect_likely_already_corrected(df):
        df = correct_cmy_columns(
            df,
            source_is_raw=False,
            add_metadata=True,
        )
    rows, diagnostic_rows = build_rows(df, args.steps_per_chord, args.convective_times)

    write_fm_dat(args.output, rows)
    args.diagnostic.parent.mkdir(parents=True, exist_ok=True)
    diagnostic = pd.DataFrame(diagnostic_rows)
    for column, value in correction_metadata().items():
        diagnostic[column] = value
    diagnostic.to_csv(args.diagnostic, index=False)
    zones, data_rows = validate_fm(args.output)

    print(f"Wrote hybrid FM.dat: {args.output}")
    print(f"Wrote diagnostics: {args.diagnostic}")
    print(f"zones: {zones}")
    print(f"rows: {data_rows}")
    print("AoAs:", ", ".join(str(row["aoa"]) for row in rows))
    print("Title:", TITLE)
    print("Zone:", ZONE_LABEL)


if __name__ == "__main__":
    main()
