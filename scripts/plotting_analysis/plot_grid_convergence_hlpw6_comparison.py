#!/usr/bin/env python3
"""Create HLPW6-style grid convergence comparison plots."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT  # noqa: E402
from cmy_normalization import (  # noqa: E402
    correction_metadata,
    correct_cmy_columns,
    detect_likely_already_corrected,
)


WORKSHOP_ROOT = Path.home() / "VScode" / "HLPW6-TC1"
OUT_DIR = OUTPUTS_DIR / "grid_convergence"
PUBLIC_ROWS_CSV = OUT_DIR / "public_rans_gridconvergence_rows.csv"
FLOW360_ROWS_CSV = OUT_DIR / "flow360_gridconvergence_rows.csv"
AUDIT_CSV = OUT_DIR / "grid_convergence_curve_selection_audit.csv"
CURVE_VALIDATION_CSV = OUT_DIR / "grid_convergence_curve_validation.csv"
SUMMARY_MD = OUT_DIR / "grid_convergence_summary.md"

RUN_MATRIX = DATA_DIR / "processed" / "run_matrix.csv"
FORCE_SUMMARY = OUTPUTS_DIR / "lift_coefficients" / "all_available_force_summary.csv"
FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"

QUANTITIES = [("CL", "CL"), ("CD", "CD"), ("CMy", "CMy")]
ALL_AOAS = [10.0, 15.0, 20.0, 25.0, 30.0, 35.0]
WORKSHOP_AOAS = [10.0, 20.0, 30.0]
STORY_AOAS = [10.0, 25.0, 35.0]

FLOW360_FAMILIES = {
    "1": ("Flow360 Family 1 fixed HeldenMesh", "Family 1 / 3x", "#1f77b4", "o"),
    "2": ("Flow360 Family 2 adapted HeldenMesh", "Family 2 / 4x", "#ff7f0e", "s"),
    "3": ("Flow360 Family 3 Pointwise F1", "Family 3 / F1", "#2ca02c", "^"),
    "4": ("Flow360 Family 4 Pointwise F2", "Family 4 / F2", "#d62728", "D"),
}

FLOW360_ALLOWED_GRIDS = {
    "1": {"3a", "3b", "3c", "3d", "3e", "3f"},
    "2": {"4a", "4b", "4c", "4d", "4e", "4f"},
    "3": {"F1_A", "F1_B", "F1_C", "F1_D"},
    "4": {"F2_A", "F2_B", "F2_C", "F2_D"},
}

FLOW360_AOA35_BEST = {
    ("1", "3f", 35.0): "tc1_f1_3f_aoa35_10k",
    ("2", "4f", 35.0): "tc1_f2_4f_aoa35_10k",
    ("3", "F1_D", 35.0): "tc1_f3_F1_D_aoa35_20k",
    ("4", "F2_D", 35.0): "tc1_f4_F2_D_aoa35_20k",
}

FLOW360_EXTRA_PREFS = {
    ("3", "F1_B", 30.0): [
        "tc1_f3_F1_B_aoa30_clf05_10k",
        "tc1_f3_F1_B_aoa30_clf05",
        "tc1_f3_F1_B_aoa30",
    ],
    ("3", "F1_B", 35.0): [
        "tc1_f3_F1_B_aoa35_clf05_15k_from10k",
        "tc1_f3_F1_B_aoa35_clf05_10k",
        "tc1_f3_F1_B_aoa35_clf05",
        "tc1_f3_F1_B_aoa35",
    ],
    ("4", "F2_B", 30.0): [
        "tc1_f4_F2_B_aoa30_clf05_10k",
        "tc1_f4_F2_B_aoa30_clf05",
        "tc1_f4_F2_B_aoa30",
    ],
    ("4", "F2_B", 35.0): [
        "tc1_f4_F2_B_aoa35_clf05_10k",
        "tc1_f4_F2_B_aoa35_clf05",
        "tc1_f4_F2_B_aoa35",
    ],
}


@dataclass
class ParseResult:
    rows: list[dict[str, object]]
    audit: list[dict[str, object]]
    malformed: list[str]
    found_files: int = 0
    included_files: int = 0
    excluded_non_rans: int = 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workshop-root", type=Path, default=WORKSHOP_ROOT)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def rel_workshop(path: Path, workshop_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(workshop_root))
    except ValueError:
        return str(path)


def clean_float(text: object) -> float | None:
    try:
        value = float(str(text).replace(",", ""))
    except Exception:
        return None
    if not np.isfinite(value) or value <= -998:
        return None
    return value


def n_inv_cuberoot(n: float | None) -> float | None:
    if n is None or n <= 0:
        return None
    return n ** (-1.0 / 3.0)


def normalize_var(name: str) -> str:
    token = re.sub(r"[^a-z0-9]+", "", name.lower())
    if token in {"alpha", "aoa", "angleofattack"}:
        return "ALPHA"
    if token == "grid":
        return "GRID"
    if token == "n":
        return "N"
    if token == "cl":
        return "CL"
    if token == "cd":
        return "CD"
    if token in {"cm", "cmy"}:
        return "CMy"
    return name.strip()


def parse_variables(line: str) -> list[str]:
    quoted = re.findall(r'"([^"]+)"', line)
    if quoted:
        return [normalize_var(item) for item in quoted]
    parts = re.split(r"\s+", line.split("=", 1)[-1].strip())
    return [normalize_var(item.strip('"')) for item in parts if item.strip()]


def infer_alpha(text: str) -> float | None:
    patterns = [
        r"aoa\s*=?\s*([0-9]+(?:\.[0-9]+)?)",
        r"alpha\s*=?\s*([0-9]+(?:\.[0-9]+)?)",
        r"\b([0-9]+(?:\.[0-9]+)?)\s*(?:deg|\N{DEGREE SIGN})",
        r"=\s*([0-9]+(?:\.[0-9]+)?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def submission_id_from_file(path: Path) -> str | None:
    try:
        with path.open(errors="replace") as f:
            for raw in f:
                if raw.strip().upper().startswith("TITLE"):
                    match = re.search(r'"([^"\n]+)"', raw)
                    return match.group(1).strip() if match else raw.split("=", 1)[-1].strip()
    except OSError:
        return None
    return None


def submission_type(path: Path) -> str | None:
    match = re.search(r"_TC1_([RSH])_", str(path), flags=re.IGNORECASE)
    if match:
        return match.group(1).upper()
    title = submission_id_from_file(path) or ""
    match = re.search(r"_TC1_([RSH])_", title, flags=re.IGNORECASE)
    return match.group(1).upper() if match else None


def participant_dataset(path: Path, workshop_root: Path) -> tuple[str, str]:
    parts = path.resolve().relative_to(workshop_root).parts
    participant = parts[0] if parts else ""
    dataset = next((part for part in parts if re.search(r"_TC1_[RSH]_", part)), "")
    if not dataset:
        title = submission_id_from_file(path) or ""
        dataset = (
            title if re.search(r"_TC1_[RSH]_", title) else (parts[1] if len(parts) > 2 else "")
        )
    return participant, dataset


def is_rans_path(path: Path) -> bool:
    return submission_type(path) == "R"


def choose_public_files(workshop_root: Path) -> tuple[list[Path], list[Path], list[Path]]:
    all_files = sorted(workshop_root.rglob("gridconvergence_FM.dat")) + sorted(
        workshop_root.rglob("FM.dat")
    )
    by_dir: dict[Path, dict[str, Path]] = defaultdict(dict)
    for path in all_files:
        by_dir[path.parent][path.name] = path
    selected: list[Path] = []
    excluded_non_rans: list[Path] = []
    for folder, files in sorted(by_dir.items()):
        candidates = [
            path for name in ("gridconvergence_FM.dat", "FM.dat") if (path := files.get(name))
        ]
        if not candidates:
            continue
        candidate = candidates[0]
        if "004_FlexCompute_Flow360" in str(candidate):
            continue
        submission_types = {kind for path in candidates if (kind := submission_type(path))}
        if "R" in submission_types:
            selected.extend(candidates)
        elif submission_types.intersection({"S", "H"}):
            excluded_non_rans.extend(candidates)
    return all_files, selected, excluded_non_rans


def parse_hlpw_dat(path: Path, workshop_root: Path) -> tuple[list[dict[str, object]], list[str]]:
    participant, dataset = participant_dataset(path, workshop_root)
    source_type = "gridconvergence_FM" if path.name == "gridconvergence_FM.dat" else "FM"
    title = ""
    variables: list[str] = []
    zone = ""
    zone_alpha: float | None = None
    pending_section_alpha: float | None = None
    zone_alpha_note = ""
    rows: list[dict[str, object]] = []
    malformed: list[str] = []
    with path.open(errors="replace") as f:
        for line_no, raw in enumerate(f, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                section_match = re.search(
                    r"\bsection\b.*?\b(?:aoa|alpha)\b\s*=?\s*([+-]?[0-9]+(?:\.[0-9]+)?)",
                    stripped,
                    flags=re.IGNORECASE,
                )
                if section_match:
                    pending_section_alpha = float(section_match.group(1))
                continue
            if stripped.upper().startswith("TITLE"):
                match = re.search(r'"([^"]+)"', stripped)
                title = match.group(1) if match else stripped.split("=", 1)[-1].strip()
                continue
            if stripped.upper().startswith("VARIABLES"):
                variables = parse_variables(stripped)
                continue
            if stripped.upper().startswith("ZONE"):
                match = re.search(r'T\s*=\s*"([^"]+)"', stripped, flags=re.IGNORECASE)
                zone = match.group(1) if match else stripped
                reported_zone_alpha = infer_alpha(zone)
                zone_alpha_note = ""
                if pending_section_alpha is not None:
                    zone_alpha = pending_section_alpha
                    if reported_zone_alpha is not None and not np.isclose(
                        reported_zone_alpha, pending_section_alpha
                    ):
                        zone_alpha_note = (
                            f"used preceding section AoA {pending_section_alpha:g}; "
                            f"ZONE text reports AoA {reported_zone_alpha:g}"
                        )
                        malformed.append(f"{path}:{line_no}: {zone_alpha_note}")
                else:
                    zone_alpha = reported_zone_alpha
                pending_section_alpha = None
                continue
            if not variables:
                continue
            data_part, _, comment = raw.partition("#")
            tokens = data_part.strip().split()
            if len(tokens) < min(5, len(variables)):
                continue
            values: dict[str, float | None] = {}
            for var, token in zip(variables, tokens):
                values[var] = clean_float(token)
            alpha = values.get("ALPHA") if "ALPHA" in values else zone_alpha
            n = values.get("N")
            cl = values.get("CL")
            cd = values.get("CD")
            cmy = values.get("CMy")
            if alpha is None or n is None or cl is None or cd is None or cmy is None:
                malformed.append(f"{path}:{line_no}: skipped row with missing alpha/N/CL/CD/CMy")
                continue
            rows.append(
                {
                    "participant": participant,
                    "dataset": dataset,
                    "source_file_type": source_type,
                    "title": title,
                    "zone": zone,
                    "path": str(path),
                    "alpha": alpha,
                    "N": n,
                    "N_inv_cuberoot": n_inv_cuberoot(n),
                    "CL": cl,
                    "CD": cd,
                    "CMy": cmy,
                    "is_nominal": bool(
                        re.search(r"nominal", zone + " " + comment, flags=re.IGNORECASE)
                    ),
                    "grid_label_guess": comment.strip() or zone,
                    "notes": zone_alpha_note,
                }
            )
    return rows, malformed


def parse_public(workshop_root: Path) -> ParseResult:
    all_files, candidate_files, excluded_non_rans = choose_public_files(workshop_root)
    rows: list[dict[str, object]] = []
    audit: list[dict[str, object]] = []
    malformed: list[str] = []
    selected_count = 0
    by_dir: dict[Path, list[Path]] = defaultdict(list)
    for path in candidate_files:
        by_dir[path.parent].append(path)

    for paths in by_dir.values():
        ordered = sorted(paths, key=lambda path: 0 if path.name == "gridconvergence_FM.dat" else 1)
        parsed_by_path: list[tuple[Path, list[dict[str, object]], list[str]]] = []
        for path in ordered:
            parsed, bad = parse_hlpw_dat(path, workshop_root)
            parsed_by_path.append((path, parsed, bad))

        selected = next(
            ((path, parsed, bad) for path, parsed, bad in parsed_by_path if parsed), None
        )
        if selected is not None:
            selected_path, selected_rows, selected_bad = selected
            rows.extend(selected_rows)
            malformed.extend(selected_bad[:20])
            selected_count += 1
        else:
            selected_path, selected_rows, selected_bad = ordered[0], [], parsed_by_path[0][2]
            malformed.extend(selected_bad[:20])

        for path, parsed, bad in parsed_by_path:
            participant, dataset = participant_dataset(path, workshop_root)
            is_selected = path == selected_path and bool(selected_rows)
            fallback = selected_path.name == "FM.dat" and path == selected_path and len(ordered) > 1
            audit.append(
                audit_row(
                    plot_name="parsed_public",
                    included=is_selected,
                    participant=participant,
                    dataset=dataset,
                    source_file=path,
                    source_file_type=(
                        "gridconvergence_FM" if path.name == "gridconvergence_FM.dat" else "FM"
                    ),
                    zone="all",
                    alpha_values=sorted({r["alpha"] for r in parsed}),
                    n_values=sorted({r["N"] for r in parsed}),
                    method_filter_status="PASS_TC1_R",
                    reason_included=(
                        f"selected public TC1_R file; rows={len(parsed)}"
                        + (
                            "; fallback because gridconvergence_FM.dat had no usable rows"
                            if fallback
                            else ""
                        )
                        if is_selected
                        else ""
                    ),
                    reason_excluded=(
                        (
                            "no usable coefficient rows"
                            if not parsed
                            else f"duplicate alternative to selected {selected_path.name}"
                        )
                        if not is_selected
                        else ""
                    ),
                    notes=f"malformed/skipped rows={len(bad)}",
                )
            )
    return ParseResult(
        rows, audit, malformed, len(all_files), selected_count, len(excluded_non_rans)
    )


def audit_row(
    plot_name: str,
    included: bool,
    participant: str,
    dataset: str,
    source_file: Path | str,
    source_file_type: str,
    zone: str,
    alpha_values: Iterable[object],
    n_values: Iterable[object],
    method_filter_status: str,
    reason_included: str = "",
    reason_excluded: str = "",
    notes: str = "",
) -> dict[str, object]:
    return {
        "plot_name": plot_name,
        "included": included,
        "participant": participant,
        "dataset": dataset,
        "source_file": str(source_file),
        "source_file_type": source_file_type,
        "zone": zone,
        "alpha_values_available": ";".join(f"{float(v):g}" for v in alpha_values if v is not None),
        "n_values_available": ";".join(f"{float(v):g}" for v in n_values if v is not None),
        "method_filter_status": method_filter_status,
        "reason_included": reason_included,
        "reason_excluded": reason_excluded,
        "notes": notes,
    }


def load_flow360_rows() -> tuple[list[dict[str, object]], list[str]]:
    run_matrix = pd.read_csv(RUN_MATRIX)
    force_summary = pd.read_csv(FORCE_SUMMARY)
    if not detect_likely_already_corrected(force_summary):
        force_summary = correct_cmy_columns(
            force_summary,
            source_is_raw=False,
            add_metadata=False,
        )
    force_by_case = {str(row.case_name): row for row in force_summary.itertuples(index=False)}
    warnings: list[str] = []
    rows: list[dict[str, object]] = []
    for row in run_matrix.itertuples(index=False):
        family = str(row.family)
        grid_id = str(row.grid_id)
        aoa = float(row.aoa_deg)
        if grid_id not in FLOW360_ALLOWED_GRIDS.get(family, set()):
            continue
        node_count = clean_float(row.node_count)
        if node_count is None:
            warnings.append(f"{row.case_name}: missing node_count in run_matrix")
            continue
        candidates = []
        pref = FLOW360_AOA35_BEST.get((family, grid_id, aoa))
        if pref:
            candidates.append(pref)
        candidates.extend(FLOW360_EXTRA_PREFS.get((family, grid_id, aoa), []))
        candidates.append(str(row.case_name))
        selected = None
        selected_case_name = ""
        selected_csv_path = ""
        selected_values: tuple[float, float, float] | None = None
        for case_name in candidates:
            if case_name in force_by_case:
                selected = force_by_case[case_name]
                selected_case_name = str(selected.case_name)
                selected_csv_path = str(selected.csv_path)
                selected_values = (
                    float(selected.CL_final),
                    float(selected.CD_final),
                    float(selected.CMy_final),
                )
                break
            csv_path = FORCE_DIR / f"{case_name}_total_forces.csv"
            if csv_path.exists():
                df = correct_cmy_columns(
                    pd.read_csv(csv_path),
                    source_is_raw=True,
                    add_metadata=False,
                )
                try:
                    selected_values = (
                        float(pd.to_numeric(df["CL"], errors="coerce").dropna().iloc[-1]),
                        float(pd.to_numeric(df["CD"], errors="coerce").dropna().iloc[-1]),
                        float(pd.to_numeric(df["CMy"], errors="coerce").dropna().iloc[-1]),
                    )
                except Exception as exc:
                    warnings.append(
                        f"{case_name}: failed to read final CL/CD/CMy from {csv_path}: {exc}"
                    )
                    continue
                selected_case_name = case_name
                selected_csv_path = str(csv_path)
                break
        if selected_values is None:
            warnings.append(f"{row.case_name}: no local force summary for candidates {candidates}")
            continue
        cl, cd, cmy = selected_values
        rows.append(
            {
                "family_label": FLOW360_FAMILIES.get(
                    family, (f"Flow360 Family {family}", "", "", "")
                )[0],
                "family": family,
                "grid_label": grid_id,
                "case_name": selected_case_name,
                "alpha": aoa,
                "N": node_count,
                "N_inv_cuberoot": n_inv_cuberoot(node_count),
                "CL": cl,
                "CD": cd,
                "CMy": cmy,
                "source_csv": selected_csv_path,
                "source_note": (
                    "best_available_preferred"
                    if selected_case_name != str(row.case_name)
                    else "run_matrix_original"
                ),
            }
        )
    return rows, warnings


def participant_code(participant: str) -> str:
    return participant.replace("_", " ")


def external_curve_key(row: pd.Series) -> tuple[str, str, str]:
    return str(row["participant"]), str(row["dataset"]), str(row["zone"])


def participant_color_map(public_df: pd.DataFrame) -> dict[str, tuple[float, float, float, float]]:
    participants = (
        sorted(str(item) for item in public_df["participant"].dropna().unique())
        if not public_df.empty
        else []
    )
    cmap = plt.get_cmap("tab20")
    return {participant: cmap(idx % cmap.N) for idx, participant in enumerate(participants)}


def prepare_grid_curve(group: pd.DataFrame) -> tuple[pd.DataFrame, str, str]:
    """Return one unambiguous multi-grid curve or an explicit exclusion status."""
    required = ["N", "N_inv_cuberoot", "CL", "CD", "CMy"]
    prepared = group.dropna(subset=required).copy()
    prepared = prepared.drop_duplicates(subset=["N", "CL", "CD", "CMy"])
    conflicting_n: list[float] = []
    for n_value, n_group in prepared.groupby("N", dropna=False):
        if len(n_group[["CL", "CD", "CMy"]].drop_duplicates()) > 1:
            conflicting_n.append(float(n_value))
    if conflicting_n:
        values = ";".join(f"{value:g}" for value in sorted(conflicting_n))
        return (
            prepared.iloc[0:0],
            "FAIL_CONFLICTING_DUPLICATE_N",
            f"conflicting coefficient rows at N={values}",
        )
    prepared = prepared.drop_duplicates(subset=["N"], keep="first")
    distinct_n = prepared["N"].nunique()
    if distinct_n < 2:
        return prepared.iloc[0:0], "EXCLUDE_SINGLE_GRID", "fewer than two distinct N values"
    return prepared.sort_values("N_inv_cuberoot"), "PLOT", f"{distinct_n} distinct N values"


def public_grid_curve_groups(public_df: pd.DataFrame):
    if public_df.empty:
        return
    keys = ["participant", "dataset", "alpha"]
    for (participant, dataset, alpha), group in public_df.groupby(keys, dropna=False):
        prepared, status, note = prepare_grid_curve(group)
        if status.startswith("FAIL"):
            raise ValueError(f"{participant}/{dataset}/AoA {alpha:g}: {note}")
        if status != "PLOT":
            continue
        yield str(participant), str(dataset), float(alpha), prepared


def plottable_public_participants(public_df: pd.DataFrame) -> list[str]:
    return sorted({participant for participant, _, _, _ in public_grid_curve_groups(public_df)})


def grid_curve_validation_rows(
    public_df: pd.DataFrame, flow_df: pd.DataFrame
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for (participant, dataset, alpha), group in public_df.groupby(
        ["participant", "dataset", "alpha"], dropna=False
    ):
        _, status, note = prepare_grid_curve(group)
        rows.append(
            {
                "source_kind": "public_TC1_R",
                "participant": participant,
                "dataset_or_family": dataset,
                "alpha": alpha,
                "status": status,
                "row_count": len(group),
                "distinct_n": group["N"].nunique(),
                "n_values": ";".join(
                    f"{value:g}" for value in sorted(group["N"].dropna().unique())
                ),
                "zones_or_grids": " | ".join(sorted(set(group["zone"].dropna().astype(str)))),
                "source_files": " | ".join(sorted(set(group["path"].dropna().astype(str)))),
                "notes": note,
            }
        )
    for (family, alpha), group in flow_df.groupby(["family", "alpha"], dropna=False):
        _, status, note = prepare_grid_curve(group)
        if status == "EXCLUDE_SINGLE_GRID":
            status = "FAIL_FLOW360_SINGLE_GRID"
        rows.append(
            {
                "source_kind": "Flow360_local",
                "participant": "004_FlexCompute_Flow360",
                "dataset_or_family": f"Family {family}",
                "alpha": alpha,
                "status": status,
                "row_count": len(group),
                "distinct_n": group["N"].nunique(),
                "n_values": ";".join(
                    f"{value:g}" for value in sorted(group["N"].dropna().unique())
                ),
                "zones_or_grids": " | ".join(sorted(set(group["grid_label"].dropna().astype(str)))),
                "source_files": " | ".join(sorted(set(group["source_csv"].dropna().astype(str)))),
                "notes": note,
            }
        )
    return rows


def plot_external_group(
    ax: plt.Axes,
    group: pd.DataFrame,
    quantity: str,
    color,
    label: str | None = None,
    prominent: bool = False,
) -> None:
    group = group.sort_values("N_inv_cuberoot")
    if group.empty:
        return
    nominal = bool(group.get("is_nominal", pd.Series(dtype=bool)).any())
    ax.plot(
        group["N_inv_cuberoot"],
        group[quantity],
        color=color,
        alpha=0.65 if prominent or nominal else 0.50,
        linewidth=0.85 if prominent or nominal else 0.60,
        marker="o",
        markersize=2.3 if prominent or nominal else 1.8,
        label=label,
        zorder=2 if prominent or nominal else 1,
    )


def plot_flow360_group(
    ax: plt.Axes, group: pd.DataFrame, quantity: str, family: str, label: str | None = None
) -> None:
    group = group.sort_values("N_inv_cuberoot")
    if group.empty:
        return
    family_label, _, color, marker = FLOW360_FAMILIES.get(
        family, (f"Flow360 Family {family}", "", "black", "o")
    )
    ax.plot(
        group["N_inv_cuberoot"],
        group[quantity],
        color=color,
        linewidth=3.0,
        marker=marker,
        markersize=6.0,
        label=label or family_label,
        zorder=5,
    )


def add_all_solution_curves(
    ax: plt.Axes,
    public_aoa: pd.DataFrame,
    flow_aoa: pd.DataFrame,
    quantity: str,
    color_by_participant: dict[str, tuple[float, float, float, float]],
    label_curves: bool = False,
) -> None:
    if not public_aoa.empty:
        for participant, dataset, _alpha, group in public_grid_curve_groups(public_aoa):
            color = color_by_participant.get(participant, (0.4, 0.4, 0.4, 1.0))
            label = None
            if label_curves:
                label = f"{participant_code(participant)} / {dataset}"
            plot_external_group(ax, group, quantity, color, label=label)
    for family in sorted(FLOW360_FAMILIES):
        group = flow_aoa[flow_aoa["family"].astype(str).eq(family)]
        if group.empty:
            continue
        label = FLOW360_FAMILIES[family][0] if label_curves else None
        plot_flow360_group(ax, group, quantity, family, label=label)


def all_solution_legend_handles(public_df: pd.DataFrame) -> list[Line2D]:
    colors = participant_color_map(public_df)
    handles = [
        Line2D(
            [0],
            [0],
            color=colors[participant],
            marker="o",
            linewidth=0.85,
            markersize=3.2,
            alpha=0.65,
            label=participant_code(participant),
        )
        for participant in plottable_public_participants(public_df)
    ]
    handles.extend(
        Line2D([0], [0], color=color, marker=marker, linewidth=3.0, label=label)
        for _, (label, _, color, marker) in FLOW360_FAMILIES.items()
    )
    return handles


def plot_all_solution_individuals(
    public_df: pd.DataFrame, flow_df: pd.DataFrame, out_dir: Path
) -> list[Path]:
    outputs: list[Path] = []
    colors = participant_color_map(public_df)
    for quantity, ylabel in QUANTITIES:
        quantity_dir = out_dir / "all_solutions_by_quantity" / quantity
        individual_dir = quantity_dir / "individual"
        individual_dir.mkdir(parents=True, exist_ok=True)
        for aoa in ALL_AOAS:
            public_aoa = (
                public_df[np.isclose(public_df["alpha"], aoa)]
                if not public_df.empty
                else pd.DataFrame()
            )
            flow_aoa = (
                flow_df[np.isclose(flow_df["alpha"], aoa)] if not flow_df.empty else pd.DataFrame()
            )
            fig, ax = plt.subplots(figsize=(10.5, 7.0))
            fig.patch.set_facecolor("white")
            ax.set_facecolor("white")
            add_all_solution_curves(ax, public_aoa, flow_aoa, quantity, colors, label_curves=False)
            ax.set_title(f"{ylabel} grid convergence at AoA {aoa:g} deg", fontsize=15)
            ax.set_xlabel(r"$N^{-1/3}$", fontsize=12)
            ax.set_ylabel(ylabel, fontsize=12)
            ax.grid(True, alpha=0.28)
            ax.legend(
                handles=all_solution_legend_handles(public_aoa),
                loc="center left",
                bbox_to_anchor=(1.01, 0.5),
                fontsize=8,
                frameon=True,
            )
            fig.tight_layout(rect=(0.03, 0.03, 0.78, 0.96))
            png = individual_dir / f"{quantity.lower()}_grid_convergence_aoa{int(aoa):02d}.png"
            pdf = individual_dir / f"{quantity.lower()}_grid_convergence_aoa{int(aoa):02d}.pdf"
            fig.savefig(png, dpi=250, facecolor="white")
            fig.savefig(pdf, facecolor="white")
            plt.close(fig)
            outputs.extend([png, pdf])
    return outputs


def plot_all_solution_quantity_sheets(
    public_df: pd.DataFrame, flow_df: pd.DataFrame, out_dir: Path
) -> list[Path]:
    outputs: list[Path] = []
    colors = participant_color_map(public_df)
    for quantity, ylabel in QUANTITIES:
        quantity_dir = out_dir / "all_solutions_by_quantity" / quantity
        quantity_dir.mkdir(parents=True, exist_ok=True)
        fig, axes = plt.subplots(2, 3, figsize=(17, 9.5), sharex=False)
        fig.patch.set_facecolor("white")
        for ax, aoa in zip(axes.ravel(), ALL_AOAS):
            ax.set_facecolor("white")
            public_aoa = (
                public_df[np.isclose(public_df["alpha"], aoa)]
                if not public_df.empty
                else pd.DataFrame()
            )
            flow_aoa = (
                flow_df[np.isclose(flow_df["alpha"], aoa)] if not flow_df.empty else pd.DataFrame()
            )
            add_all_solution_curves(ax, public_aoa, flow_aoa, quantity, colors, label_curves=False)
            ax.set_title(f"AoA {aoa:g} deg", fontsize=13)
            ax.set_xlabel(r"$N^{-1/3}$", fontsize=11)
            ax.set_ylabel(ylabel, fontsize=11)
            ax.grid(True, alpha=0.26)
            ax.tick_params(labelsize=9)
        fig.suptitle(
            f"{ylabel} grid convergence across AoA: all available TC1_R solutions",
            fontsize=18,
            y=0.985,
        )
        fig.text(
            0.5,
            0.945,
            "Public TC1_R datasets with at least two grid sizes shown by participant color; Flow360 families highlighted.",
            ha="center",
            va="center",
            fontsize=11,
            color="0.30",
        )
        fig.legend(
            handles=all_solution_legend_handles(public_df),
            loc="center right",
            bbox_to_anchor=(0.997, 0.5),
            fontsize=8.5,
            frameon=True,
        )
        fig.tight_layout(rect=(0.04, 0.04, 0.82, 0.92), w_pad=2.0, h_pad=2.0)
        png = quantity_dir / f"{quantity.lower()}_grid_convergence_all_aoa.png"
        pdf = quantity_dir / f"{quantity.lower()}_grid_convergence_all_aoa.pdf"
        fig.savefig(png, dpi=250, facecolor="white")
        fig.savefig(pdf, facecolor="white")
        plt.close(fig)
        outputs.extend([png, pdf])
    return outputs


def plot_grid(
    public_df: pd.DataFrame,
    flow_df: pd.DataFrame,
    aoas: list[float],
    include_public: bool,
    out_base: Path,
    title: str,
    audit: list[dict[str, object]],
    thin_public: bool = False,
) -> list[Path]:
    fig, axes = plt.subplots(3, 3, figsize=(17, 11), sharex=False)
    fig.patch.set_facecolor("white")
    public_colors = participant_color_map(public_df)
    selected_public_df = (
        public_df[public_df["alpha"].isin(aoas)]
        if include_public and not public_df.empty
        else pd.DataFrame()
    )
    for col, aoa in enumerate(aoas):
        ext_aoa = (
            public_df[np.isclose(public_df["alpha"], aoa)]
            if include_public and not public_df.empty
            else pd.DataFrame()
        )
        flow_aoa = flow_df[np.isclose(flow_df["alpha"], aoa)]
        for row_idx, (quantity, ylabel) in enumerate(QUANTITIES):
            ax = axes[row_idx, col]
            ax.set_facecolor("white")
            if include_public and not ext_aoa.empty:
                for participant, _dataset, _alpha, group in public_grid_curve_groups(ext_aoa):
                    nominal = bool(group["is_nominal"].any())
                    if thin_public:
                        public_alpha = 0.65 if nominal else 0.50
                        public_linewidth = 0.85 if nominal else 0.60
                        public_markersize = 2.3 if nominal else 1.8
                    else:
                        public_alpha = 0.62 if nominal else 0.48
                        public_linewidth = 1.15 if nominal else 0.85
                        public_markersize = 2.8 if nominal else 2.3
                    ax.plot(
                        group["N_inv_cuberoot"],
                        group[quantity],
                        color=public_colors.get(participant, (0.4, 0.4, 0.4, 1.0)),
                        alpha=public_alpha,
                        linewidth=public_linewidth,
                        marker="o",
                        markersize=public_markersize,
                        zorder=1,
                    )
            for family, (label, short_label, color, marker) in FLOW360_FAMILIES.items():
                group = flow_aoa[flow_aoa["family"].astype(str).eq(family)].sort_values(
                    "N_inv_cuberoot"
                )
                if group.empty:
                    continue
                ax.plot(
                    group["N_inv_cuberoot"],
                    group[quantity],
                    color=color,
                    linewidth=2.4,
                    marker=marker,
                    markersize=5.2,
                    label=label,
                    zorder=4,
                )
            ax.grid(True, alpha=0.25)
            if row_idx == 0:
                ax.set_title(f"AoA {aoa:g} deg", fontsize=13)
            if col == 0:
                ax.set_ylabel(ylabel, fontsize=12)
            if row_idx == 2:
                ax.set_xlabel(r"$N^{-1/3}$", fontsize=12)
            ax.tick_params(labelsize=9)
    handles = (
        [
            Line2D(
                [0],
                [0],
                color=color,
                marker="o",
                linewidth=0.85 if thin_public else 1.1,
                markersize=3.2 if thin_public else 4.0,
                alpha=0.65 if thin_public else 0.68,
                label=participant_code(participant),
            )
            for participant in plottable_public_participants(selected_public_df)
            for color in [public_colors[participant]]
        ]
        if include_public
        else []
    )
    handles.extend(
        Line2D([0], [0], color=color, marker=marker, linewidth=2.8, label=label)
        for _, (label, _, color, marker) in FLOW360_FAMILIES.items()
    )
    fig.suptitle(title, fontsize=18, y=0.985)
    note = (
        "Public TC1_R datasets require at least two grid sizes; participant IDs are shown in the legend."
        if include_public
        else "Flow360 only; node counts from run_matrix.csv and coefficients from local best-available force histories."
    )
    fig.text(0.5, 0.948, note, ha="center", va="center", fontsize=11, color="0.28")
    fig.legend(
        handles=handles,
        loc="center right",
        bbox_to_anchor=(0.995, 0.52),
        fontsize=8.3,
        frameon=True,
        ncol=1,
    )
    fig.tight_layout(rect=(0.035, 0.04, 0.80, 0.93), w_pad=2.0, h_pad=1.8)
    png = out_base.with_suffix(".png")
    pdf = out_base.with_suffix(".pdf")
    fig.savefig(png, dpi=250, facecolor="white")
    fig.savefig(pdf, facecolor="white")
    plt.close(fig)
    plot_name = out_base.name
    for participant, group in (
        selected_public_df.groupby("participant")
        if include_public and not selected_public_df.empty
        else []
    ):
        participant_is_plotted = participant in plottable_public_participants(selected_public_df)
        audit.append(
            audit_row(
                plot_name=plot_name,
                included=participant_is_plotted,
                participant=str(participant),
                dataset="multiple",
                source_file="public parsed rows",
                source_file_type="mixed",
                zone="multiple",
                alpha_values=sorted(set(group["alpha"]).intersection(set(aoas))),
                n_values=sorted(set(group["N"])),
                method_filter_status="PASS_TC1_R",
                reason_included=(
                    "shown as participant-colored public RANS curve(s)"
                    if participant_is_plotted
                    else ""
                ),
                reason_excluded=(
                    "no selected AoA has at least two distinct N values"
                    if not participant_is_plotted
                    else ""
                ),
            )
        )
    for family, group in flow_df.groupby("family"):
        audit.append(
            audit_row(
                plot_name=plot_name,
                included=True,
                participant="004_FlexCompute_Flow360",
                dataset="local_best_available",
                source_file="outputs/lift_coefficients/all_available_force_summary.csv",
                source_file_type="local_force_csv",
                zone=FLOW360_FAMILIES.get(str(family), (str(family), "", "", ""))[0],
                alpha_values=sorted(set(group["alpha"]).intersection(set(aoas))),
                n_values=sorted(set(group["N"])),
                method_filter_status="LOCAL_FLOW360",
                reason_included="highlighted Flow360 family curve",
            )
        )
    return [png, pdf]


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_summary(
    parse: ParseResult,
    flow_rows: list[dict[str, object]],
    flow_warnings: list[str],
    validation_rows: list[dict[str, object]],
    outputs: list[Path],
) -> None:
    plotted_public = [
        row
        for row in validation_rows
        if row["source_kind"] == "public_TC1_R" and row["status"] == "PLOT"
    ]
    excluded_single_grid = [
        row
        for row in validation_rows
        if row["source_kind"] == "public_TC1_R" and row["status"] == "EXCLUDE_SINGLE_GRID"
    ]
    participants = sorted({str(row["participant"]) for row in plotted_public})
    lines = [
        "# Grid Convergence Comparison Summary",
        "",
        f"Public FM/gridconvergence files found: {parse.found_files}",
        f"RANS files included: {parse.included_files}",
        f"SRS/HRLES files excluded: {parse.excluded_non_rans}",
        f"Valid public dataset/AoA grid curves: {len(plotted_public)}",
        f"Single-grid public dataset/AoA points excluded: {len(excluded_single_grid)}",
        "",
        "## External Participants Included",
        "",
    ]
    lines.extend(f"- {participant}" for participant in participants)
    lines.extend(["", "## Single-Grid Data Excluded From Curves", ""])
    excluded_datasets = sorted(
        {(str(row["participant"]), str(row["dataset_or_family"])) for row in excluded_single_grid}
    )
    lines.extend(
        f"- {participant} / {dataset}: only one distinct grid size at the available AoA values"
        for participant, dataset in excluded_datasets
    )
    lines.extend(["", "## Flow360 Families Included", ""])
    lines.extend(f"- {label}" for label, _, _, _ in FLOW360_FAMILIES.values())
    lines.extend(["", "## Missing / Ambiguous Data Warnings", ""])
    warnings = list(parse.malformed[:30]) + flow_warnings
    lines.extend(f"- {warning}" for warning in warnings) if warnings else lines.append("- None")
    lines.extend(["", "## Output Plots", ""])
    lines.extend(f"- `{rel(path)}`" for path in outputs)
    lines.extend(
        [
            "",
            "## Recommendation",
            "",
            "- Use `grid_convergence_flow360_only_aoa10_25_35.png` for the cleanest Flow360 story slide.",
            "- Use `grid_convergence_story_aoa10_25_35.png` when you want public RANS context plus the AoA 35 branch-sensitivity story.",
            "- Use `grid_convergence_workshop_style_aoa10_20_30.png` as the workshop-style comparison overview.",
            "- Use `all_solutions_by_quantity/<quantity>/individual/` for one-AoA, one-quantity public-plus-Flow360 plots.",
            "- Use `all_solutions_by_quantity/<quantity>/<quantity>_grid_convergence_all_aoa.png` for six-AoA contact sheets by CL/CD/CMy.",
            "",
        ]
    )
    SUMMARY_MD.write_text("\n".join(lines))


def main() -> int:
    args = parse_args()
    global OUT_DIR, PUBLIC_ROWS_CSV, FLOW360_ROWS_CSV, AUDIT_CSV, CURVE_VALIDATION_CSV, SUMMARY_MD
    OUT_DIR = args.out_dir if args.out_dir.is_absolute() else REPO_ROOT / args.out_dir
    PUBLIC_ROWS_CSV = OUT_DIR / "public_rans_gridconvergence_rows.csv"
    FLOW360_ROWS_CSV = OUT_DIR / "flow360_gridconvergence_rows.csv"
    AUDIT_CSV = OUT_DIR / "grid_convergence_curve_selection_audit.csv"
    CURVE_VALIDATION_CSV = OUT_DIR / "grid_convergence_curve_validation.csv"
    SUMMARY_MD = OUT_DIR / "grid_convergence_summary.md"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    parse = parse_public(args.workshop_root)
    flow_rows, flow_warnings = load_flow360_rows()
    for row in flow_rows:
        row.update(correction_metadata())
    public_df = pd.DataFrame(parse.rows)
    flow_df = pd.DataFrame(flow_rows)
    validation_rows = grid_curve_validation_rows(public_df, flow_df)
    validation_failures = [row for row in validation_rows if str(row["status"]).startswith("FAIL")]
    if validation_failures:
        details = "; ".join(
            f"{row['participant']}/{row['dataset_or_family']}/AoA {row['alpha']}: {row['notes']}"
            for row in validation_failures
        )
        raise RuntimeError(f"Grid-curve validation failed: {details}")

    write_csv(PUBLIC_ROWS_CSV, parse.rows)
    write_csv(FLOW360_ROWS_CSV, flow_rows)
    write_csv(CURVE_VALIDATION_CSV, validation_rows)

    audit = list(parse.audit)
    outputs: list[Path] = []
    outputs.extend(
        plot_grid(
            public_df,
            flow_df,
            WORKSHOP_AOAS,
            include_public=True,
            out_base=OUT_DIR / "grid_convergence_workshop_style_aoa10_20_30",
            title="Grid convergence: Flow360 vs HLPW6-TC1 RANS submissions",
            audit=audit,
            thin_public=True,
        )
    )
    outputs.extend(
        plot_grid(
            public_df,
            flow_df,
            STORY_AOAS,
            include_public=True,
            out_base=OUT_DIR / "grid_convergence_story_aoa10_25_35",
            title="Grid convergence story: low AoA, high lift, AoA 35 branch sensitivity",
            audit=audit,
        )
    )
    outputs.extend(
        plot_grid(
            public_df,
            flow_df,
            STORY_AOAS,
            include_public=False,
            out_base=OUT_DIR / "grid_convergence_flow360_only_aoa10_25_35",
            title="Flow360 grid convergence: AoA 10, 25, and 35",
            audit=audit,
        )
    )
    outputs.extend(plot_all_solution_individuals(public_df, flow_df, OUT_DIR))
    outputs.extend(plot_all_solution_quantity_sheets(public_df, flow_df, OUT_DIR))
    write_csv(AUDIT_CSV, audit)
    write_summary(parse, flow_rows, flow_warnings, validation_rows, outputs)

    print("output plot paths:")
    for path in outputs:
        print(f"  {path}")
    print(f"public rows CSV: {PUBLIC_ROWS_CSV}")
    print(f"Flow360 rows CSV: {FLOW360_ROWS_CSV}")
    print(f"curve validation CSV: {CURVE_VALIDATION_CSV}")
    print(f"audit CSV: {AUDIT_CSV}")
    print(f"summary path: {SUMMARY_MD}")
    if parse.malformed or flow_warnings:
        print("warnings:")
        for warning in parse.malformed[:10] + flow_warnings[:10]:
            print(f"  {warning}")
    else:
        print("warnings: none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
