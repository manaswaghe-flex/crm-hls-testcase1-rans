#!/usr/bin/env python3
"""Export HLPW6 TC1 nominal-grid Cp/Cf surface cut data."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import math
from pathlib import Path
import re
import sys
from typing import Any


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import REPO_ROOT
from submission_selection import (
    DEFAULT_SELECTION_LOCK,
    get_selected_case,
    load_submission_selection,
)

PRESSURE_ROWS_XLSX = REPO_ROOT / "data" / "reference" / "hlpw6_tc1" / "TC1_Pressure_Rows.xlsx"
SURFACE_ROOT = REPO_ROOT / "outputs" / "surface_outputs" / "extracted"
SUBMISSION_DIR = (
    REPO_ROOT / "outputs" / "hlpw6_submission" / "004_FlexCompute_Flow360" / "004_TC1_R_01"
)
OUTPUT_PATH = SUBMISSION_DIR / "nominalgrid_cpcf.dat"
DIAGNOSTIC_DIR = REPO_ROOT / "outputs" / "hlpw6_submission" / "_diagnostics"
PRESSURE_ROWS_CSV = DIAGNOSTIC_DIR / "pressure_rows_cleaned.csv"
SURFACE_MAPPING_CSV = DIAGNOSTIC_DIR / "surface_element_mapping.csv"
ZONE_COUNTS_CSV = DIAGNOSTIC_DIR / "nominalgrid_cpcf_zone_counts.csv"
SAMPLING_REPORT_TXT = DIAGNOSTIC_DIR / "nominalgrid_cpcf_sampling_report.txt"
SELECTION_LOCK_PATH = ""

TITLE = "004_TC1_R_01"
PARTICIPANT_ID = "004"
NOMINAL_GRID_LABEL = "R.1.TC1.04.F2_D"
N_UNKNOWN = "164250168"
EXPECTED_ZONE_COUNT = 144
EMPTY_ZONE_LIMIT_FRACTION = 0.10

AOA_CASES = {
    10: "tc1_f4_F2_D_aoa10",
    15: "tc1_f4_F2_D_aoa15",
    20: "tc1_f4_F2_D_aoa20",
    25: "tc1_f4_F2_D_aoa25",
    30: "tc1_f4_F2_D_aoa30",
    35: "tc1_f4_F2_D_aoa35_20k",
}

BELT_ORDER = [
    "SA",
    "SB",
    "SC",
    "SD",
    "SE",
    "SF",
    "SG",
    "WA",
    "WB",
    "WC",
    "WD",
    "WE",
    "WF",
    "WG",
    "FA",
    "FB",
    "FC",
    "WSA",
    "WSB",
    "WSC",
    "WSD",
    "WSE",
    "WSF",
    "FSF",
]
EXPECTED_BELTS = set(BELT_ORDER)

CHORDWISE_BELTS = {
    "SA",
    "SB",
    "SC",
    "SD",
    "SE",
    "SF",
    "SG",
    "WA",
    "WB",
    "WC",
    "WD",
    "WE",
    "WF",
    "WG",
    "FA",
    "FB",
    "FC",
}
SPANWISE_BELTS = {"WSA", "WSB", "WSC", "WSD", "WSE", "WSF", "FSF"}

SURFACE_ELEMENT_MAP = {
    "surface_1": "Flap",
    "surface_2": "Other",
    "surface_3": "Slat",
    "surface_4": "Other",
    "surface_6": "Wing",
}

VARIABLES = ["X", "Y", "Z", "CP", "CF", "CFX", "CFY", "CFZ"]
REQUIRED_ARRAYS = ["Cp", "Cf", "CfVec"]
ZONE_RE = re.compile(r'^ZONE\s+T="([^"]+)"')
SURFACE_ID_RE = re.compile(r"(surface_\d+)")

HEADER = f"""#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
#
#   HLPW-6 Surface Pressure & Skin Friction Distribution DATA SUBMITTAL FORM for Test Case 1, March 3rd 2026, RevNew
#   Author: DJH, adapted from HLPW-5 submission files
#
#       NOMENCLATURE:
#                  N:   Number of unknowns (grid points for node-centered code, grid cells for cell-centered code)
#            X, Y, Z:   Coordinates of each computational point on the pressure cut in inches
#                 CP:   Coefficient of pressure - give mean if not converged to steady-state
#                 CF:   Skin-friction coefficient at wall = tau_w/(freestream dynamic pressure)
#                                               - give mean if not converged to steady-state
#      CFX, CFY, CFZ:   Components of skin-friction coefficient at wall
#                                               - give mean if not converged to steady-state
#
#              ALPHA:   Angle of attack, deg.
#                MAC:   Mean aerodynamic chord = 30 inches
#                MRC:   x = 34.8082 inches, y = 0.0 inches, z = 0 inches
#
#                XXX:   Participant ID (assigned by HLPW committee); e.g., 001, 020, 147
#                TFG:   TFG the submission should fall under (e.g. R, S, A, H)
#            DATASET:   Sequential number, should start at 01 for each participant and TFG
#
#             Nomenclature for pressure bands:
#             W:      Indicates plane on the wing (along chordwise rows WA to WG, spanwise row WSA-WSF)
#             S:      Indicates cut on slat element (along chordwise rows SA to SG)
#             Flap:   Indicates cut on flap element (along chordwise rows FA to FC, spanwise row FSF)
#
#    FLOW CONDITIONS:
#            Angles of Attack: 10, 15, 20, 25, 30, 35 deg
#                 Mach Number: 0.20
#             Reynolds Number: 3.55 million (based on MAC)
#             Freestream Temp: 518.67 R
#
#              NOTES: 1. All numerical data fields can be free-formatted
#                     2. Please use at least 5 decimal places in the numerical values for CP, CF, etc.
#                     3. If data are NOT provided, please fill data fields with a numerical value of "-999"
#                     4. If not converged to steady-state (i.e., if run with a scale-resolving simulation
#                        or run time-accurately), give mean values of everything
#                     5. Nominal grid is {NOMINAL_GRID_LABEL}
#
#+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

TITLE = "{TITLE}"

#                            <----- Optional ----->
VARIABLES = "X" "Y" "Z" "CP" "CF" "CFX" "CFY" "CFZ"

DATASETAUXDATA N_NUMBEROFUNKNOWNS_AOA_10p0 = "{N_UNKNOWN}"
DATASETAUXDATA N_NUMBEROFUNKNOWNS_AOA_15p0 = "{N_UNKNOWN}"
DATASETAUXDATA N_NUMBEROFUNKNOWNS_AOA_20p0 = "{N_UNKNOWN}"
DATASETAUXDATA N_NUMBEROFUNKNOWNS_AOA_25p0 = "{N_UNKNOWN}"
DATASETAUXDATA N_NUMBEROFUNKNOWNS_AOA_30p0 = "{N_UNKNOWN}"
DATASETAUXDATA N_NUMBEROFUNKNOWNS_AOA_35p0 = "{N_UNKNOWN}"
"""


@dataclass(frozen=True)
class PressureRow:
    element: str
    belt: str
    a: float
    b: float
    c: float
    d: float
    reference_x: float
    reference_y: float
    reference_z: float
    row_type: str

    @property
    def normal(self) -> tuple[float, float, float]:
        return (self.a, self.b, self.c)

    @property
    def reference(self) -> tuple[float, float, float]:
        return (self.reference_x, self.reference_y, self.reference_z)


@dataclass
class SurfaceInfo:
    case_name: str
    path: Path
    surface_id: str
    n_points: int
    n_cells: int
    bounds: tuple[float, float, float, float, float, float]
    arrays: list[str]
    inferred_element_candidate: str
    configured_element: str
    status: str


@dataclass
class ZoneResult:
    aoa: int
    case_name: str
    belt: str
    element: str
    row_type: str
    point_count: int
    xmin: float | None
    xmax: float | None
    ymin: float | None
    ymax: float | None
    zmin: float | None
    zmax: float | None
    reference_projection_distance: float
    status: str
    warning: str
    rows: list[tuple[float, float, float, float, float, float, float, float]]


def load_dependencies() -> tuple[Any, Any, Any]:
    missing: list[str] = []
    try:
        import numpy as np
    except Exception:
        np = None
        missing.append("numpy")
    try:
        import pandas as pd
    except Exception:
        pd = None
        missing.append("pandas")
    try:
        import pyvista as pv
    except Exception:
        pv = None
        missing.append("pyvista")

    if missing:
        install = "pip install pyvista pandas openpyxl numpy"
        if "pyvista" in missing:
            install = "pip install pyvista"
        raise RuntimeError(
            "Missing required Python package(s): "
            + ", ".join(missing)
            + f". Install with: {install}"
        )
    return np, pd, pv


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export HLPW6 TC1 nominalgrid_cpcf.dat from nominal-grid Flow360 surfaces."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Parse inputs and write diagnostics only."
    )
    parser.add_argument("--write", action="store_true", help="Write nominalgrid_cpcf.dat.")
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Permit writing when more than 10 percent of requested zones are empty.",
    )
    parser.add_argument(
        "--case-name",
        action="append",
        default=[],
        help="Optional repeatable case-name filter for testing.",
    )
    parser.add_argument(
        "--aoa",
        action="append",
        type=int,
        default=[],
        help="Optional repeatable AoA filter for testing.",
    )
    parser.add_argument(
        "--selection-lock",
        type=Path,
        default=DEFAULT_SELECTION_LOCK,
        help="Authoritative exact case-selection lock for nominal F2_D surface sources.",
    )
    return parser.parse_args()


def selected_aoa_cases(args: argparse.Namespace) -> dict[int, str]:
    selected = dict(AOA_CASES)
    if args.aoa:
        wanted = set(args.aoa)
        selected = {aoa: case for aoa, case in selected.items() if aoa in wanted}
    if args.case_name:
        wanted_cases = set(args.case_name)
        selected = {aoa: case for aoa, case in selected.items() if case in wanted_cases}
    if not selected:
        raise ValueError("No AoA/case combinations selected by the provided filters.")
    return selected


def finite_float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(result):
        return None
    return result


def parse_pressure_rows(pd: Any) -> list[PressureRow]:
    if not PRESSURE_ROWS_XLSX.exists():
        raise FileNotFoundError(PRESSURE_ROWS_XLSX)

    df = pd.read_excel(PRESSURE_ROWS_XLSX, header=None, engine="openpyxl")
    rows_by_belt: dict[str, PressureRow] = {}
    current_element = ""

    for _, raw_row in df.iterrows():
        first = "" if pd.isna(raw_row.iloc[0]) else str(raw_row.iloc[0]).strip()
        if first in {"Slat", "Wing", "Flap"}:
            current_element = first

        belt = "" if pd.isna(raw_row.iloc[1]) else str(raw_row.iloc[1]).strip()
        if belt not in EXPECTED_BELTS:
            continue

        values = [finite_float(raw_row.iloc[index]) for index in (2, 3, 4, 5, 7, 8, 9)]
        if any(value is None for value in values):
            continue

        row_type = "spanwise" if belt in SPANWISE_BELTS else "chordwise"
        element = first if first in {"Slat", "Wing", "Flap"} else current_element
        if not element:
            raise ValueError(f"Could not determine element for pressure belt {belt}")

        a, b, c, d, ref_x, ref_y, ref_z = [float(value) for value in values]
        rows_by_belt[belt] = PressureRow(
            element=element,
            belt=belt,
            a=a,
            b=b,
            c=c,
            d=d,
            reference_x=ref_x,
            reference_y=ref_y,
            reference_z=ref_z,
            row_type=row_type,
        )

    missing = [belt for belt in BELT_ORDER if belt not in rows_by_belt]
    extra = sorted(set(rows_by_belt) - EXPECTED_BELTS)
    if missing or extra:
        raise ValueError(f"Pressure row parse mismatch. Missing: {missing}; extra: {extra}")

    rows = [rows_by_belt[belt] for belt in BELT_ORDER]
    if len(rows) != 24:
        raise ValueError(f"Expected 24 pressure rows, found {len(rows)}")
    return rows


def write_pressure_rows_csv(rows: list[PressureRow]) -> None:
    DIAGNOSTIC_DIR.mkdir(parents=True, exist_ok=True)
    with PRESSURE_ROWS_CSV.open("w", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=[
                "element",
                "belt",
                "A",
                "B",
                "C",
                "D",
                "reference_x",
                "reference_y",
                "reference_z",
                "row_type",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "element": row.element,
                    "belt": row.belt,
                    "A": row.a,
                    "B": row.b,
                    "C": row.c,
                    "D": row.d,
                    "reference_x": row.reference_x,
                    "reference_y": row.reference_y,
                    "reference_z": row.reference_z,
                    "row_type": row.row_type,
                }
            )


def surface_id(path: Path) -> str:
    match = SURFACE_ID_RE.search(path.name)
    if match is None:
        return path.stem
    return match.group(1)


def find_surface_files(case_name: str) -> list[Path]:
    case_dir = SURFACE_ROOT / case_name
    if not case_dir.exists():
        raise FileNotFoundError(case_dir)
    pvtus = sorted(case_dir.glob("surface_*.pvtu"))
    if pvtus:
        return pvtus
    return sorted(path for path in case_dir.glob("surface_*.vtu") if "_proc" not in path.stem)


def arrays_found(mesh: Any) -> list[str]:
    return sorted(
        set(str(name) for name in mesh.point_data.keys())
        | set(str(name) for name in mesh.cell_data.keys())
    )


def infer_candidate_from_bounds(bounds: tuple[float, float, float, float, float, float]) -> str:
    xmin, xmax, ymin, ymax, zmin, zmax = bounds
    if zmin < -3.4 and xmax < 65 and ymax < 45:
        return "Flap"
    if xmax < 60 and ymax >= 70 and zmax <= 0.2:
        return "Slat"
    if xmax > 80 and ymax >= 70 and zmax > 1.0:
        return "Wing"
    return "Other"


def inspect_surfaces(
    pv: Any, selected_cases: dict[int, str], warnings: list[str]
) -> dict[str, list[SurfaceInfo]]:
    surface_infos_by_case: dict[str, list[SurfaceInfo]] = {}
    for case_name in selected_cases.values():
        infos: list[SurfaceInfo] = []
        for path in find_surface_files(case_name):
            mesh = pv.read(path)
            sid = surface_id(path)
            bounds = tuple(float(value) for value in mesh.bounds)
            configured = SURFACE_ELEMENT_MAP.get(sid, "Unmapped")
            inferred = infer_candidate_from_bounds(bounds)
            status = "configured" if configured != "Unmapped" else "unmapped"
            missing_arrays = [array for array in REQUIRED_ARRAYS if array not in arrays_found(mesh)]
            if missing_arrays:
                status = "missing_arrays"
                warnings.append(
                    f"{case_name}/{path.name} is missing arrays: {', '.join(missing_arrays)}"
                )
            infos.append(
                SurfaceInfo(
                    case_name=case_name,
                    path=path,
                    surface_id=sid,
                    n_points=int(mesh.n_points),
                    n_cells=int(mesh.n_cells),
                    bounds=bounds,
                    arrays=arrays_found(mesh),
                    inferred_element_candidate=inferred,
                    configured_element=configured,
                    status=status,
                )
            )
        surface_infos_by_case[case_name] = infos
    return surface_infos_by_case


def write_surface_mapping_csv(surface_infos_by_case: dict[str, list[SurfaceInfo]]) -> None:
    DIAGNOSTIC_DIR.mkdir(parents=True, exist_ok=True)
    with SURFACE_MAPPING_CSV.open("w", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=[
                "case_name",
                "surface_file",
                "surface_id",
                "n_points",
                "n_cells",
                "xmin",
                "xmax",
                "ymin",
                "ymax",
                "zmin",
                "zmax",
                "arrays",
                "inferred_element_candidate",
                "configured_element",
                "status",
            ],
        )
        writer.writeheader()
        for infos in surface_infos_by_case.values():
            for info in infos:
                xmin, xmax, ymin, ymax, zmin, zmax = info.bounds
                writer.writerow(
                    {
                        "case_name": info.case_name,
                        "surface_file": relative_path(info.path),
                        "surface_id": info.surface_id,
                        "n_points": info.n_points,
                        "n_cells": info.n_cells,
                        "xmin": xmin,
                        "xmax": xmax,
                        "ymin": ymin,
                        "ymax": ymax,
                        "zmin": zmin,
                        "zmax": zmax,
                        "arrays": ";".join(info.arrays),
                        "inferred_element_candidate": info.inferred_element_candidate,
                        "configured_element": info.configured_element,
                        "status": info.status,
                    }
                )


def relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def validate_mapping_and_units(
    pressure_rows: list[PressureRow],
    surface_infos_by_case: dict[str, list[SurfaceInfo]],
    warnings: list[str],
) -> None:
    required_elements = {"Slat", "Wing", "Flap"}
    pressure_refs = [(row.reference_x, row.reference_y, row.reference_z) for row in pressure_rows]
    ref_x = [point[0] for point in pressure_refs]
    ref_y = [point[1] for point in pressure_refs]
    ref_z = [point[2] for point in pressure_refs]

    for case_name, infos in surface_infos_by_case.items():
        configured_elements = {info.configured_element for info in infos}
        missing_elements = required_elements - configured_elements
        if missing_elements:
            raise RuntimeError(
                f"{case_name} has no configured surface for: {', '.join(sorted(missing_elements))}"
            )
        bad_infos = [info for info in infos if info.status == "missing_arrays"]
        if bad_infos:
            raise RuntimeError(
                f"{case_name} has surfaces missing required arrays; see {SURFACE_MAPPING_CSV}"
            )

        xmin = min(info.bounds[0] for info in infos)
        xmax = max(info.bounds[1] for info in infos)
        ymin = min(info.bounds[2] for info in infos)
        ymax = max(info.bounds[3] for info in infos)
        zmin = min(info.bounds[4] for info in infos)
        zmax = max(info.bounds[5] for info in infos)

        if xmax - xmin < 50 or ymax - ymin < 50 or xmax < 70 or ymax < 70:
            raise RuntimeError(
                f"{case_name} surface bounds do not look inch-scale CRM-HLS: "
                f"x=({xmin}, {xmax}), y=({ymin}, {ymax}), z=({zmin}, {zmax})"
            )
        margin = 5.0
        if (
            min(ref_x) < xmin - margin
            or max(ref_x) > xmax + margin
            or min(ref_y) < ymin - margin
            or max(ref_y) > ymax + margin
            or min(ref_z) < zmin - margin
            or max(ref_z) > zmax + margin
        ):
            warnings.append(
                f"{case_name} pressure-row reference bounds are near/outside mesh bounds; "
                "sampling will still use plane cuts."
            )


def projection(np: Any, pressure_row: PressureRow) -> tuple[Any, float, Any]:
    normal = np.asarray(pressure_row.normal, dtype=float)
    ref = np.asarray(pressure_row.reference, dtype=float)
    norm_squared = float(np.dot(normal, normal))
    if norm_squared <= 0:
        raise ValueError(f"Pressure row {pressure_row.belt} has zero plane normal")
    origin = normal * pressure_row.d / norm_squared
    signed_distance = (float(np.dot(normal, ref)) - pressure_row.d) / math.sqrt(norm_squared)
    projected_ref = ref - signed_distance * normal / math.sqrt(norm_squared)
    return origin, abs(signed_distance), projected_ref


def prepare_mesh_for_sampling(mesh: Any) -> Any:
    array_names = arrays_found(mesh)
    needs_conversion = any(
        name not in mesh.point_data and name in mesh.cell_data for name in REQUIRED_ARRAYS
    )
    if needs_conversion:
        mesh = mesh.cell_data_to_point_data(pass_cell_data=False)
        array_names = arrays_found(mesh)
    missing = [name for name in REQUIRED_ARRAYS if name not in array_names]
    if missing:
        raise RuntimeError(
            f"Mesh is missing required arrays after conversion: {', '.join(missing)}"
        )
    return mesh


def get_cfvec_components(np: Any, point_data: Any, n_points: int) -> tuple[Any, Any, Any]:
    if "CfVec" in point_data:
        cf_vec = np.asarray(point_data["CfVec"], dtype=float)
        if cf_vec.ndim == 2 and cf_vec.shape[1] >= 3:
            return cf_vec[:, 0], cf_vec[:, 1], cf_vec[:, 2]
        flat = cf_vec.reshape(-1)
        if len(flat) == 3 * n_points:
            reshaped = flat.reshape((n_points, 3))
            return reshaped[:, 0], reshaped[:, 1], reshaped[:, 2]

    component_sets = [
        ("CfVec_0", "CfVec_1", "CfVec_2"),
        ("CfVec[0]", "CfVec[1]", "CfVec[2]"),
        ("CfVecX", "CfVecY", "CfVecZ"),
        ("CFX", "CFY", "CFZ"),
    ]
    for names in component_sets:
        if all(name in point_data for name in names):
            return tuple(np.asarray(point_data[name], dtype=float) for name in names)
    raise RuntimeError("Could not interpret CfVec as a vector or three scalar components")


def unique_sample_indices(np: Any, points: Any, tolerance: float = 1.0e-5) -> Any:
    if len(points) == 0:
        return np.asarray([], dtype=int)
    keys = np.round(points / tolerance).astype(np.int64)
    _, unique_indices = np.unique(keys, axis=0, return_index=True)
    return np.sort(unique_indices)


def sample_surface_cut(
    np: Any,
    mesh: Any,
    pressure_row: PressureRow,
) -> tuple[list[tuple[float, float, float, float, float, float, float, float]], float]:
    normal = np.asarray(pressure_row.normal, dtype=float)
    origin, projection_distance, projected_ref = projection(np, pressure_row)
    sliced = mesh.slice(normal=normal, origin=origin)
    if sliced.n_points == 0:
        return [], projection_distance

    points = np.asarray(sliced.points, dtype=float)
    cp = np.asarray(sliced.point_data["Cp"], dtype=float).reshape(-1)
    cf = np.asarray(sliced.point_data["Cf"], dtype=float).reshape(-1)
    cfx, cfy, cfz = get_cfvec_components(np, sliced.point_data, sliced.n_points)

    mask = np.isfinite(points).all(axis=1)
    for values in (cp, cf, cfx, cfy, cfz):
        mask &= np.isfinite(values)

    if pressure_row.row_type == "spanwise":
        mask &= points[:, 1] >= projected_ref[1] - 1.0e-3
        mask &= points[:, 1] <= 72.5
        if pressure_row.element == "Wing":
            mask &= points[:, 2] >= projected_ref[2] - 0.35

    points = points[mask]
    cp = cp[mask]
    cf = cf[mask]
    cfx = cfx[mask]
    cfy = cfy[mask]
    cfz = cfz[mask]

    if len(points) == 0:
        return [], projection_distance

    unique_indices = unique_sample_indices(np, points)
    points = points[unique_indices]
    cp = cp[unique_indices]
    cf = cf[unique_indices]
    cfx = cfx[unique_indices]
    cfy = cfy[unique_indices]
    cfz = cfz[unique_indices]

    if pressure_row.row_type == "spanwise":
        order = np.lexsort((points[:, 2], points[:, 0], points[:, 1]))
    else:
        order = np.lexsort((points[:, 2], points[:, 1], points[:, 0]))

    rows = []
    for index in order:
        rows.append(
            (
                float(points[index, 0]),
                float(points[index, 1]),
                float(points[index, 2]),
                float(cp[index]),
                float(cf[index]),
                float(cfx[index]),
                float(cfy[index]),
                float(cfz[index]),
            )
        )
    return rows, projection_distance


def load_element_meshes(
    pv: Any,
    surface_infos: list[SurfaceInfo],
) -> dict[str, list[Any]]:
    meshes_by_element: dict[str, list[Any]] = {"Slat": [], "Wing": [], "Flap": []}
    for info in surface_infos:
        if info.configured_element not in meshes_by_element:
            continue
        mesh = prepare_mesh_for_sampling(pv.read(info.path))
        meshes_by_element[info.configured_element].append(mesh)
    return meshes_by_element


def sample_case_zones(
    np: Any,
    pv: Any,
    aoa: int,
    case_name: str,
    pressure_rows: list[PressureRow],
    surface_infos: list[SurfaceInfo],
    warnings: list[str],
) -> list[ZoneResult]:
    meshes_by_element = load_element_meshes(pv, surface_infos)
    zone_results: list[ZoneResult] = []
    for pressure_row in pressure_rows:
        all_rows: list[tuple[float, float, float, float, float, float, float, float]] = []
        projection_distance = 0.0
        for mesh in meshes_by_element.get(pressure_row.element, []):
            rows, projection_distance = sample_surface_cut(np, mesh, pressure_row)
            all_rows.extend(rows)

        if all_rows:
            values_by_column = list(zip(*all_rows))
            status = "sampled"
            warning = ""
            bounds = (
                min(values_by_column[0]),
                max(values_by_column[0]),
                min(values_by_column[1]),
                max(values_by_column[1]),
                min(values_by_column[2]),
                max(values_by_column[2]),
            )
        else:
            status = "empty"
            warning = "empty slice"
            warnings.append(f"AoA {aoa} belt {pressure_row.belt}: empty slice")
            bounds = (None, None, None, None, None, None)

        zone_results.append(
            ZoneResult(
                aoa=aoa,
                case_name=case_name,
                belt=pressure_row.belt,
                element=pressure_row.element,
                row_type=pressure_row.row_type,
                point_count=len(all_rows),
                xmin=bounds[0],
                xmax=bounds[1],
                ymin=bounds[2],
                ymax=bounds[3],
                zmin=bounds[4],
                zmax=bounds[5],
                reference_projection_distance=projection_distance,
                status=status,
                warning=warning,
                rows=all_rows,
            )
        )
    return zone_results


def dry_run_zone_results(
    selected_cases: dict[int, str], pressure_rows: list[PressureRow]
) -> list[ZoneResult]:
    results: list[ZoneResult] = []
    for aoa, case_name in selected_cases.items():
        for pressure_row in pressure_rows:
            results.append(
                ZoneResult(
                    aoa=aoa,
                    case_name=case_name,
                    belt=pressure_row.belt,
                    element=pressure_row.element,
                    row_type=pressure_row.row_type,
                    point_count=0,
                    xmin=None,
                    xmax=None,
                    ymin=None,
                    ymax=None,
                    zmin=None,
                    zmax=None,
                    reference_projection_distance=0.0,
                    status="not_sampled_dry_run",
                    warning="",
                    rows=[],
                )
            )
    return results


def write_zone_counts_csv(zone_results: list[ZoneResult]) -> None:
    DIAGNOSTIC_DIR.mkdir(parents=True, exist_ok=True)
    with ZONE_COUNTS_CSV.open("w", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=[
                "aoa_deg",
                "case_name",
                "belt",
                "element",
                "row_type",
                "sampled_points",
                "xmin",
                "xmax",
                "ymin",
                "ymax",
                "zmin",
                "zmax",
                "reference_projection_distance",
                "status",
                "warning",
            ],
        )
        writer.writeheader()
        for result in zone_results:
            writer.writerow(
                {
                    "aoa_deg": result.aoa,
                    "case_name": result.case_name,
                    "belt": result.belt,
                    "element": result.element,
                    "row_type": result.row_type,
                    "sampled_points": result.point_count,
                    "xmin": "" if result.xmin is None else result.xmin,
                    "xmax": "" if result.xmax is None else result.xmax,
                    "ymin": "" if result.ymin is None else result.ymin,
                    "ymax": "" if result.ymax is None else result.ymax,
                    "zmin": "" if result.zmin is None else result.zmin,
                    "zmax": "" if result.zmax is None else result.zmax,
                    "reference_projection_distance": result.reference_projection_distance,
                    "status": result.status,
                    "warning": result.warning,
                }
            )


def format_float(value: float) -> str:
    return f"{value:.8f}"


def write_nominalgrid_cpcf(zone_results: list[ZoneResult]) -> None:
    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", newline="\n") as out_file:
        out_file.write(HEADER)
        for result in zone_results:
            out_file.write(
                f'\nZONE T="{PARTICIPANT_ID} TC1, {NOMINAL_GRID_LABEL} '
                f'AoA {result.aoa} {result.belt}"\n'
            )
            for row in result.rows:
                out_file.write(" ".join(format_float(value) for value in row) + "\n")


def parse_nominalgrid_cpcf(path: Path) -> tuple[list[str], list[str], int, int, list[list[str]]]:
    variables: list[str] = []
    zone_titles: list[str] = []
    data_rows: list[list[str]] = []

    for line in path.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("VARIABLES"):
            variables = re.findall(r'"([^"]+)"', stripped)
        zone_match = ZONE_RE.match(stripped)
        if zone_match:
            zone_titles.append(zone_match.group(1))
            continue
        if not stripped or stripped.startswith("#"):
            continue
        first = stripped[0]
        if first.isdigit() or first in {"-", "+"}:
            data_rows.append(stripped.split())

    aoas = {
        int(match.group(1)) for title in zone_titles if (match := re.search(r"AoA\s+(\d+)", title))
    }
    return variables, zone_titles, len(aoas), len(data_rows), data_rows


def validate_written_file(expected_aoas: list[int]) -> tuple[int, int, int, int]:
    if not OUTPUT_PATH.exists():
        raise FileNotFoundError(OUTPUT_PATH)
    variables, zone_titles, aoa_count, total_rows, data_rows = parse_nominalgrid_cpcf(OUTPUT_PATH)
    if variables != VARIABLES:
        raise ValueError(f"Unexpected VARIABLES: {variables}")
    if len(zone_titles) != len(expected_aoas) * len(BELT_ORDER):
        raise ValueError(
            f"Expected {len(expected_aoas) * len(BELT_ORDER)} zones, found {len(zone_titles)}"
        )
    if aoa_count != len(expected_aoas):
        raise ValueError(f"Expected {len(expected_aoas)} AoAs, found {aoa_count}")

    zone_keys = set()
    for title in zone_titles:
        aoa_match = re.search(r"AoA\s+(\d+)", title)
        belt_match = re.search(r"\s([A-Z]{2,3})$", title)
        if aoa_match and belt_match:
            zone_keys.add((int(aoa_match.group(1)), belt_match.group(1)))
    expected_keys = {(aoa, belt) for aoa in expected_aoas for belt in BELT_ORDER}
    if zone_keys != expected_keys:
        missing = sorted(expected_keys - zone_keys)
        extra = sorted(zone_keys - expected_keys)
        raise ValueError(f"Zone key mismatch. Missing: {missing}; extra: {extra}")

    for row in data_rows:
        if len(row) != len(VARIABLES):
            raise ValueError(f"Data row has {len(row)} values instead of {len(VARIABLES)}: {row}")
        for token in row:
            value = float(token)
            if math.isnan(value) or math.isinf(value):
                raise ValueError(f"Data row contains NaN/inf: {row}")
        for token in row[3:]:
            mantissa = token.lower().split("e", 1)[0]
            decimals = mantissa.split(".", 1)[1] if "." in mantissa else ""
            if len(decimals) < 5:
                raise ValueError(f"Output field lacks 5 decimals: {token}")

    return aoa_count, len(BELT_ORDER), len(zone_titles), total_rows


def write_sampling_report(
    selected_cases: dict[int, str],
    pressure_rows: list[PressureRow],
    surface_infos_by_case: dict[str, list[SurfaceInfo]],
    zone_results: list[ZoneResult],
    warnings: list[str],
    mode: str,
) -> None:
    DIAGNOSTIC_DIR.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append(f"mode: {mode}")
    lines.append(f"selection lock: {SELECTION_LOCK_PATH or 'not supplied'}")
    lines.append(f"parsed pressure rows count: {len(pressure_rows)} (expected 24)")
    lines.append("")
    lines.append("pressure rows by row_type and element:")
    for row_type in ("chordwise", "spanwise"):
        for element in ("Slat", "Wing", "Flap"):
            belts = [
                row.belt
                for row in pressure_rows
                if row.row_type == row_type and row.element == element
            ]
            if belts:
                lines.append(f"  {row_type} {element}: {', '.join(belts)}")
    lines.append("")
    lines.append("AoA/case mapping:")
    for aoa, case_name in selected_cases.items():
        lines.append(f"  AoA {aoa}: {case_name}")
    lines.append("")
    lines.append("surface files read per case and inferred/configured mapping:")
    for case_name, infos in surface_infos_by_case.items():
        lines.append(f"  {case_name}:")
        for info in infos:
            bounds = ", ".join(f"{value:.6g}" for value in info.bounds)
            lines.append(
                f"    {info.path.name}: bounds=({bounds}); arrays={';'.join(info.arrays)}; "
                f"inferred={info.inferred_element_candidate}; configured={info.configured_element}; "
                f"status={info.status}"
            )
    lines.append("")
    lines.append("per AoA/belt sampled point counts:")
    for result in zone_results:
        bounds = (
            "empty"
            if result.xmin is None
            else (
                f"x=({result.xmin:.6g},{result.xmax:.6g}) "
                f"y=({result.ymin:.6g},{result.ymax:.6g}) "
                f"z=({result.zmin:.6g},{result.zmax:.6g})"
            )
        )
        lines.append(
            f"  AoA {result.aoa} {result.belt}: {result.point_count} points; "
            f"{bounds}; projection_distance={result.reference_projection_distance:.8g}; "
            f"status={result.status}"
        )
    lines.append("")
    lines.append(f"warnings: {len(warnings)}")
    for warning in warnings:
        lines.append(f"  WARNING: {warning}")
    SAMPLING_REPORT_TXT.write_text("\n".join(lines) + "\n")


def run(args: argparse.Namespace) -> int:
    global AOA_CASES, SELECTION_LOCK_PATH

    warnings: list[str] = []
    selection_lock = getattr(args, "selection_lock", None)
    if selection_lock is not None:
        lock_path = Path(selection_lock).expanduser().resolve()
        selection = load_submission_selection(lock_path)
        locked_surface_cases: dict[int, str] = {}
        for aoa in (10, 15, 20, 25, 30, 35):
            row = get_selected_case(selection, 4, "F2_D", aoa)
            case_name = str(row["surface_case_name"]).strip()
            if not case_name:
                raise RuntimeError(
                    f"Selection lock has no F2_D surface source for AoA {aoa}: {lock_path}"
                )
            locked_surface_cases[aoa] = case_name
        AOA_CASES = locked_surface_cases
        try:
            SELECTION_LOCK_PATH = str(lock_path.relative_to(REPO_ROOT))
        except ValueError:
            SELECTION_LOCK_PATH = str(lock_path)
    np, pd, pv = load_dependencies()
    selected_cases = selected_aoa_cases(args)
    effective_dry_run = args.dry_run or not args.write

    pressure_rows = parse_pressure_rows(pd)
    write_pressure_rows_csv(pressure_rows)
    surface_infos_by_case = inspect_surfaces(pv, selected_cases, warnings)
    write_surface_mapping_csv(surface_infos_by_case)
    validate_mapping_and_units(pressure_rows, surface_infos_by_case, warnings)

    if effective_dry_run and not args.write:
        zone_results = dry_run_zone_results(selected_cases, pressure_rows)
        write_zone_counts_csv(zone_results)
        write_sampling_report(
            selected_cases,
            pressure_rows,
            surface_infos_by_case,
            zone_results,
            warnings,
            mode="dry-run",
        )
        print("Dry run complete")
        print(f"pressure rows: {len(pressure_rows)}")
        print(f"AoA sections: {len(selected_cases)}")
        print(f"diagnostics: {relative_path(DIAGNOSTIC_DIR)}")
        return 0

    zone_results: list[ZoneResult] = []
    for aoa, case_name in selected_cases.items():
        zone_results.extend(
            sample_case_zones(
                np,
                pv,
                aoa,
                case_name,
                pressure_rows,
                surface_infos_by_case[case_name],
                warnings,
            )
        )
    write_zone_counts_csv(zone_results)

    empty_zones = sum(1 for result in zone_results if result.point_count == 0)
    empty_limit = EMPTY_ZONE_LIMIT_FRACTION * len(zone_results)
    if empty_zones > empty_limit and not args.allow_empty:
        write_sampling_report(
            selected_cases,
            pressure_rows,
            surface_infos_by_case,
            zone_results,
            warnings,
            mode="write-blocked-empty-zones",
        )
        print(
            f"Refusing to write {relative_path(OUTPUT_PATH)}: {empty_zones} empty zones "
            f"exceeds 10 percent of {len(zone_results)} zones. "
            "Rerun with --allow-empty only if this is expected."
        )
        return 1

    write_nominalgrid_cpcf(zone_results)
    aoa_count, pressure_row_count, zone_count, total_rows = validate_written_file(
        sorted(selected_cases)
    )
    write_sampling_report(
        selected_cases,
        pressure_rows,
        surface_infos_by_case,
        zone_results,
        warnings,
        mode="write",
    )

    print("Wrote nominalgrid_cpcf.dat")
    print(f"AoA sections: {aoa_count}")
    print(f"pressure rows: {pressure_row_count}")
    print(f"zones: {zone_count}")
    print(f"total data rows: {total_rows}")
    print(f"empty zones: {empty_zones}")
    print(f"warnings: {len(warnings)}")
    return 0


def main() -> None:
    args = parse_args()
    try:
        raise SystemExit(run(args))
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
