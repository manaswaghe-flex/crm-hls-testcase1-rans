#!/usr/bin/env python3
"""Prepare and validate the authoritative HLPW6 TC1 selection re-lock.

This script performs local post-processing only. It never contacts Flow360 and
never modifies downloaded force or residual histories.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from cmy_normalization import CMY_CORRECTION_FACTOR  # noqa: E402
from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT  # noqa: E402
from submission_selection import validate_submission_selection  # noqa: E402


PUBLIC_COMMIT = "566d364dc6d59091125c83ab20c58ded6f0c3a5b"
AOAS = (10, 15, 20, 25, 30, 35)
POINTWISE_GRIDS = {
    3: ("F1_A", "F1_B", "F1_C", "F1_D"),
    4: ("F2_A", "F2_B", "F2_C", "F2_D"),
}
PACKAGE = OUTPUTS_DIR / "submission_validation"
RELOCK_DIR = PACKAGE / "relock"
LOCK_PATH = DATA_DIR / "processed" / "final_submission_case_selection.csv"
METADATA_PATH = DATA_DIR / "processed" / "final_submission_case_selection_metadata.json"
PACKAGE_LOCK_PATH = PACKAGE / "final_submission_case_selection.csv"
PACKAGE_METADATA_PATH = PACKAGE / "final_submission_case_selection_metadata.json"
REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
RUN_MATRIX_PATH = DATA_DIR / "processed" / "run_matrix.csv"
FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
RESIDUAL_DIR = OUTPUTS_DIR / "convergence" / "csv" / "residuals"
LATEST_DIR = OUTPUTS_DIR / "convergence" / "icc" / "manager_recheck_all_cases_20260724"
LATEST_SELECTION_PATH = LATEST_DIR / "latest_valid_selection.csv"
EXTENSION_DIR = (
    OUTPUTS_DIR / "convergence" / "icc" / "pointwise_abc_four_case_extension_recheck_20260806"
)
UPDATED_SELECTION_PATH = EXTENSION_DIR / "updated_all_120_case_table.csv"
BEFORE_AFTER_PATH = EXTENSION_DIR / "before_after.csv"
RESULT_QUALITY_PATH = EXTENSION_DIR / "result_quality.csv"
CMY_REFERENCE_AUDIT_PATH = EXTENSION_DIR / "cmy_reference_length_audit.csv"
CMY_BOUNDARY_PATH = EXTENSION_DIR / "cmy_boundary_continuity.csv"
NEW_WINDOW_METRICS_PATH = EXTENSION_DIR / "icc_window_metrics.csv"
OLD_WINDOW_METRICS_PATH = LATEST_DIR / "icc_window_metrics.csv"
FLOWVIZ_MANIFEST_PATH = PACKAGE / "05_flowviz" / "flowviz_source_manifest.csv"
COMPLETENESS_DIR = PACKAGE / "completeness_audit"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive-stale",
        action="store_true",
        help="Copy the six stale figures and their manifests to a timestamped archive.",
    )
    parser.add_argument(
        "--archive-timestamp",
        default="",
        help="Optional YYYYMMDD_HHMMSS archive name; defaults to the current local time.",
    )
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def git_text(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout.strip()


def final_numeric_row(path: Path) -> pd.Series:
    frame = pd.read_csv(path)
    if frame.empty:
        raise ValueError(f"Force CSV is empty: {path}")
    required = ("CL", "CD", "CMy")
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"Force CSV lacks {missing}: {path}")
    numeric = frame[list(required)].apply(pd.to_numeric, errors="coerce")
    valid = numeric.notna().all(axis=1)
    if not valid.any():
        raise ValueError(f"Force CSV has no finite CL/CD/CMy row: {path}")
    row = frame.loc[valid].iloc[-1]
    if not np.isfinite(pd.to_numeric(row[list(required)], errors="coerce").to_numpy(float)).all():
        raise ValueError(f"Force CSV final values are not finite: {path}")
    return row


def find_parent_name(case_name: str, registry: pd.DataFrame) -> str:
    selected = registry[registry["case_name"].astype(str) == case_name]
    if len(selected) != 1:
        raise ValueError(f"Expected one registry row for {case_name}, found {len(selected)}")
    parent_id = str(selected.iloc[0].get("parent_case_id", "")).strip()
    if not parent_id or parent_id.casefold() == "nan":
        return ""
    parent = registry[registry["case_id"].astype(str) == parent_id]
    return str(parent.iloc[0]["case_name"]) if len(parent) == 1 else ""


def parent_chain(case_name: str, registry: pd.DataFrame) -> str:
    by_name = {str(row.case_name): row for row in registry.itertuples(index=False)}
    by_id = {str(row.case_id): row for row in registry.itertuples(index=False)}
    chain: list[str] = []
    seen: set[str] = set()
    current = by_name.get(case_name)
    while current is not None:
        name = str(current.case_name)
        if name in seen:
            raise ValueError(f"Cycle in registry parent chain for {case_name}")
        seen.add(name)
        chain.append(name)
        parent_id = str(getattr(current, "parent_case_id", "")).strip()
        if not parent_id or parent_id.casefold() == "nan":
            break
        current = by_id.get(parent_id)
    return ";".join(reversed(chain))


def compact_values(values: Any) -> str:
    if values is None:
        return ""
    if isinstance(values, float) and math.isnan(values):
        return ""
    return str(values)


def window_summary(metrics: pd.DataFrame, case_name: str) -> str:
    selected = metrics[
        (metrics["case_name"].astype(str) == case_name)
        & np.isclose(pd.to_numeric(metrics["window_fraction"], errors="coerce"), 0.20)
    ]
    parts = []
    for coefficient in ("CL", "CD", "CMy"):
        row = selected[selected["coefficient"].astype(str) == coefficient]
        if row.empty:
            continue
        item = row.iloc[0]
        parts.append(
            f"{coefficient}: mean={float(item['mean']):.9g}, "
            f"std_pct={float(item['std_pct']):.6g}, "
            f"drift_pct={float(item['predicted_window_change_pct']):.6g}"
        )
    return " | ".join(parts)


def build_candidate_audit() -> pd.DataFrame:
    registry = pd.read_csv(REGISTRY_PATH, low_memory=False)
    before_after = pd.read_csv(BEFORE_AFTER_PATH)
    quality = pd.read_csv(RESULT_QUALITY_PATH)
    references = pd.read_csv(CMY_REFERENCE_AUDIT_PATH)
    boundaries = pd.read_csv(CMY_BOUNDARY_PATH)
    old_metrics = pd.read_csv(OLD_WINDOW_METRICS_PATH)
    new_metrics = pd.read_csv(NEW_WINDOW_METRICS_PATH)

    rows: list[dict[str, Any]] = []
    for _, comparison in before_after.sort_values(["family", "grid_id", "aoa_deg"]).iterrows():
        family = int(comparison["family"])
        grid = str(comparison["grid_id"])
        aoa = int(float(comparison["aoa_deg"]))
        candidate = str(comparison["selected_case_name_after"])
        current = str(comparison["selected_case_name_before"])
        candidate_id = str(comparison["selected_case_id_after"])
        current_id = str(comparison["selected_case_id_before"])
        quality_row = quality[quality["case_name"].astype(str) == candidate]
        if len(quality_row) != 1:
            raise ValueError(f"Missing/duplicate quality row for {candidate}")
        quality_row = quality_row.iloc[0]
        reference_row = references[
            (references["role"] == "child") & (references["case_name"].astype(str) == candidate)
        ]
        if len(reference_row) != 1:
            raise ValueError(f"Missing child CMy-reference audit for {candidate}")
        boundary = boundaries[
            (boundaries["grid_id"].astype(str) == grid)
            & (pd.to_numeric(boundaries["aoa_deg"], errors="coerce") == aoa)
        ]
        if len(boundary) != 1:
            raise ValueError(f"Missing CMy boundary audit for {grid} AoA {aoa}")

        force_path = FORCE_DIR / f"{candidate}_total_forces.csv"
        residual_path = RESIDUAL_DIR / f"{candidate}_nonlinear_residuals.csv"
        candidate_final = final_numeric_row(force_path)
        current_final = final_numeric_row(FORCE_DIR / f"{current}_total_forces.csv")
        candidate_cmy_corrected = float(candidate_final["CMy"])
        candidate_cmy_raw = candidate_cmy_corrected / CMY_CORRECTION_FACTOR
        current_cmy_corrected = float(current_final["CMy"]) * CMY_CORRECTION_FACTOR
        child_count = int((registry["parent_case_id"].astype(str) == candidate_id).sum())
        parent = find_parent_name(candidate, registry)
        parent_verified = parent == current
        completed = str(quality_row["cloud_status"]).upper() == "COMPLETED"
        healthy = bool(quality_row["direct_result_healthy"])
        terminal = child_count == 0
        boundary_difference = float(boundary.iloc[0]["absolute_boundary_difference"])
        branch_difference = (
            f"dCL={float(candidate_final['CL']) - float(current_final['CL']):+.9g}; "
            f"dCD={float(candidate_final['CD']) - float(current_final['CD']):+.9g}; "
            f"dCMy_corrected={candidate_cmy_corrected - current_cmy_corrected:+.9g}; "
            f"parent/child boundary |dCMy|={boundary_difference:.9g}"
        )
        no_branch_jump = boundary_difference < 1.0e-4
        recommended = all((parent_verified, completed, healthy, terminal, no_branch_jump))
        improvement = (
            f"extended cumulative history from "
            f"{int(float(comparison['cumulative_final_pseudo_step'])) - 20000 + 1} "
            f"to {int(float(comparison['cumulative_final_pseudo_step'])) + 1} pseudo steps; "
            f"requirements {comparison['failed_requirements_before'] or 'NONE'} -> "
            f"{comparison['failed_requirements_after'] or 'NONE'}"
        )
        rows.append(
            {
                "family": family,
                "grid_id": grid,
                "aoa_deg": aoa,
                "candidate_case_name": candidate,
                "candidate_case_id": candidate_id,
                "current_selected_case_name": current,
                "current_selected_case_id": current_id,
                "parent_chain": parent_chain(candidate, registry),
                "candidate_is_terminal_leaf": terminal,
                "candidate_completed": completed,
                "force_csv": rel(force_path),
                "residual_csv": rel(residual_path),
                "unique_iterations": int(float(comparison["cumulative_final_pseudo_step"])) + 1,
                "CL": float(candidate_final["CL"]),
                "CD": float(candidate_final["CD"]),
                "CMy_raw": candidate_cmy_raw,
                "CMy_corrected": candidate_cmy_corrected,
                "ICC_status": "PROVISIONAL_ICC_FAIL",
                "health_status": "HEALTHY_CONTINUATION" if healthy else "UNHEALTHY_RESULT",
                "branch_difference": branch_difference,
                "newer_than_current_lock": True,
                "recommended_selection": recommended,
                "recommendation_reason": (
                    "Select terminal completed continuation: exact key and parent verified; "
                    "direct force/residual histories are finite; CMy boundary is continuous; "
                    + improvement
                ),
                "ambiguity": not recommended,
                "old_last_W20_metrics": window_summary(old_metrics, current),
                "candidate_last_W20_metrics": window_summary(new_metrics, candidate),
                "source_CMy_native_30in": candidate_cmy_corrected,
                "source_CMy_reference_evidence": str(reference_row.iloc[0]["evidence"]),
                "notes": (
                    "Candidate source CMy is already native to the 30-inch MAC. "
                    "CMy_raw is the canonical 72-inch-equivalent value used only to preserve "
                    "the required 2.4 lock relationship; the source CSV is not rescaled."
                ),
            }
        )

    audit = pd.DataFrame(rows)
    if len(audit) != 4 or audit["ambiguity"].astype(bool).any():
        raise ValueError("Four-case candidate audit did not close without ambiguity")
    output = RELOCK_DIR / "f1_new_continuation_candidate_audit.csv"
    audit.to_csv(output, index=False)
    return audit


def family_label(family: int) -> str:
    labels = {
        1: "R.1.TC1.01 / fixed HeldenMesh",
        2: "R.2.TC1.02 / adapted HeldenMesh",
        3: "R.1.TC1.03 / Pointwise F1",
        4: "R.1.TC1.04 / Pointwise F2",
    }
    return labels[family]


def build_selection_lock(candidate_audit: pd.DataFrame) -> pd.DataFrame:
    registry = pd.read_csv(REGISTRY_PATH, low_memory=False)
    matrix = pd.read_csv(RUN_MATRIX_PATH)
    latest = pd.read_csv(LATEST_SELECTION_PATH)
    selected = pd.read_csv(UPDATED_SELECTION_PATH)
    before_after = pd.read_csv(BEFORE_AFTER_PATH)
    cmy_refs = pd.read_csv(CMY_REFERENCE_AUDIT_PATH)
    flowviz = pd.read_csv(FLOWVIZ_MANIFEST_PATH)
    timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    selection_version = f"relock-{timestamp}"

    native_30_cases = set(cmy_refs.loc[cmy_refs["role"] == "child", "case_name"].astype(str))
    candidate_names = set(candidate_audit["candidate_case_name"].astype(str))
    rows: list[dict[str, Any]] = []

    if len(selected) != 120:
        raise ValueError(f"Expected 120 reviewed selections, found {len(selected)}")
    if selected.duplicated(["family", "grid_id", "aoa_deg"]).any():
        raise ValueError("Updated 120-case selection has duplicate keys")

    for _, source in selected.sort_values(["family", "grid_id", "aoa_deg"]).iterrows():
        family = int(source["family"])
        grid = str(source["grid_id"])
        aoa = int(float(source["aoa_deg"]))
        case_name = str(source["selected_case_name"])
        case_id = str(source["selected_case_id"])
        registry_row = registry[
            (registry["case_name"].astype(str) == case_name)
            & (registry["case_id"].astype(str) == case_id)
        ]
        if len(registry_row) != 1:
            raise ValueError(f"Registry mismatch for {case_name} / {case_id}")

        matrix_row = matrix[
            (pd.to_numeric(matrix["family"], errors="coerce") == family)
            & (matrix["grid_id"].astype(str) == grid)
            & (pd.to_numeric(matrix["aoa_deg"], errors="coerce") == aoa)
        ]
        if len(matrix_row) != 1:
            raise ValueError(f"Run-matrix mismatch for family={family}, grid={grid}, AoA={aoa}")
        matrix_row = matrix_row.iloc[0]

        force_path = FORCE_DIR / f"{case_name}_total_forces.csv"
        residual_path = RESIDUAL_DIR / f"{case_name}_nonlinear_residuals.csv"
        if not residual_path.is_file():
            raise FileNotFoundError(residual_path)
        final = final_numeric_row(force_path)
        source_cmy = float(final["CMy"])
        source_native = case_name in native_30_cases
        cmy_raw = source_cmy / CMY_CORRECTION_FACTOR if source_native else source_cmy
        cmy_corrected = source_cmy if source_native else source_cmy * CMY_CORRECTION_FACTOR

        if case_name in candidate_names:
            after = before_after[before_after["selected_case_name_after"].astype(str) == case_name]
            if len(after) != 1:
                raise ValueError(f"Missing extension history metadata for {case_name}")
            unique_iterations = int(float(after.iloc[0]["cumulative_final_pseudo_step"])) + 1
            case_status = "COMPLETED"
            terminal_leaf = True
        else:
            old = latest[latest["selected_case_name"].astype(str) == case_name]
            if len(old) != 1:
                raise ValueError(
                    f"Reviewed selected case is neither prior lock nor four-case extension: {case_name}"
                )
            old = old.iloc[0]
            unique_iterations = int(float(old["cumulative_final_pseudo_step"])) + 1
            case_status = str(old["cloud_status"])
            terminal_leaf = not str(source["selection_scope"]).startswith("FALLBACK")

        surface_case_name = ""
        surface_case_id = ""
        surface_output_source = ""
        surface_fallback = ""
        if family == 4 and grid == "F2_D":
            surface = flowviz[pd.to_numeric(flowviz["aoa_deg"], errors="coerce") == aoa]
            if surface.empty:
                raise ValueError(f"No audited F2_D surface fallback for AoA {aoa}")
            unique_surface = surface[
                ["case_name", "case_id", "surface_source", "fallback_used", "fallback_reason"]
            ].drop_duplicates()
            if len(unique_surface) != 1:
                raise ValueError(f"Ambiguous F2_D surface fallback for AoA {aoa}")
            surface_row = unique_surface.iloc[0]
            surface_case_name = str(surface_row["case_name"])
            surface_case_id = str(surface_row["case_id"])
            surface_output_source = str(surface_row["surface_source"])
            surface_fallback = str(surface_row["fallback_reason"])

        fallback = str(source["selection_scope"]).startswith("FALLBACK")
        overall_status = str(source["overall_status"])
        if case_name in candidate_names:
            health = "HEALTHY_CONTINUATION"
        elif fallback:
            health = "DOCUMENTED_FALLBACK"
        elif overall_status in {"PASS_STEADY", "PASS_OSCILLATORY"}:
            health = "PROVISIONAL_ICC_PASS"
        else:
            health = "COMPLETED_CONTINUATION"
        icc_status = (
            overall_status
            if overall_status in {"PASS_STEADY", "PASS_OSCILLATORY"}
            else "PROVISIONAL_ICC_FAIL"
        )
        note_parts = []
        data_warning = compact_values(source.get("data_warning", ""))
        if data_warning:
            note_parts.append(data_warning)
        if source_native:
            note_parts.append(
                "source CMy is native 30-inch; canonical CMy_raw equals source_CMy/2.4; "
                "CMy_corrected equals source_CMy"
            )
        if surface_fallback:
            note_parts.append(f"surface fallback: {surface_fallback}")

        rows.append(
            {
                "selection_version": selection_version,
                "family": family,
                "family_label": family_label(family),
                "grid_id": grid,
                "grid_name": str(matrix_row["grid_name"]),
                "aoa_deg": aoa,
                "included_in_primary_validation": family in POINTWISE_GRIDS,
                "included_in_submission": True,
                "selected_case_name": case_name,
                "selected_case_id": case_id,
                "selected_case_status": case_status,
                "selected_parent_case_name": find_parent_name(case_name, registry),
                "parent_chain": parent_chain(case_name, registry),
                "terminal_leaf": terminal_leaf,
                "force_csv": rel(force_path),
                "residual_csv": rel(residual_path),
                "surface_case_name": surface_case_name,
                "surface_case_id": surface_case_id,
                "surface_output_source": surface_output_source,
                "unique_total_iterations": unique_iterations,
                "CL": float(final["CL"]),
                "CD": float(final["CD"]),
                "CMy_raw": cmy_raw,
                "CMy_corrected": cmy_corrected,
                "CMy_correction_factor": CMY_CORRECTION_FACTOR,
                "ICC_status": icc_status,
                "health_status": health,
                "fallback_used": fallback,
                "fallback_reason": (str(source["selection_scope"]) if fallback else ""),
                "selection_reason": (
                    "selected reviewed post-20260806 terminal continuation"
                    if case_name in candidate_names
                    else f"retained reviewed selection: {source['selection_scope']}"
                ),
                "source_selection_file": rel(UPDATED_SELECTION_PATH),
                "selection_timestamp": timestamp,
                "notes": "; ".join(note_parts),
                "node_count": int(matrix_row["node_count"]),
                "cell_count": int(matrix_row["cell_count"]),
                "N_inv_cuberoot": int(matrix_row["node_count"]) ** (-1.0 / 3.0),
                "source_CMy": source_cmy,
                "source_CMyPressure": float(final.get("CMyPressure", math.nan)),
                "source_CMySkinFriction": float(final.get("CMySkinFriction", math.nan)),
                "source_cmy_native_30in": source_native,
                "source_cmy_reference_length_in": 30.0 if source_native else 72.0,
                "source_cmy_to_corrected_factor": 1.0 if source_native else CMY_CORRECTION_FACTOR,
                "selection_scope": str(source["selection_scope"]),
                "mean_requirement": str(source["mean_requirement"]),
                "w20_slope_requirement": str(source["w20_slope_requirement"]),
                "sd_requirement": str(source["sd_requirement"]),
                "failed_requirements": compact_values(source.get("failed_requirements", "")),
            }
        )

    lock = validate_submission_selection(pd.DataFrame(rows), verify_sources=True)
    if len(lock) != 120:
        raise ValueError(f"Authoritative lock has {len(lock)} rows, expected 120")
    primary = lock[lock["included_in_primary_validation"]]
    if len(primary) != 48:
        raise ValueError(f"Primary Pointwise lock has {len(primary)} rows, expected 48")
    if set(primary["selected_case_name"]).intersection(candidate_names) != candidate_names:
        raise ValueError("Not all four reviewed F1 terminal continuations reached the lock")

    lock.to_csv(LOCK_PATH, index=False)
    shutil.copy2(LOCK_PATH, PACKAGE_LOCK_PATH)
    metadata = {
        "selection_version": selection_version,
        "rans_repo_commit": git_text("rev-parse", "HEAD"),
        "rans_repo_dirty": bool(git_text("status", "--porcelain")),
        "public_repo_commit": PUBLIC_COMMIT,
        "generation_time": timestamp,
        "cmy_factor": CMY_CORRECTION_FACTOR,
        "selection_rules": [
            "exact family/grid/AoA key",
            "reviewed latest-valid selection for all existing submission grids",
            "four post-20260806 F1 leaves selected only after parent/status/quality/branch audit",
            "native 30-inch CMy sources are not scaled again",
            "documented fallback selections remain explicit",
            "Pointwise families 3/4 are the sole primary validation curves",
            "HeldenMesh families 1/2 remain submission rows only and are not optional validation curves",
        ],
        "candidate_audit_path": rel(RELOCK_DIR / "f1_new_continuation_candidate_audit.csv"),
        "source_selection_path": rel(UPDATED_SELECTION_PATH),
        "selected_rows": len(lock),
        "primary_pointwise_rows": len(primary),
        "submission_rows": int(lock["included_in_submission"].sum()),
        "fallbacks": int(lock["fallback_used"].sum()),
        "unresolved_ambiguities": 0,
        "native_30in_source_rows": int(lock["source_cmy_native_30in"].sum()),
    }
    METADATA_PATH.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    shutil.copy2(METADATA_PATH, PACKAGE_METADATA_PATH)
    return lock


def classify_source(path: Path) -> str:
    text = rel(path)
    if path.suffix == ".csv":
        if "case_registry" in path.name:
            return "case_registry"
        if "selection" in path.name or "lock" in path.name:
            return "selection_table"
        if "icc" in text.casefold():
            return "ICC_table"
        return "CSV_input"
    if path.suffix == ".dat":
        return "submission_dat"
    if path.suffix == ".py":
        return "active_script"
    if path.suffix == ".json":
        return "metadata"
    return "supporting_input"


def compact_unique(frame: pd.DataFrame, names: tuple[str, ...]) -> str:
    for name in names:
        if name in frame.columns:
            values = frame[name].dropna().astype(str).str.strip()
            values = sorted(
                value for value in values.unique() if value and value.casefold() != "nan"
            )
            return ";".join(values)
    return ""


def build_selection_inventory() -> pd.DataFrame:
    pattern = re.compile(
        r"selection|best.available|package.lock|submission.*case|case.*lock|"
        r"FM\.dat|gridconvergence_FM\.dat|nominalgrid_iterative\.dat",
        flags=re.IGNORECASE,
    )
    paths: set[Path] = set()
    for root in (OUTPUTS_DIR, DATA_DIR, SCRIPTS_DIR):
        for path in root.rglob("*"):
            if path.is_file() and pattern.search(str(path)):
                paths.add(path)
    paths.update(
        {
            REGISTRY_PATH,
            RUN_MATRIX_PATH,
            PACKAGE / "00_data_audit" / "flow360_pointwise_locked_force_data.csv",
            PACKAGE / "04_icc_audit" / "icc_case_summary.csv",
            PACKAGE / "04_icc_audit" / "icc_coefficient_status.csv",
            COMPLETENESS_DIR / "submission_selection_audit.csv",
        }
    )

    rows: list[dict[str, Any]] = []
    for path in sorted(paths):
        frame = pd.DataFrame()
        columns: list[str] = []
        row_count = 0
        notes = ""
        if path.suffix == ".csv":
            try:
                frame = pd.read_csv(path, low_memory=False)
                columns = list(frame.columns)
                row_count = len(frame)
            except Exception as exc:
                notes = f"CSV read warning: {exc}"
        else:
            try:
                row_count = sum(1 for _ in path.open(encoding="utf-8", errors="replace"))
            except Exception as exc:
                notes = f"line-count warning: {exc}"

        lowered = {column.casefold() for column in columns}
        text = rel(path)
        if "/clean_package/" in text:
            package_role = "clean"
        elif "/relocked_staging/" in text:
            package_role = "relocked_staged"
        elif "/06_submission_files/staging/" in text:
            package_role = "old_staged"
        elif "/hlpw6_submission/004_FlexCompute" in text:
            package_role = "active"
        else:
            package_role = "supporting"
        rows.append(
            {
                "source_path": text,
                "source_type": classify_source(path),
                "scope": package_role,
                "row_count": row_count,
                "families": compact_unique(frame, ("family", "family_id")),
                "grids": compact_unique(frame, ("grid_id", "grid", "zone_label")),
                "AoA": compact_unique(frame, ("aoa_deg", "alpha", "aoa")),
                "contains_case_name": any("case_name" in column for column in lowered),
                "contains_case_id": any("case_id" in column for column in lowered),
                "contains_ICC_status": any(
                    "icc" in column or "overall_status" in column for column in lowered
                ),
                "contains_CMy_provenance": any(
                    "cmy" in column
                    and ("factor" in column or "normalization" in column or "raw" in column)
                    for column in lowered
                ),
                "active_staged_or_clean": package_role,
                "notes": notes,
            }
        )
    inventory = pd.DataFrame(rows)
    inventory.to_csv(RELOCK_DIR / "selection_source_inventory.csv", index=False)
    return inventory


def archive_stale_products(timestamp: str) -> pd.DataFrame:
    missing = pd.read_csv(COMPLETENESS_DIR / "missing_or_invalid_items.csv")
    stale_ids = {"FS-CL", "FS-CD", "FS-CMY", "GC-CL", "GC-CD", "GC-CMY"}
    stale = missing[
        missing["requirement_id"].astype(str).isin(stale_ids) & missing["blocking"].astype(bool)
    ]
    if len(stale) != 6:
        raise ValueError(f"Expected six stale products from audit, found {len(stale)}")
    archive_root = PACKAGE / "archive_pre_relock" / timestamp
    rows: list[dict[str, Any]] = []
    copied: set[Path] = set()
    for _, item in stale.iterrows():
        original = REPO_ROOT / str(item["evidence"])
        candidates = [original]
        pdf = original.with_suffix(".pdf")
        if pdf.exists():
            candidates.append(pdf)
        for candidate in candidates:
            if candidate in copied:
                continue
            target = archive_root / candidate.relative_to(REPO_ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(candidate, target)
            copied.add(candidate)
            rows.append(
                {
                    "original_path": rel(candidate),
                    "archive_path": rel(target),
                    "requirement_id": str(item["requirement_id"]),
                    "stale_reason": str(item["missing_or_invalid_item"]),
                    "old_selection_source": rel(
                        PACKAGE / "00_data_audit" / "flow360_pointwise_locked_force_data.csv"
                    ),
                    "old_modified_time": datetime.fromtimestamp(
                        candidate.stat().st_mtime, tz=timezone.utc
                    )
                    .astimezone()
                    .isoformat(timespec="seconds"),
                    "notes": "Copied before re-lock; source retained in place.",
                }
            )

    associated = [
        PACKAGE / "01_force_sweeps" / "force_sweep_curve_manifest.csv",
        PACKAGE / "02_grid_convergence" / "pointwise_grid_convergence_metrics.csv",
        PACKAGE / "02_grid_convergence" / "pointwise_grid_convergence_summary.md",
    ]
    for candidate in associated:
        if not candidate.exists() or candidate in copied:
            continue
        target = archive_root / candidate.relative_to(REPO_ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(candidate, target)
        copied.add(candidate)
        rows.append(
            {
                "original_path": rel(candidate),
                "archive_path": rel(target),
                "requirement_id": "FS/GC-SUPPORT",
                "stale_reason": "Associated manifest/metrics for the six stale figures.",
                "old_selection_source": rel(
                    PACKAGE / "00_data_audit" / "flow360_pointwise_locked_force_data.csv"
                ),
                "old_modified_time": datetime.fromtimestamp(
                    candidate.stat().st_mtime, tz=timezone.utc
                )
                .astimezone()
                .isoformat(timespec="seconds"),
                "notes": "Copied before re-lock; source retained in place.",
            }
        )
    archived = pd.DataFrame(rows)
    archived.to_csv(RELOCK_DIR / "archived_stale_products.csv", index=False)
    return archived


def main() -> int:
    args = parse_args()
    RELOCK_DIR.mkdir(parents=True, exist_ok=True)
    inventory = build_selection_inventory()
    candidate_audit = build_candidate_audit()
    lock = build_selection_lock(candidate_audit)
    archived = pd.DataFrame()
    if args.archive_stale:
        timestamp = args.archive_timestamp or datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
        archived = archive_stale_products(timestamp)

    print(f"Selection sources inventoried: {len(inventory)}")
    print(f"F1 continuation candidates audited: {len(candidate_audit)}")
    print(f"Recommended replacements: {int(candidate_audit['recommended_selection'].sum())}")
    print(f"Ambiguities: {int(candidate_audit['ambiguity'].sum())}")
    print(f"Authoritative rows: {len(lock)}")
    print(f"Primary Pointwise rows: {int(lock['included_in_primary_validation'].sum())}")
    print(f"Fallback rows: {int(lock['fallback_used'].sum())}")
    print(f"Archived stale products/support files: {len(archived)}")
    print(f"Selection lock: {rel(LOCK_PATH)}")
    print(f"Selection metadata: {rel(METADATA_PATH)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
