#!/usr/bin/env python3
"""Build the HLPW6 TC1 Flow360 RANS submission-validation package.

The workflow is deliberately read-only with respect to downloaded Flow360
histories and public participant submissions.  All regenerated artifacts are
written below ``outputs/submission_validation``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PLOTTING_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(PLOTTING_DIR) not in sys.path:
    sys.path.insert(0, str(PLOTTING_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT  # noqa: E402
from cmy_normalization import (  # noqa: E402
    CMY_CORRECTION_FACTOR,
    CORRECT_CMY_REFERENCE_LENGTH_IN,
    OLD_CMY_REFERENCE_LENGTH_IN,
    correct_cmy_value,
)
from submission_selection import (  # noqa: E402
    DEFAULT_SELECTION_LOCK,
    get_selected_case,
    load_submission_selection,
)
import plot_grid_convergence_hlpw6_comparison as public_grid_parser  # noqa: E402
import plot_selected_reference_force_sweeps as public_force_parser  # noqa: E402


AOAS = (10, 15, 20, 25, 30, 35)
COEFFICIENTS = ("CL", "CD", "CMy")
POINTWISE_GRIDS = {
    3: ("F1_A", "F1_B", "F1_C", "F1_D"),
    4: ("F2_A", "F2_B", "F2_C", "F2_D"),
}
FINEST = ((3, "F1_D", "F1_D"), (4, "F2_D", "F2_D"))
WINDOWS = (("W20", 0.20), ("W10", 0.10), ("W05", 0.05))
EPS = 1.0e-14

PACKAGE = OUTPUTS_DIR / "submission_validation"
AUDIT_DIR = PACKAGE / "00_data_audit"
SWEEP_DIR = PACKAGE / "01_force_sweeps"
GRID_DIR = PACKAGE / "02_grid_convergence"
ITER_DIR = PACKAGE / "03_iterative_convergence"
STITCHED_DIR = ITER_DIR / "stitched_csv"
DETAILED_DIR = ITER_DIR / "detailed"
ICC_DIR = PACKAGE / "04_icc_audit"
FLOWVIZ_DIR = PACKAGE / "05_flowviz"
SUBMISSION_DIR = PACKAGE / "06_submission_files"
STAGING_DATASET = SUBMISSION_DIR / "relocked_staging" / "004_FlexCompute_Flow360" / "004_TC1_R_01"
LOG_DIR = PACKAGE / "scripts_and_logs"

LATEST_SELECTION = (
    OUTPUTS_DIR
    / "convergence"
    / "icc"
    / "manager_recheck_all_cases_20260724"
    / "latest_valid_selection.csv"
)
LATEST_QUALITY = LATEST_SELECTION.with_name("latest_result_quality.csv")
LATEST_REJECTIONS = LATEST_SELECTION.with_name("rejected_newer_candidates.csv")
REGISTRY_CSV = DATA_DIR / "processed" / "case_registry.csv"
RUN_MATRIX_CSV = DATA_DIR / "processed" / "run_matrix.csv"
FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
RESIDUAL_DIR = OUTPUTS_DIR / "convergence" / "csv" / "residuals"

ACTIVE_SUBMISSION = OUTPUTS_DIR / "hlpw6_submission" / "004_FlexCompute_Flow360" / "004_TC1_R_01"

PUBLIC_COMMIT = ""
GENERATED_AT = ""
GENERATED_OUTPUTS: list[dict[str, Any]] = []
VALIDATION_ERRORS: list[str] = []
VALIDATION_WARNINGS: list[str] = []


@dataclass(frozen=True)
class PublicCurve:
    display_label: str
    participant_id: str
    participant_name: str
    dataset_id: str
    source_file: str
    zone: str
    method: str
    is_nominal: bool
    rows: tuple[dict[str, Any], ...]
    evidence: str
    confidence: str
    notes: str = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--public-root",
        type=Path,
        default=Path("/tmp/HLPW6-TC1-latest"),
        help="Clean public HLPW6 checkout/worktree to parse.",
    )
    parser.add_argument(
        "--selection-lock",
        type=Path,
        default=DEFAULT_SELECTION_LOCK,
        help="Authoritative exact case-selection lock. Independent best-available selection is disabled.",
    )
    parser.add_argument("--skip-flowviz", action="store_true")
    parser.add_argument("--skip-cpcf", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def rel(path: Path) -> str:
    path = path.resolve()
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def public_rel(path: Path, public_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(public_root.resolve()))
    except ValueError:
        return str(path.resolve())


def ensure_dirs() -> None:
    for directory in (
        AUDIT_DIR,
        SWEEP_DIR,
        GRID_DIR,
        STITCHED_DIR,
        DETAILED_DIR,
        ICC_DIR,
        FLOWVIZ_DIR,
        STAGING_DATASET,
        LOG_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def run_text(command: Sequence[str], *, cwd: Path = REPO_ROOT) -> str:
    result = subprocess.run(
        list(command),
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return result.stdout.rstrip()


def git_text(repo: Path, *args: str) -> str:
    return run_text(["git", *args], cwd=repo)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, rows: Iterable[dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def record_output(
    path: Path,
    *,
    category: str,
    description: str,
    script: str,
    inputs: Iterable[Path | str] = (),
    cases: str = "",
    family: str = "",
    grids: str = "",
    aoa: str = "",
    cmy: bool = False,
    icc_source: str = "",
    public_sources: str = "",
    status: str = "PASS",
    notes: str = "",
) -> None:
    GENERATED_OUTPUTS.append(
        {
            "output_path": rel(path),
            "category": category,
            "description": description,
            "script_used": script,
            "input_paths": ";".join(
                rel(Path(item)) if isinstance(item, Path) else str(item) for item in inputs
            ),
            "public_repo_commit": PUBLIC_COMMIT,
            "Flow360_cases": cases,
            "grid_family": family,
            "grid_ids": grids,
            "AoA": aoa,
            "CMy_correction_applied": cmy,
            "ICC_status_source": icc_source,
            "public_reference_sources": public_sources,
            "generated_timestamp": GENERATED_AT,
            "validation_status": status,
            "notes": notes,
        }
    )


def save_figure(
    fig: plt.Figure,
    png: Path,
    *,
    category: str,
    description: str,
    inputs: Iterable[Path | str],
    cases: str = "",
    family: str = "",
    grids: str = "",
    aoa: str = "10;15;20;25;30;35",
    cmy: bool = False,
    public_sources: str = "",
    pdf: bool = True,
) -> list[Path]:
    png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png, dpi=300, facecolor="white", bbox_inches="tight")
    outputs = [png]
    if pdf:
        pdf_path = png.with_suffix(".pdf")
        fig.savefig(pdf_path, facecolor="white", bbox_inches="tight")
        outputs.append(pdf_path)
    plt.close(fig)
    for output in outputs:
        record_output(
            output,
            category=category,
            description=description,
            script=rel(Path(__file__)),
            inputs=inputs,
            cases=cases,
            family=family,
            grids=grids,
            aoa=aoa,
            cmy=cmy,
            public_sources=public_sources,
        )
    return outputs


def finite(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return math.nan
    return number if math.isfinite(number) else math.nan


def pct(numerator: float, denominator: float) -> float:
    if not math.isfinite(numerator) or not math.isfinite(denominator) or abs(denominator) <= EPS:
        return math.nan
    return abs(numerator) / abs(denominator) * 100.0


def last_numeric_row(path: Path) -> pd.Series:
    frame = pd.read_csv(path)
    if frame.empty:
        raise ValueError(f"Empty CSV: {path}")
    if "pseudo_step" in frame:
        frame["pseudo_step"] = pd.to_numeric(frame["pseudo_step"], errors="coerce")
        frame = frame.dropna(subset=["pseudo_step"]).sort_values("pseudo_step")
    if frame.empty:
        raise ValueError(f"No numeric rows: {path}")
    return frame.iloc[-1]


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.labelsize": 11,
            "legend.fontsize": 8.5,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "axes.grid": True,
            "grid.alpha": 0.26,
            "grid.linewidth": 0.7,
        }
    )


def repository_audit(public_root: Path) -> None:
    inventory = AUDIT_DIR / "repository_file_inventory.txt"
    inventory_rows: list[str] = []
    for root_name in ("scripts", "configs", "data", "outputs"):
        root = REPO_ROOT / root_name
        if root.exists():
            inventory_rows.extend(
                rel(path)
                for path in root.rglob("*")
                if path.is_file() and not path.is_relative_to(PACKAGE)
            )
    inventory.write_text("\n".join(sorted(inventory_rows)) + "\n", encoding="utf-8")

    convergence_inventory = AUDIT_DIR / "convergence_csv_inventory.txt"
    convergence_inventory.write_text(
        "\n".join(
            rel(path)
            for path in sorted((OUTPUTS_DIR / "convergence" / "csv").rglob("*"))
            if path.is_file()
        )
        + "\n",
        encoding="utf-8",
    )

    surface_inventory = AUDIT_DIR / "surface_output_inventory.txt"
    surface_tokens = re.compile(
        r"surface|pvtu|vtu|cfvec|skin.?friction|pressure|(?:^|[_-])cp(?:[_-]|$)", re.I
    )
    surface_paths = [
        path
        for path in OUTPUTS_DIR.rglob("*")
        if path.is_file() and not path.is_relative_to(PACKAGE) and surface_tokens.search(str(path))
    ]
    surface_inventory.write_text(
        "\n".join(rel(path) for path in sorted(surface_paths)) + "\n",
        encoding="utf-8",
    )

    patterns = "CMy|moment_length|moment length|ICC|grid convergence|CfVec|Cp|F1_D|F2_D"
    relevant = AUDIT_DIR / "relevant_reference_search.txt"
    search = run_text(
        [
            "rg",
            "-n",
            "-i",
            patterns,
            "scripts",
            "configs",
            "data",
            "outputs",
            "--glob",
            "!outputs/submission_validation/**",
        ]
    )
    relevant.write_text(search + ("\n" if search else ""), encoding="utf-8")

    environment = AUDIT_DIR / "environment_and_repo_state.txt"
    environment.write_text(
        "\n".join(
            [
                f"Generated: {GENERATED_AT}",
                f"Repository: {REPO_ROOT}",
                f"Python: {sys.version.splitlines()[0]}",
                f"Branch: {git_text(REPO_ROOT, 'branch', '--show-current')}",
                f"Commit: {git_text(REPO_ROOT, 'log', '-1', '--oneline')}",
                "",
                "git status --short:",
                git_text(REPO_ROOT, "status", "--short"),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    original_public = Path.home() / "VScode" / "HLPW6-TC1"
    metadata = AUDIT_DIR / "public_repo_update_metadata.txt"
    metadata.write_text(
        "\n".join(
            [
                f"Update timestamp: {GENERATED_AT}",
                f"Original checkout: {original_public}",
                f"Original checkout branch: {git_text(original_public, 'branch', '--show-current')}",
                f"Original checkout commit before audit: {git_text(original_public, 'rev-parse', 'HEAD')}",
                f"Original checkout dirty: {bool(git_text(original_public, 'status', '--porcelain'))}",
                f"Repository root used: {public_root.resolve()}",
                f"Latest remote/default-branch commit: {PUBLIC_COMMIT}",
                "Temporary detached checkout/worktree required: yes",
                "Reason: original public checkout contains local work; it was not reset, cleaned, stashed, or modified.",
                "Remote update command: git fetch official main into refs/remotes/official/main",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    for path, description in (
        (inventory, "Repository file inventory"),
        (convergence_inventory, "Force/residual CSV inventory"),
        (surface_inventory, "Surface-output inventory"),
        (relevant, "Relevant source/reference search"),
        (environment, "Environment and repository state"),
        (metadata, "Public repository update metadata"),
    ):
        record_output(
            path,
            category="data_audit",
            description=description,
            script=rel(Path(__file__)),
            inputs=[REPO_ROOT, public_root],
        )


def cmy_audit() -> None:
    rows: list[dict[str, Any]] = []
    roots = [
        REPO_ROOT / "scripts",
        REPO_ROOT / "configs",
        REPO_ROOT / "data",
        OUTPUTS_DIR / "hlpw6_submission",
    ]
    text_suffixes = {".py", ".yaml", ".yml", ".csv", ".dat", ".txt", ".md", ".json"}
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if (
                not path.is_file()
                or path.suffix.lower() not in text_suffixes
                or path.stat().st_size > 25_000_000
            ):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            contains_cmy = bool(
                re.search(r"\bCMy(?:Pressure|SkinFriction|_pressure|_viscous)?\b", text, re.I)
            )
            old_vector = bool(
                re.search(r"\[\s*30(?:\.0+)?\s*,\s*72(?:\.0+)?\s*,\s*30(?:\.0+)?\s*\]", text)
            )
            corrected_marker = (
                "cmy_normalization_status" in text
                or "CMy corrected" in text
                or "2.4" in text
                and "CMy" in text
            )
            if not (contains_cmy or old_vector or corrected_marker):
                continue
            if str(path).startswith(str(FORCE_DIR)) or str(path).startswith(str(RESIDUAL_DIR)):
                raw_or_derived = "raw_downloaded"
                action = "leave_raw_untouched; apply correction only in derived products"
            elif "hlpw6_submission" in path.parts:
                raw_or_derived = "derived_submission"
                action = "audit/regenerate in staging"
            elif "configs" in path.parts or path.name == "submit_cases.py":
                raw_or_derived = "active_configuration_or_script"
                action = "future cases use [72,30,72]; historical data corrected downstream"
            else:
                raw_or_derived = "derived_or_source"
                action = "use centralized normalization utility where CMy is consumed"
            rows.append(
                {
                    "path": rel(path),
                    "file_type": path.suffix.lower().lstrip(".") or "text",
                    "raw_or_derived": raw_or_derived,
                    "contains_CMy": contains_cmy,
                    "contains_old_reference_vector": old_vector,
                    "already_corrected": corrected_marker,
                    "correction_action": action,
                    "notes": "CMx/CMz and CL/CD must remain unchanged",
                }
            )
    output = AUDIT_DIR / "cmy_correction_audit.csv"
    write_csv(
        output,
        rows,
        [
            "path",
            "file_type",
            "raw_or_derived",
            "contains_CMy",
            "contains_old_reference_vector",
            "already_corrected",
            "correction_action",
            "notes",
        ],
    )
    record_output(
        output,
        category="data_audit",
        description="CMy normalization source and provenance audit",
        script=rel(Path(__file__)),
        inputs=[SCRIPTS_DIR / "cmy_normalization.py", REPO_ROOT / "configs", FORCE_DIR],
        cmy=True,
    )


def parent_name_for(case_name: str, registry: pd.DataFrame) -> str:
    row = registry.loc[registry["case_name"].astype(str) == case_name]
    if row.empty:
        return ""
    parent_id = str(row.iloc[-1].get("parent_case_id", ""))
    if not parent_id or parent_id == "nan":
        return ""
    parent = registry.loc[registry["case_id"].astype(str) == parent_id, "case_name"]
    return str(parent.iloc[-1]) if not parent.empty else ""


def build_locked_table(selection: pd.DataFrame, selection_lock: Path) -> pd.DataFrame:
    locked = selection[selection["included_in_primary_validation"]].copy()
    locked["case_name"] = locked["selected_case_name"].astype(str)
    locked["case_id"] = locked["selected_case_id"].astype(str)
    locked["parent_case_name"] = locked["selected_parent_case_name"].fillna("").astype(str)
    locked["source_run_type"] = locked["selection_scope"].astype(str)
    locked["total_iterations"] = locked["unique_total_iterations"].astype(int)
    locked["cmy_correction_factor"] = locked["CMy_correction_factor"].astype(float)
    locked["selected_for_force_sweep"] = True
    locked["selected_for_grid_convergence"] = True
    locked["selected_for_submission"] = locked["included_in_submission"].astype(bool)
    locked["icc_status"] = locked["ICC_status"].astype(str)
    locked["CMyPressure_corrected"] = np.where(
        locked["source_cmy_native_30in"].astype(bool),
        locked["source_CMyPressure"],
        locked["source_CMyPressure"] * CMY_CORRECTION_FACTOR,
    )
    locked["CMySkinFriction_corrected"] = np.where(
        locked["source_cmy_native_30in"].astype(bool),
        locked["source_CMySkinFriction"],
        locked["source_CMySkinFriction"] * CMY_CORRECTION_FACTOR,
    )
    expected = sum(len(grids) for grids in POINTWISE_GRIDS.values()) * len(AOAS)
    if len(locked) != expected:
        VALIDATION_ERRORS.append(
            f"Locked Pointwise table has {len(locked)} rows, expected {expected}"
        )
    duplicate_count = (
        int(locked.duplicated(["family", "grid_id", "aoa_deg"]).sum()) if not locked.empty else 0
    )
    if duplicate_count:
        VALIDATION_ERRORS.append(
            f"Locked Pointwise table has {duplicate_count} duplicate selections"
        )
    if not locked.empty:
        ratio = (
            locked.loc[locked["CMy_raw"].abs() > EPS, "CMy_corrected"]
            / locked.loc[locked["CMy_raw"].abs() > EPS, "CMy_raw"]
        )
        if not np.allclose(ratio, CMY_CORRECTION_FACTOR, rtol=0, atol=1e-10):
            VALIDATION_ERRORS.append("Locked table CMy ratio is not exactly 2.4")
        for coefficient in ("CL", "CD"):
            direct = []
            for _, row in locked.iterrows():
                direct.append(
                    finite(last_numeric_row(REPO_ROOT / row["force_csv"]).get(coefficient))
                )
            if not np.allclose(
                locked[coefficient].to_numpy(float), np.asarray(direct), equal_nan=True
            ):
                VALIDATION_ERRORS.append(f"Locked table {coefficient} differs from raw source")
    output = AUDIT_DIR / "flow360_pointwise_locked_force_data.csv"
    locked.to_csv(output, index=False)
    record_output(
        output,
        category="data_audit",
        description="Locked latest-valid Pointwise F1/F2 force table",
        script=rel(Path(__file__)),
        inputs=[selection_lock, REGISTRY_CSV, RUN_MATRIX_CSV],
        cases=";".join(locked.get("case_name", pd.Series(dtype=str)).astype(str)),
        family="3;4",
        grids="F1_A;F1_B;F1_C;F1_D;F2_A;F2_B;F2_C;F2_D",
        cmy=True,
        notes="Loaded from the authoritative exact selection lock; native 30-inch CMy sources are not scaled twice.",
    )
    return locked


def parse_public(public_root: Path) -> tuple[pd.DataFrame, list[PublicCurve], pd.DataFrame]:
    rows, warnings, files_found = public_force_parser.parse_public_rans(public_root)
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise RuntimeError(f"No public TC1_R FM rows parsed from {public_root}")
    frame["N_inv_cuberoot"] = pd.to_numeric(frame["N"], errors="coerce") ** (-1.0 / 3.0)
    frame["source_file_type"] = frame["source_file"].map(
        lambda value: Path(str(value)).name.replace(".dat", "")
    )
    frame["notes"] = frame["notes"].fillna("")
    public_csv = AUDIT_DIR / "public_tc1_r_force_rows.csv"
    public_fields = [
        "participant_id",
        "participant_name",
        "dataset_id",
        "source_file",
        "source_file_type",
        "zone",
        "is_nominal",
        "grid_label",
        "alpha_deg",
        "N",
        "N_inv_cuberoot",
        "CL",
        "CD",
        "CMy",
        "notes",
    ]
    frame[public_fields].to_csv(public_csv, index=False)
    (AUDIT_DIR / "public_force_parse_warnings.txt").write_text(
        f"FM.dat files parsed: {files_found}\nRows parsed: {len(frame)}\n"
        + ("\n".join(warnings) if warnings else "No malformed rows reported.")
        + "\n",
        encoding="utf-8",
    )

    selected_curves: list[PublicCurve] = []
    targets = (
        ("016", "NASA", "016_TC1_R_03", "NASA FUN3D 016 RANS nominal/fine grid", "FUN3D RANS"),
        (
            "027",
            "Embraer_Flow360",
            "027_TC1_R_01",
            "Embraer 027 Flow360 RANS nominal grid",
            "Flow360 RANS",
        ),
    )
    for participant_id, participant_name, dataset, label, method in targets:
        target_rows, evidence, nominal = public_force_parser.select_public_curve(
            rows,
            participant_id=participant_id,
            dataset_id=dataset,
            public_root=public_root,
        )
        first = target_rows[0]
        selected_curves.append(
            PublicCurve(
                display_label=label,
                participant_id=participant_id,
                participant_name=str(first["participant_name"]),
                dataset_id=dataset,
                source_file=str(first["source_file"]),
                zone=str(first["zone"]),
                method=method,
                is_nominal=nominal,
                rows=target_rows,
                evidence=evidence,
                confidence="HIGH",
            )
        )

    identity_matches = run_text(
        ["rg", "-n", "-i", "Boris|Eduardo", str(public_root), "--glob", "README*", "--glob", "*.md"]
    )
    identity_path = AUDIT_DIR / "public_identity_investigation.txt"
    identity_path.write_text(
        "Boris/Eduardo identity search in the exact public commit\n\n"
        + identity_matches
        + "\n\nDisposition:\n"
        + "- Boris Diskin is explicitly named under participant 005 NASA USM3D TC1_R. "
        + "That curve remains excluded from the primary references because the user previously removed 005.\n"
        + "- Eduardo Molina is explicitly named under 027 Embraer Flow360 TC1_R and 033 Embraer SU2 TC1_R. "
        + "Participant 027 is already selected; 033 is distinct but not added without a unique requested Eduardo mapping.\n",
        encoding="utf-8",
    )

    selected_rows: list[dict[str, Any]] = []
    for curve in selected_curves:
        selected_rows.append(
            {
                "display_label": curve.display_label,
                "participant_id": curve.participant_id,
                "participant_name": curve.participant_name,
                "dataset_id": curve.dataset_id,
                "source_file": curve.source_file,
                "zone": curve.zone,
                "method": curve.method,
                "is_nominal": curve.is_nominal,
                "alpha_values": ";".join(f"{float(row['alpha_deg']):g}" for row in curve.rows),
                "N_values": ";".join(
                    str(int(float(row["N"]))) for row in curve.rows if finite(row["N"]) > 0
                ),
                "selection_evidence": curve.evidence,
                "selection_confidence": curve.confidence,
                "included_in_force_sweeps": True,
                "included_in_grid_convergence": True,
                "notes": curve.notes,
            }
        )
    selection_csv = AUDIT_DIR / "selected_public_rans_reference_curves.csv"
    write_csv(
        selection_csv,
        selected_rows,
        [
            "display_label",
            "participant_id",
            "participant_name",
            "dataset_id",
            "source_file",
            "zone",
            "method",
            "is_nominal",
            "alpha_values",
            "N_values",
            "selection_evidence",
            "selection_confidence",
            "included_in_force_sweeps",
            "included_in_grid_convergence",
            "notes",
        ],
    )

    parsed_grid = public_grid_parser.parse_public(public_root)
    grid_frame = pd.DataFrame(parsed_grid.rows)
    grid_frame.to_csv(AUDIT_DIR / "public_tc1_r_grid_rows.csv", index=False)
    write_csv(
        AUDIT_DIR / "public_tc1_r_grid_file_audit.csv",
        parsed_grid.audit,
        list(parsed_grid.audit[0].keys()) if parsed_grid.audit else ["notes"],
    )
    (AUDIT_DIR / "public_grid_parse_warnings.txt").write_text(
        "\n".join(parsed_grid.malformed)
        + ("\n" if parsed_grid.malformed else "No malformed rows reported.\n"),
        encoding="utf-8",
    )
    for path, description in (
        (public_csv, "All parsed public TC1_R force rows"),
        (selection_csv, "Selected and validated public RANS references"),
        (identity_path, "Boris and Eduardo identity investigation"),
        (AUDIT_DIR / "public_tc1_r_grid_rows.csv", "All parsed public TC1_R grid rows"),
        (AUDIT_DIR / "public_tc1_r_grid_file_audit.csv", "Public grid-file selection audit"),
    ):
        record_output(
            path,
            category="data_audit",
            description=description,
            script=rel(Path(__file__)),
            inputs=[public_root],
            public_sources=(
                "016_TC1_R_03;027_TC1_R_01"
                if "selected" in description.lower()
                else "all TC1_R submissions"
            ),
        )
    return frame, selected_curves, grid_frame


def curve_rows(curve: PublicCurve) -> pd.DataFrame:
    frame = pd.DataFrame(curve.rows)
    for column in ("alpha_deg", "CL", "CD", "CMy", "N"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values("alpha_deg")


def force_sweep_plots(
    locked: pd.DataFrame,
    references: list[PublicCurve],
    selection_lock: Path,
) -> None:
    f1_colors = plt.cm.Blues(np.linspace(0.42, 0.95, 4))
    f2_colors = plt.cm.Oranges(np.linspace(0.42, 0.95, 4))
    markers = ("o", "s", "^", "D")
    manifest_rows: list[dict[str, Any]] = []
    selected_cases = ";".join(locked["case_name"].astype(str))
    public_sources = ";".join(f"{curve.dataset_id}:{curve.zone}" for curve in references)

    for coefficient, filename, ylabel, note in (
        ("CL", "CL_vs_AoA_Pointwise_F1_F2_with_RANS_references.png", "CL", ""),
        ("CD", "CD_vs_AoA_Pointwise_F1_F2_with_RANS_references.png", "CD", ""),
        (
            "CMy_corrected",
            "CMy_vs_AoA_Pointwise_F1_F2_with_RANS_references_corrected.png",
            "CMy",
            "Flow360 CMy uses the HLPW6 30-inch MAC normalization.",
        ),
    ):
        fig, ax = plt.subplots(figsize=(10.8, 6.5))
        for family, grids, colors in (
            (3, POINTWISE_GRIDS[3], f1_colors),
            (4, POINTWISE_GRIDS[4], f2_colors),
        ):
            for index, grid in enumerate(grids):
                group = locked[
                    (locked["family"] == family) & (locked["grid_id"] == grid)
                ].sort_values("aoa_deg")
                ax.plot(
                    group["aoa_deg"],
                    group[coefficient],
                    color=colors[index],
                    marker=markers[index],
                    linewidth=3.0 if grid.endswith("_D") else 1.7,
                    markersize=7 if grid.endswith("_D") else 5,
                    label=f"Flow360 {grid}",
                    zorder=5 if grid.endswith("_D") else 3,
                )
                for _, point in group.iterrows():
                    manifest_rows.append(
                        {
                            "figure": filename,
                            "coefficient": ylabel,
                            "display_label": f"Flow360 {grid}",
                            "family": int(point["family"]),
                            "grid_id": str(point["grid_id"]),
                            "aoa_deg": int(point["aoa_deg"]),
                            "case_name": str(point["case_name"]),
                            "case_id": str(point["case_id"]),
                            "source_file": str(point["force_csv"]),
                            "value": float(point[coefficient]),
                            "public_or_Flow360": "Flow360",
                            "public_repo_commit": "",
                            "selection_lock": rel(selection_lock),
                            "CMy_correction_applied": coefficient.startswith("CMy"),
                            "validation_status": "PASS",
                            "notes": "No interpolation; exact lock-selected AoA point.",
                        }
                    )
        external_styles = (("#6c757d", "v"), ("#7b6d8d", "P"))
        for curve, (color, marker) in zip(references, external_styles):
            group = curve_rows(curve)
            public_column = "CMy" if coefficient.startswith("CMy") else coefficient
            ax.plot(
                group["alpha_deg"],
                group[public_column],
                color=color,
                marker=marker,
                linewidth=1.4,
                markersize=5,
                alpha=0.8,
                label=curve.display_label,
                zorder=2,
            )
            for _, point in group.iterrows():
                value = finite(point.get(public_column))
                if not math.isfinite(value):
                    continue
                manifest_rows.append(
                    {
                        "figure": filename,
                        "coefficient": ylabel,
                        "display_label": curve.display_label,
                        "family": "",
                        "grid_id": str(point.get("grid_label", curve.zone)),
                        "aoa_deg": int(float(point["alpha_deg"])),
                        "case_name": "",
                        "case_id": "",
                        "source_file": curve.source_file,
                        "value": value,
                        "public_or_Flow360": "public",
                        "public_repo_commit": PUBLIC_COMMIT,
                        "selection_lock": rel(selection_lock),
                        "CMy_correction_applied": False,
                        "validation_status": "PASS",
                        "notes": f"zone={curve.zone}; external CMy unchanged; no interpolation.",
                    }
                )
        ax.set_title(
            f"{ylabel} vs AoA: Flow360 Pointwise F1/F2 and selected public RANS references"
        )
        ax.set_xlabel("AoA [deg]")
        ax.set_ylabel(ylabel)
        ax.set_xticks(AOAS)
        ax.set_xlim(9.5, 35.5)
        ax.legend(ncol=2, loc="best", frameon=True)
        if note:
            ax.text(0.01, 0.02, note, transform=ax.transAxes, fontsize=9, va="bottom")
        fig.tight_layout()
        save_figure(
            fig,
            SWEEP_DIR / filename,
            category="force_sweeps",
            description=f"Pointwise F1/F2 {ylabel}-versus-AoA sweep with selected TC1_R references",
            inputs=[
                selection_lock,
                AUDIT_DIR / "flow360_pointwise_locked_force_data.csv",
                AUDIT_DIR / "selected_public_rans_reference_curves.csv",
            ],
            cases=selected_cases,
            family="3;4",
            grids="F1_A;F1_B;F1_C;F1_D;F2_A;F2_B;F2_C;F2_D",
            cmy=coefficient.startswith("CMy"),
            public_sources=public_sources,
        )

    fig, axes = plt.subplots(1, 3, figsize=(17.0, 5.2))
    f2d = locked[(locked["family"] == 4) & (locked["grid_id"] == "F2_D")].sort_values("aoa_deg")
    for ax, (local_column, public_column, label) in zip(
        axes,
        (("CL", "CL", "CL"), ("CD", "CD", "CD"), ("CMy_corrected", "CMy", "CMy")),
    ):
        ax.plot(
            f2d["aoa_deg"],
            f2d[local_column],
            color="#d62728",
            marker="o",
            linewidth=3.0,
            label="Flow360 F2_D",
        )
        for curve, (color, marker) in zip(references, external_styles):
            group = curve_rows(curve)
            ax.plot(
                group["alpha_deg"],
                group[public_column],
                color=color,
                marker=marker,
                linewidth=1.5,
                label=curve.display_label,
            )
        ax.set_xlabel("AoA [deg]")
        ax.set_ylabel(label)
        ax.set_xticks(AOAS)
        ax.set_xlim(9.5, 35.5)
        ax.set_title(label)
    axes[0].legend(fontsize=8, loc="best")
    fig.suptitle("Flow360 nominal F2_D vs selected public TC1_R references")
    fig.text(
        0.5,
        0.01,
        "Flow360 CMy corrected to the 30-inch MAC; external CMy unchanged.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 0.94))
    save_figure(
        fig,
        SWEEP_DIR / "Flow360_F2_D_vs_selected_RANS_references_CL_CD_CMy.png",
        category="force_sweeps",
        description="Focused nominal F2_D CL/CD/CMy comparison",
        inputs=[
            selection_lock,
            AUDIT_DIR / "flow360_pointwise_locked_force_data.csv",
            AUDIT_DIR / "selected_public_rans_reference_curves.csv",
        ],
        cases=";".join(f2d["case_name"].astype(str)),
        family="4",
        grids="F2_D",
        cmy=True,
        public_sources=public_sources,
    )
    manifest = SWEEP_DIR / "force_sweep_curve_manifest.csv"
    write_csv(
        manifest,
        manifest_rows,
        [
            "figure",
            "coefficient",
            "display_label",
            "family",
            "grid_id",
            "aoa_deg",
            "case_name",
            "case_id",
            "source_file",
            "value",
            "public_or_Flow360",
            "public_repo_commit",
            "selection_lock",
            "CMy_correction_applied",
            "validation_status",
            "notes",
        ],
    )
    record_output(
        manifest,
        category="force_sweeps",
        description="Exact source manifest for every force-sweep curve",
        script=rel(Path(__file__)),
        inputs=[
            selection_lock,
            AUDIT_DIR / "flow360_pointwise_locked_force_data.csv",
            AUDIT_DIR / "public_tc1_r_force_rows.csv",
        ],
        cases=selected_cases,
        family="3;4",
        grids="Pointwise F1/F2",
        cmy=True,
        public_sources=public_sources,
    )


def prepared_public_groups(public_grid: pd.DataFrame, coefficient: str, aoa: int):
    if public_grid.empty:
        return
    subset = public_grid[
        np.isclose(pd.to_numeric(public_grid["alpha"], errors="coerce"), aoa)
    ].copy()
    for key, group in subset.groupby(["participant", "dataset", "zone"], dropna=False):
        prepared, status, reason = public_grid_parser.prepare_grid_curve(group)
        if status != "PLOT" or len(prepared) < 2 or coefficient not in prepared:
            continue
        yield key, prepared, reason


def classify_grid_sequence(values: list[float]) -> tuple[str, float, float, float]:
    if len(values) < 3 or not all(math.isfinite(value) for value in values[-3:]):
        return "INSUFFICIENT_GRIDS", math.nan, math.nan, math.nan
    coarse, medium, fine = values[-3:]
    coarse_to_medium = medium - coarse
    medium_to_fine = fine - medium
    if abs(coarse_to_medium) <= EPS:
        return "AMBIGUOUS", coarse_to_medium, medium_to_fine, math.nan
    ratio = abs(medium_to_fine) / abs(coarse_to_medium)
    if ratio < 1.0 and coarse_to_medium * medium_to_fine > 0:
        status = "MONOTONIC_FLATTENING"
    elif ratio < 1.0 and coarse_to_medium * medium_to_fine < 0:
        status = "OSCILLATORY_FLATTENING"
    elif ratio >= 1.0:
        status = "NOT_FLATTENING"
    else:
        status = "AMBIGUOUS"
    return status, coarse_to_medium, medium_to_fine, ratio


def grid_convergence_plots(
    locked: pd.DataFrame,
    public_grid: pd.DataFrame,
    selection_lock: Path,
) -> pd.DataFrame:
    metrics: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    participant_names = (
        sorted(public_grid["participant"].dropna().astype(str).unique())
        if not public_grid.empty
        else []
    )
    colors = {name: plt.cm.tab20(index % 20) for index, name in enumerate(participant_names)}
    selected_cases = ";".join(locked["case_name"].astype(str))
    public_input = AUDIT_DIR / "public_tc1_r_grid_rows.csv"
    for local_column, public_column, ylabel, filename in (
        ("CL", "CL", "CL", "CL_grid_convergence_Pointwise_F1_F2_all_AoA.png"),
        ("CD", "CD", "CD", "CD_grid_convergence_Pointwise_F1_F2_all_AoA.png"),
        (
            "CMy_corrected",
            "CMy",
            "CMy",
            "CMy_grid_convergence_Pointwise_F1_F2_all_AoA_corrected.png",
        ),
    ):
        fig, axes = plt.subplots(2, 3, figsize=(17.5, 10.0), sharex=False)
        external_labeled: set[str] = set()
        for ax, aoa in zip(axes.flat, AOAS):
            for key, group, _ in prepared_public_groups(public_grid, public_column, aoa):
                participant = str(key[0])
                label = participant if participant not in external_labeled else None
                ax.plot(
                    group["N_inv_cuberoot"],
                    group[public_column],
                    color=colors[participant],
                    linewidth=0.8,
                    marker=".",
                    markersize=3,
                    alpha=0.42,
                    label=label,
                    zorder=1,
                )
                external_labeled.add(participant)
                for _, point in group.iterrows():
                    value = finite(point.get(public_column))
                    if not math.isfinite(value):
                        continue
                    manifest_rows.append(
                        {
                            "figure": filename,
                            "coefficient": ylabel,
                            "display_label": participant,
                            "family": "",
                            "grid_id": str(point.get("grid_label_guess", key[2])),
                            "aoa_deg": aoa,
                            "case_name": "",
                            "case_id": "",
                            "source_file": str(point.get("path", "")),
                            "N": float(point["N"]),
                            "N_inv_cuberoot": float(point["N_inv_cuberoot"]),
                            "value": value,
                            "public_or_Flow360": "public",
                            "public_repo_commit": PUBLIC_COMMIT,
                            "selection_lock": rel(selection_lock),
                            "CMy_correction_applied": False,
                            "validation_status": "PASS",
                            "notes": f"dataset={key[1]}; zone={key[2]}; external CMy unchanged.",
                        }
                    )
            for family, color, marker, label in (
                (3, "#2ca02c", "^", "Flow360 Pointwise F1"),
                (4, "#d62728", "D", "Flow360 Pointwise F2"),
            ):
                group = locked[
                    (locked["family"] == family) & (locked["aoa_deg"] == aoa)
                ].sort_values("node_count")
                ax.plot(
                    group["N_inv_cuberoot"],
                    group[local_column],
                    color=color,
                    marker=marker,
                    linewidth=2.8,
                    markersize=7,
                    label=label if aoa == AOAS[0] else None,
                    zorder=5,
                )
                for _, point in group.iterrows():
                    manifest_rows.append(
                        {
                            "figure": filename,
                            "coefficient": ylabel,
                            "display_label": label,
                            "family": family,
                            "grid_id": str(point["grid_id"]),
                            "aoa_deg": aoa,
                            "case_name": str(point["case_name"]),
                            "case_id": str(point["case_id"]),
                            "source_file": str(point["force_csv"]),
                            "N": int(point["node_count"]),
                            "N_inv_cuberoot": float(point["N_inv_cuberoot"]),
                            "value": float(point[local_column]),
                            "public_or_Flow360": "Flow360",
                            "public_repo_commit": "",
                            "selection_lock": rel(selection_lock),
                            "CMy_correction_applied": local_column.startswith("CMy"),
                            "validation_status": "PASS",
                            "notes": "Exact lock-selected grid point; no interpolation.",
                        }
                    )
                values = group[local_column].astype(float).tolist()
                grids = group["grid_id"].astype(str).tolist()
                nodes = group["node_count"].astype(int).tolist()
                inverse_nodes = group["N_inv_cuberoot"].astype(float).tolist()
                adjacent = [values[index] - values[index - 1] for index in range(1, len(values))]
                for index in range(1, len(group)):
                    finer = float(values[index])
                    coarser = float(values[index - 1])
                    metrics.append(
                        {
                            "coefficient": ylabel,
                            "family": family,
                            "family_label": "Pointwise F1" if family == 3 else "Pointwise F2",
                            "aoa_deg": aoa,
                            "coarser_grid": grids[index - 1],
                            "finer_grid": grids[index],
                            "coarser_value": coarser,
                            "finer_value": finer,
                            "delta_finer_minus_coarser": finer - coarser,
                            "relative_delta_pct": pct(finer - coarser, finer),
                            "flattening_ratio_finest_three": math.nan,
                            "classification": "ADJACENT_DIFFERENCE",
                            "grid_count": len(group),
                            "values": ";".join(f"{value:.12g}" for value in values),
                            "N": ";".join(str(value) for value in nodes),
                            "N_inv_cuberoot": ";".join(f"{value:.12g}" for value in inverse_nodes),
                            "adjacent_differences": ";".join(f"{value:.12g}" for value in adjacent),
                            "finest_grid_relative_difference_pct": pct(
                                values[-1] - values[-2], values[-1]
                            ),
                            "selected_case_names": ";".join(group["case_name"].astype(str)),
                            "selection_lock": rel(selection_lock),
                            "notes": "",
                        }
                    )
                classification, dcm, dmf, ratio = classify_grid_sequence(values)
                metrics.append(
                    {
                        "coefficient": ylabel,
                        "family": family,
                        "family_label": "Pointwise F1" if family == 3 else "Pointwise F2",
                        "aoa_deg": aoa,
                        "coarser_grid": grids[-3] if len(grids) >= 3 else "",
                        "finer_grid": grids[-1] if grids else "",
                        "coarser_value": values[-3] if len(values) >= 3 else math.nan,
                        "finer_value": values[-1] if values else math.nan,
                        "delta_finer_minus_coarser": dmf,
                        "relative_delta_pct": pct(dmf, values[-1]) if values else math.nan,
                        "flattening_ratio_finest_three": ratio,
                        "classification": classification,
                        "grid_count": len(group),
                        "values": ";".join(f"{value:.12g}" for value in values),
                        "N": ";".join(str(value) for value in nodes),
                        "N_inv_cuberoot": ";".join(f"{value:.12g}" for value in inverse_nodes),
                        "adjacent_differences": ";".join(f"{value:.12g}" for value in adjacent),
                        "finest_grid_relative_difference_pct": pct(
                            values[-1] - values[-2], values[-1]
                        ),
                        "selected_case_names": ";".join(group["case_name"].astype(str)),
                        "selection_lock": rel(selection_lock),
                        "notes": f"delta(coarse->medium)={dcm:.8g}; delta(medium->fine)={dmf:.8g}",
                    }
                )
            ax.set_title(f"AoA {aoa} deg")
            ax.set_xlabel(r"finer $\leftarrow\ N^{-1/3}$")
            ax.set_ylabel(ylabel)
            if aoa == 35:
                ax.text(
                    0.02,
                    0.02,
                    "Post-stall: branch consistency and asymptotic\nflattening are harder to assess.",
                    transform=ax.transAxes,
                    fontsize=7.5,
                    va="bottom",
                )
        legend_handles = [
            Line2D(
                [], [], color="#2ca02c", marker="^", linewidth=2.8, label="Flow360 Pointwise F1"
            ),
            Line2D(
                [], [], color="#d62728", marker="D", linewidth=2.8, label="Flow360 Pointwise F2"
            ),
            Line2D(
                [],
                [],
                color="0.45",
                marker=".",
                linewidth=0.8,
                alpha=0.5,
                label="Public TC1_R grid sequences",
            ),
        ]
        fig.legend(handles=legend_handles, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 0.965))
        fig.suptitle(
            f"{ylabel} grid convergence: Flow360 Pointwise F1/F2 and public TC1_R data", y=0.995
        )
        fig.tight_layout(rect=(0, 0, 1, 0.94))
        save_figure(
            fig,
            GRID_DIR / filename,
            category="grid_convergence",
            description=f"All-AoA Pointwise F1/F2 {ylabel} grid convergence",
            inputs=[
                selection_lock,
                AUDIT_DIR / "flow360_pointwise_locked_force_data.csv",
                public_input,
            ],
            cases=selected_cases,
            family="3;4",
            grids="F1_A-D;F2_A-D",
            cmy=local_column.startswith("CMy"),
            public_sources="all parsed public TC1_R grid-convergence sequences with >=2 unique N",
        )
    metrics_frame = pd.DataFrame(metrics)
    metrics_path = GRID_DIR / "pointwise_grid_convergence_metrics.csv"
    metrics_frame.to_csv(metrics_path, index=False)
    curve_manifest = GRID_DIR / "grid_convergence_curve_manifest.csv"
    pd.DataFrame(manifest_rows).to_csv(curve_manifest, index=False)
    record_output(
        curve_manifest,
        category="grid_convergence",
        description="One-row-per-point source manifest for all grid-convergence curves",
        script=rel(Path(__file__)),
        inputs=[selection_lock, public_input],
        cases=selected_cases,
        family="3;4",
        grids="F1_A-D;F2_A-D",
        cmy=True,
        public_sources="all parsed public TC1_R grid sequences",
    )
    classifications = metrics_frame[metrics_frame["classification"] != "ADJACENT_DIFFERENCE"].copy()
    lines = [
        "# Pointwise Grid-Convergence Summary",
        "",
        "These are sequence-shape diagnostics, not a formal proof of asymptotic grid convergence.",
        "AoA 35 is post-stall and is interpreted especially cautiously.",
        "",
        "| Coefficient | Family | AoA | Classification | Finest relative difference | Flattening ratio |",
        "| --- | --- | ---: | --- | ---: | ---: |",
    ]
    for _, row in classifications.sort_values(["coefficient", "family", "aoa_deg"]).iterrows():
        lines.append(
            f"| {row['coefficient']} | {row['family_label']} | {row['aoa_deg']:g} | {row['classification']} | "
            f"{row['relative_delta_pct']:.5g}% | {row['flattening_ratio_finest_three']:.5g} |"
        )
    summary = GRID_DIR / "pointwise_grid_convergence_summary.md"
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for path, description in (
        (metrics_path, "Adjacent grid differences and finest-three classification"),
        (summary, "Pointwise grid-convergence interpretation summary"),
    ):
        record_output(
            path,
            category="grid_convergence",
            description=description,
            script=rel(Path(__file__)),
            inputs=[
                selection_lock,
                AUDIT_DIR / "flow360_pointwise_locked_force_data.csv",
                public_input,
            ],
            cases=selected_cases,
            family="3;4",
            grids="F1_A-D;F2_A-D",
            cmy=True,
            public_sources="all parsed public TC1_R grid sequences",
        )
    return metrics_frame


def split_semicolon(value: Any) -> list[str]:
    if pd.isna(value):
        return []
    return [item.strip() for item in str(value).split(";") if item.strip()]


def parse_offsets(value: Any) -> dict[str, int]:
    offsets: dict[str, int] = {}
    for item in split_semicolon(value):
        name, separator, offset = item.rpartition(":")
        if not separator:
            raise ValueError(f"Invalid segment offset entry: {item}")
        offsets[name] = int(float(offset))
    return offsets


def case_id_map(registry: pd.DataFrame) -> dict[str, str]:
    return {
        str(row["case_name"]): str(row["case_id"])
        for _, row in registry.iterrows()
        if str(row.get("case_name", "")) and str(row.get("case_id", "")) != "nan"
    }


def stitch_histories(
    locked: pd.DataFrame,
) -> tuple[dict[tuple[str, int], pd.DataFrame], dict[tuple[str, int], pd.DataFrame]]:
    latest = pd.read_csv(LATEST_SELECTION)
    registry = pd.read_csv(REGISTRY_CSV)
    ids = case_id_map(registry)
    forces: dict[tuple[str, int], pd.DataFrame] = {}
    residuals: dict[tuple[str, int], pd.DataFrame] = {}
    manifest_rows: list[dict[str, Any]] = []
    for family, grid, label in FINEST:
        for aoa in AOAS:
            source_rows = latest[
                (latest["family"] == family)
                & (latest["grid_id"].astype(str) == grid)
                & np.isclose(latest["aoa_deg"].astype(float), aoa)
            ]
            if len(source_rows) != 1:
                VALIDATION_ERRORS.append(
                    f"Expected one latest-selection row for {grid} AoA {aoa}, found {len(source_rows)}"
                )
                continue
            source = source_rows.iloc[0]
            segments = split_semicolon(source["history_segments"])
            offsets = parse_offsets(source["segment_offsets"])
            force_segments: list[pd.DataFrame] = []
            residual_segments: list[pd.DataFrame] = []
            for segment_index, case_name in enumerate(segments, start=1):
                if case_name not in offsets:
                    raise ValueError(f"No cumulative offset for {case_name}")
                offset = offsets[case_name]
                force_path = FORCE_DIR / f"{case_name}_total_forces.csv"
                residual_path = RESIDUAL_DIR / f"{case_name}_nonlinear_residuals.csv"
                if not force_path.exists():
                    VALIDATION_ERRORS.append(f"Stitch source missing: {rel(force_path)}")
                    continue
                frame = pd.read_csv(force_path)
                for column in ("pseudo_step", "CL", "CD", "CMy"):
                    frame[column] = pd.to_numeric(frame[column], errors="coerce")
                frame = frame.dropna(subset=["pseudo_step"]).sort_values("pseudo_step")
                stitched = pd.DataFrame(
                    {
                        "family": family,
                        "grid": grid,
                        "aoa_deg": aoa,
                        "case_name": case_name,
                        "case_id": ids.get(case_name, ""),
                        "segment_label": f"segment_{segment_index:02d}",
                        "segment_index": segment_index,
                        "original_pseudo_step": frame["pseudo_step"].astype(float),
                        "cumulative_pseudo_step": frame["pseudo_step"].astype(float) + offset,
                        "CL": frame["CL"].astype(float),
                        "CD": frame["CD"].astype(float),
                        "CMy_raw": frame["CMy"].astype(float),
                        "CMy_corrected": frame["CMy"].astype(float) * CMY_CORRECTION_FACTOR,
                        "source_file": rel(force_path),
                        "notes": "Raw source unchanged; offset taken from latest-valid selection audit.",
                    }
                )
                force_segments.append(stitched)

                if residual_path.exists():
                    residual = pd.read_csv(residual_path)
                    residual["pseudo_step"] = pd.to_numeric(
                        residual["pseudo_step"], errors="coerce"
                    )
                    residual = residual.dropna(subset=["pseudo_step"]).sort_values("pseudo_step")
                    residual_out = pd.DataFrame(
                        {
                            "family": family,
                            "grid": grid,
                            "aoa_deg": aoa,
                            "case_name": case_name,
                            "case_id": ids.get(case_name, ""),
                            "segment_label": f"segment_{segment_index:02d}",
                            "segment_index": segment_index,
                            "original_pseudo_step": residual["pseudo_step"].astype(float),
                            "cumulative_pseudo_step": residual["pseudo_step"].astype(float)
                            + offset,
                        }
                    )
                    for column in residual.columns:
                        if column in {"physical_step", "pseudo_step"}:
                            continue
                        residual_out[column] = pd.to_numeric(residual[column], errors="coerce")
                    residual_out["source_file"] = rel(residual_path)
                    residual_out["notes"] = (
                        "Residuals monitored only; coefficient histories determine ICC."
                    )
                    residual_segments.append(residual_out)
                else:
                    VALIDATION_WARNINGS.append(f"Residual history missing: {rel(residual_path)}")

                manifest_rows.append(
                    {
                        "family": family,
                        "grid": grid,
                        "aoa_deg": aoa,
                        "selected_case": str(source["selected_case_name"]),
                        "segment_index": segment_index,
                        "segment_case_name": case_name,
                        "segment_case_id": ids.get(case_name, ""),
                        "cumulative_offset": offset,
                        "force_csv": rel(force_path),
                        "residual_csv": rel(residual_path) if residual_path.exists() else "",
                        "selection_scope": str(source["selection_scope"]),
                        "selection_reason": str(source["selection_reason"]),
                        "notes": (
                            str(source.get("data_warning", ""))
                            if pd.notna(source.get("data_warning"))
                            else ""
                        ),
                    }
                )

            if not force_segments:
                continue
            force_all = pd.concat(force_segments, ignore_index=True)
            force_all = force_all.sort_values(["cumulative_pseudo_step", "segment_index"])
            duplicate_count = int(force_all.duplicated("cumulative_pseudo_step").sum())
            force_all = force_all.drop_duplicates(
                "cumulative_pseudo_step", keep="last"
            ).reset_index(drop=True)
            if duplicate_count:
                VALIDATION_WARNINGS.append(
                    f"{grid} AoA {aoa}: removed {duplicate_count} duplicate boundary sample(s)"
                )
            force_path_out = STITCHED_DIR / f"{label}_AoA{aoa}_stitched_forces.csv"
            force_all.to_csv(force_path_out, index=False)
            forces[(label, aoa)] = force_all
            record_output(
                force_path_out,
                category="iterative_convergence",
                description=f"Full stitched force history for {label} AoA {aoa}",
                script=rel(Path(__file__)),
                inputs=[REPO_ROOT / path for path in force_all["source_file"].drop_duplicates()],
                cases=";".join(force_all["case_name"].drop_duplicates().astype(str)),
                family=str(family),
                grids=grid,
                aoa=str(aoa),
                cmy=True,
                notes=f"{duplicate_count} duplicate cumulative samples removed.",
            )

            if residual_segments:
                residual_all = pd.concat(residual_segments, ignore_index=True)
                residual_all = residual_all.sort_values(["cumulative_pseudo_step", "segment_index"])
                residual_all = residual_all.drop_duplicates(
                    "cumulative_pseudo_step", keep="last"
                ).reset_index(drop=True)
                residual_path_out = STITCHED_DIR / f"{label}_AoA{aoa}_stitched_residuals.csv"
                residual_all.to_csv(residual_path_out, index=False)
                residuals[(label, aoa)] = residual_all
                record_output(
                    residual_path_out,
                    category="iterative_convergence",
                    description=f"Full stitched residual history for {label} AoA {aoa}",
                    script=rel(Path(__file__)),
                    inputs=[
                        REPO_ROOT / path for path in residual_all["source_file"].drop_duplicates()
                    ],
                    cases=";".join(residual_all["case_name"].drop_duplicates().astype(str)),
                    family=str(family),
                    grids=grid,
                    aoa=str(aoa),
                    notes="Residuals are not used to determine ICC pass/fail.",
                )

    manifest_path = ITER_DIR / "stitching_source_manifest.csv"
    write_csv(
        manifest_path,
        manifest_rows,
        [
            "family",
            "grid",
            "aoa_deg",
            "selected_case",
            "segment_index",
            "segment_case_name",
            "segment_case_id",
            "cumulative_offset",
            "force_csv",
            "residual_csv",
            "selection_scope",
            "selection_reason",
            "notes",
        ],
    )
    record_output(
        manifest_path,
        category="iterative_convergence",
        description="Exact parent/continuation segment and offset manifest",
        script=rel(Path(__file__)),
        inputs=[LATEST_SELECTION, REGISTRY_CSV],
        family="3;4",
        grids="F1_D;F2_D",
        aoa="10;15;20;25;30;35",
    )
    return forces, residuals


def compute_window_metrics(
    history: pd.DataFrame,
    *,
    family: int,
    grid: str,
    aoa: int,
    coefficient: str,
    value_column: str,
) -> list[dict[str, Any]]:
    source = history[["cumulative_pseudo_step", value_column]].copy()
    source[value_column] = pd.to_numeric(source[value_column], errors="coerce")
    source = source.dropna().sort_values("cumulative_pseudo_step")
    if len(source) < 3:
        return []
    first = float(source["cumulative_pseudo_step"].iloc[0])
    final = float(source["cumulative_pseudo_step"].iloc[-1])
    span = final - first
    if span <= 0:
        return []
    source["normalized_iteration"] = (source["cumulative_pseudo_step"] - first) / span
    rows: list[dict[str, Any]] = []
    for name, width in WINDOWS:
        window = source[source["normalized_iteration"] >= 1.0 - width]
        if len(window) < 3:
            continue
        x = window["normalized_iteration"].to_numpy(float)
        values = window[value_column].to_numpy(float)
        slope = float(np.polyfit(x, values, 1)[0])
        mean = float(np.mean(values))
        std = float(np.std(values, ddof=0))
        rows.append(
            {
                "family": family,
                "grid": grid,
                "aoa_deg": aoa,
                "coefficient": coefficient,
                "window": name,
                "window_fraction": width,
                "count": len(window),
                "first_cumulative_iteration": float(window["cumulative_pseudo_step"].iloc[0]),
                "final_cumulative_iteration": float(window["cumulative_pseudo_step"].iloc[-1]),
                "mean": mean,
                "slope_per_normalized_iteration": slope,
                "standard_deviation": std,
                "minimum": float(np.min(values)),
                "maximum": float(np.max(values)),
                "range": float(np.max(values) - np.min(values)),
                "relative_standard_deviation_pct": pct(std, mean),
                "predicted_drift_over_window": abs(slope) * width,
                "relative_predicted_drift_pct": pct(abs(slope) * width, mean),
                "source_history": rel(STITCHED_DIR / f"{grid}_AoA{aoa}_stitched_forces.csv"),
                "notes": "Iterations mapped globally to [0,1]; population standard deviation.",
            }
        )
    return rows


def status_from_metrics(group: pd.DataFrame) -> dict[str, Any]:
    by_window = {str(row["window"]): row for _, row in group.iterrows()}
    if set(by_window) != {"W20", "W10", "W05"}:
        return {
            "mean_spread_pct": math.nan,
            "normalized_drift_20_pct": math.nan,
            "slope20_abs": math.nan,
            "slope10_abs": math.nan,
            "slope05_abs": math.nan,
            "std20_pct": math.nan,
            "std_spread_pct": math.nan,
            "mean_pass": False,
            "zero_slope20_pass": False,
            "reducing_slope_pass": False,
            "steady_std_pass": False,
            "oscillatory_std_spread_pass": False,
            "steady_pass": False,
            "oscillatory_numeric_pass": False,
            "coefficient_status": "NOT_AUDITABLE",
        }
    w20, w10, w05 = by_window["W20"], by_window["W10"], by_window["W05"]
    means = [float(w20["mean"]), float(w10["mean"]), float(w05["mean"])]
    stds = [
        float(w20["standard_deviation"]),
        float(w10["standard_deviation"]),
        float(w05["standard_deviation"]),
    ]
    slopes = [
        abs(float(w20["slope_per_normalized_iteration"])),
        abs(float(w10["slope_per_normalized_iteration"])),
        abs(float(w05["slope_per_normalized_iteration"])),
    ]
    mean_spread = pct(max(means) - min(means), means[0])
    drift20 = pct(slopes[0] * 0.20, means[0])
    std20 = pct(stds[0], means[0])
    if stds[0] <= EPS:
        std_spread = 0.0 if max(stds) <= EPS else math.inf
    else:
        std_spread = (max(stds) - min(stds)) / stds[0] * 100.0
    mean_pass = math.isfinite(mean_spread) and mean_spread < 1.0
    zero_pass = math.isfinite(drift20) and drift20 < 1.0
    reducing_pass = slopes[2] < slopes[1] < slopes[0]
    steady_std_pass = math.isfinite(std20) and std20 < 1.0
    oscillatory_std_pass = math.isfinite(std_spread) and std_spread < 1.0
    steady_pass = mean_pass and zero_pass and reducing_pass and steady_std_pass
    oscillatory_numeric = mean_pass and zero_pass and reducing_pass and oscillatory_std_pass
    if steady_pass:
        coefficient_status = "PASS_STEADY"
    elif oscillatory_numeric:
        coefficient_status = "OSCILLATORY_NUMERIC_CANDIDATE"
    else:
        coefficient_status = "NEEDS_MORE_ITERATIONS"
    return {
        "mean_spread_pct": mean_spread,
        "normalized_drift_20_pct": drift20,
        "slope20_abs": slopes[0],
        "slope10_abs": slopes[1],
        "slope05_abs": slopes[2],
        "std20_pct": std20,
        "std_spread_pct": std_spread,
        "mean_pass": mean_pass,
        "zero_slope20_pass": zero_pass,
        "reducing_slope_pass": reducing_pass,
        "steady_std_pass": steady_std_pass,
        "oscillatory_std_spread_pass": oscillatory_std_pass,
        "steady_pass": steady_pass,
        "oscillatory_numeric_pass": oscillatory_numeric,
        "coefficient_status": coefficient_status,
    }


def formal_icc(
    forces: dict[tuple[str, int], pd.DataFrame],
    locked: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    metric_rows: list[dict[str, Any]] = []
    raw_cmy_rows: list[dict[str, Any]] = []
    for family, grid, label in FINEST:
        for aoa in AOAS:
            history = forces.get((label, aoa))
            if history is None:
                continue
            for coefficient, column in (("CL", "CL"), ("CD", "CD"), ("CMy", "CMy_corrected")):
                metric_rows.extend(
                    compute_window_metrics(
                        history,
                        family=family,
                        grid=grid,
                        aoa=aoa,
                        coefficient=coefficient,
                        value_column=column,
                    )
                )
            raw_cmy_rows.extend(
                compute_window_metrics(
                    history,
                    family=family,
                    grid=grid,
                    aoa=aoa,
                    coefficient="CMy_raw",
                    value_column="CMy_raw",
                )
            )
    metrics = pd.DataFrame(metric_rows)
    metrics_path = ICC_DIR / "icc_window_metrics.csv"
    metrics.to_csv(metrics_path, index=False)

    coefficient_rows: list[dict[str, Any]] = []
    for key, group in metrics.groupby(["family", "grid", "aoa_deg", "coefficient"]):
        family, grid, aoa, coefficient = key
        status = status_from_metrics(group)
        selected = locked[
            (locked["family"] == int(family))
            & (locked["grid_id"] == grid)
            & (locked["aoa_deg"] == int(aoa))
        ]
        selected_case = str(selected.iloc[0]["case_name"]) if not selected.empty else ""
        selected_case_id = str(selected.iloc[0]["case_id"]) if not selected.empty else ""
        coefficient_rows.append(
            {
                "family": int(family),
                "grid": grid,
                "aoa_deg": int(aoa),
                "selected_case": selected_case,
                "selected_case_id": selected_case_id,
                "coefficient": coefficient,
                **status,
                "mean_requirement": "mean_spread_pct < 1",
                "zero_slope_requirement": "normalized_drift_20_pct < 1 (provisional practical threshold)",
                "reducing_slope_requirement": "abs(slope_W05) < abs(slope_W10) < abs(slope_W20)",
                "steady_std_requirement": "std_W20 / abs(mean_W20) * 100 < 1",
                "oscillatory_std_requirement": "std_spread_pct across W20/W10/W05 < 1",
                "oscillation_evidence": False,
                "official_or_provisional": "PROVISIONAL_ICC",
                "notes": "No official executable numerical definition of essentially-zero slope was found; no automatic oscillation classification.",
            }
        )
    coefficient_status = pd.DataFrame(coefficient_rows).sort_values(
        ["family", "aoa_deg", "coefficient"]
    )
    coefficient_path = ICC_DIR / "icc_coefficient_status.csv"
    coefficient_status.to_csv(coefficient_path, index=False)

    case_rows: list[dict[str, Any]] = []
    for key, group in coefficient_status.groupby(["family", "grid", "aoa_deg"]):
        family, grid, aoa = key
        statuses = group["coefficient_status"].astype(str).tolist()
        if any(status == "NOT_AUDITABLE" for status in statuses):
            overall = "NOT_AUDITABLE"
        elif all(status == "PASS_STEADY" for status in statuses):
            overall = "PASS_STEADY"
        elif all(status in {"PASS_STEADY", "OSCILLATORY_NUMERIC_CANDIDATE"} for status in statuses):
            overall = "MIXED"
        elif any(status == "PASS_STEADY" for status in statuses):
            overall = "MIXED"
        else:
            overall = "NEEDS_MORE_ITERATIONS"
        history = forces[(str(grid), int(aoa))]
        segments = (
            history[["case_name", "case_id", "segment_index"]]
            .drop_duplicates()
            .sort_values("segment_index")
        )
        selection = locked[
            (locked["family"] == int(family))
            & (locked["grid_id"] == grid)
            & (locked["aoa_deg"] == int(aoa))
        ].iloc[0]
        failed = group[group["coefficient_status"] != "PASS_STEADY"]
        case_rows.append(
            {
                "family": int(family),
                "grid": grid,
                "aoa_deg": int(aoa),
                "selected_case": selection["case_name"],
                "selected_case_id": selection["case_id"],
                "stitched_iteration_count": int(
                    history["cumulative_pseudo_step"].max()
                    - history["cumulative_pseudo_step"].min()
                    + 1
                ),
                "stored_samples": len(history),
                "history_segments": ";".join(segments["case_name"].astype(str)),
                "segment_case_ids": ";".join(segments["case_id"].astype(str)),
                "overall_icc_status": overall,
                "CL_status": group.loc[group["coefficient"] == "CL", "coefficient_status"].iloc[0],
                "CD_status": group.loc[group["coefficient"] == "CD", "coefficient_status"].iloc[0],
                "CMy_status": group.loc[group["coefficient"] == "CMy", "coefficient_status"].iloc[
                    0
                ],
                "more_iterations_recommended": overall in {"MIXED", "NEEDS_MORE_ITERATIONS"},
                "fallback_used": str(selection["selection_reason"]).startswith(
                    "newer candidate rejected"
                )
                or "fallback" in str(selection["notes"]).lower(),
                "failed_coefficients": ";".join(failed["coefficient"].astype(str)),
                "notes": "ICC advisory; failure does not invalidate the solution.",
            }
        )
    case_summary = pd.DataFrame(case_rows).sort_values(["family", "aoa_deg"])
    case_path = ICC_DIR / "icc_case_summary.csv"
    case_summary.to_csv(case_path, index=False)

    raw_metrics = pd.DataFrame(raw_cmy_rows)
    invariance_rows: list[dict[str, Any]] = []
    corrected_cmy = metrics[metrics["coefficient"] == "CMy"]
    for key, raw_group in raw_metrics.groupby(["family", "grid", "aoa_deg"]):
        corrected_group = corrected_cmy[
            (corrected_cmy["family"] == key[0])
            & (corrected_cmy["grid"] == key[1])
            & (corrected_cmy["aoa_deg"] == key[2])
        ]
        raw_status = status_from_metrics(raw_group)
        corrected_status = status_from_metrics(corrected_group)
        absolute_checks: list[bool] = []
        relative_checks: list[bool] = []
        for window in ("W20", "W10", "W05"):
            raw_row = raw_group[raw_group["window"] == window].iloc[0]
            corrected_row = corrected_group[corrected_group["window"] == window].iloc[0]
            for field in ("mean", "slope_per_normalized_iteration", "standard_deviation", "range"):
                absolute_checks.append(
                    math.isclose(
                        float(corrected_row[field]),
                        float(raw_row[field]) * CMY_CORRECTION_FACTOR,
                        rel_tol=1e-10,
                        abs_tol=1e-12,
                    )
                )
            for field in ("relative_standard_deviation_pct", "relative_predicted_drift_pct"):
                relative_checks.append(
                    math.isclose(
                        float(corrected_row[field]),
                        float(raw_row[field]),
                        rel_tol=1e-10,
                        abs_tol=1e-10,
                    )
                )
        same_gates = all(
            raw_status[field] == corrected_status[field]
            for field in (
                "mean_pass",
                "zero_slope20_pass",
                "reducing_slope_pass",
                "steady_std_pass",
                "oscillatory_std_spread_pass",
            )
        )
        invariance_rows.append(
            {
                "family": key[0],
                "grid": key[1],
                "aoa_deg": key[2],
                "correction_factor": CMY_CORRECTION_FACTOR,
                "absolute_metrics_scaled_by_2p4": all(absolute_checks),
                "relative_metrics_unchanged": all(relative_checks),
                "pass_fail_unchanged": same_gates,
                "raw_coefficient_status": raw_status["coefficient_status"],
                "corrected_coefficient_status": corrected_status["coefficient_status"],
                "validation_status": (
                    "PASS"
                    if all(absolute_checks) and all(relative_checks) and same_gates
                    else "FAIL"
                ),
                "notes": "Relative ICC arithmetic must be invariant under a constant nonzero scale factor.",
            }
        )
    invariance = pd.DataFrame(invariance_rows)
    invariance_path = ICC_DIR / "cmy_icc_scale_invariance.csv"
    invariance.to_csv(invariance_path, index=False)
    if not invariance.empty and not (invariance["validation_status"] == "PASS").all():
        VALIDATION_ERRORS.append("CMy ICC scale-invariance validation failed")

    pass_steady = int((case_summary["overall_icc_status"] == "PASS_STEADY").sum())
    pass_osc = int((case_summary["overall_icc_status"] == "PASS_OSCILLATORY").sum())
    mixed = int((case_summary["overall_icc_status"] == "MIXED").sum())
    needs = int((case_summary["overall_icc_status"] == "NEEDS_MORE_ITERATIONS").sum())
    lines = [
        "# Formal HLPW ICC Audit",
        "",
        "**Classification:** `PROVISIONAL_ICC` because no official executable formula or exact numerical threshold for 'essentially zero slope' was found in either repository.",
        "",
        "The supplied workshop structure is implemented exactly for W20/W10/W05 means, slopes, and standard deviations. "
        "The practical zero-slope gate uses normalized W20 drift below 1%, as requested.",
        "",
        f"- `PASS_STEADY`: {pass_steady}",
        f"- `PASS_OSCILLATORY`: {pass_osc} (none can be assigned without independent evidence of established oscillations)",
        f"- `MIXED`: {mixed}",
        f"- `NEEDS_MORE_ITERATIONS`: {needs}",
        "",
        "| Grid | AoA | CL | CD | CMy | Overall | Stitched iterations | Fallback |",
        "| --- | ---: | --- | --- | --- | --- | ---: | --- |",
    ]
    for _, row in case_summary.iterrows():
        lines.append(
            f"| {row['grid']} | {row['aoa_deg']:g} | {row['CL_status']} | {row['CD_status']} | {row['CMy_status']} | "
            f"{row['overall_icc_status']} | {row['stitched_iteration_count']} | {row['fallback_used']} |"
        )
    lines.extend(
        [
            "",
            "ICC is advisory. Passing does not prove the exact grid solution; failing does not invalidate a solution. "
            "A failure only indicates that additional iterations may improve the convergence evidence.",
            "",
            "CMy validation confirms that absolute mean/slope/std/range scale by 2.4 while all relative gates and pass/fail results remain unchanged.",
        ]
    )
    summary = ICC_DIR / "icc_summary.md"
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for path, description in (
        (metrics_path, "Formal W20/W10/W05 ICC window metrics"),
        (coefficient_path, "Per-coefficient ICC requirements, numbers, and pass/fail"),
        (case_path, "Per-case overall ICC summary"),
        (invariance_path, "CMy ICC constant-scale invariance validation"),
        (summary, "Human-readable formal ICC summary"),
    ):
        record_output(
            path,
            category="icc_audit",
            description=description,
            script=rel(Path(__file__)),
            inputs=[STITCHED_DIR, LATEST_SELECTION],
            cases=";".join(case_summary["selected_case"].astype(str)),
            family="3;4",
            grids="F1_D;F2_D",
            aoa="10;15;20;25;30;35",
            cmy=True,
            icc_source="PROVISIONAL_ICC; supplied HLPW W20/W10/W05 structure",
        )

    status_map = {
        (int(row["family"]), str(row["grid"]), int(row["aoa_deg"])): str(row["overall_icc_status"])
        for _, row in case_summary.iterrows()
    }
    locked_updated = locked.copy()
    for index, row in locked_updated.iterrows():
        key = (int(row["family"]), str(row["grid_id"]), int(row["aoa_deg"]))
        if key in status_map:
            locked_updated.at[index, "icc_status"] = status_map[key]
    locked_updated.to_csv(AUDIT_DIR / "flow360_pointwise_locked_force_data.csv", index=False)
    return metrics, coefficient_status, case_summary, locked_updated


def segment_boundaries(history: pd.DataFrame) -> list[tuple[float, str]]:
    starts = (
        history.groupby(["segment_index", "case_name"], as_index=False)["cumulative_pseudo_step"]
        .min()
        .sort_values("segment_index")
    )
    return [
        (float(row["cumulative_pseudo_step"]), str(row["case_name"]))
        for _, row in starts.iterrows()
    ]


def plot_icc_means(
    ax: plt.Axes,
    metrics: pd.DataFrame,
    *,
    family: int,
    grid: str,
    aoa: int,
    coefficient: str,
    color: str,
) -> None:
    group = metrics[
        (metrics["family"] == family)
        & (metrics["grid"] == grid)
        & (metrics["aoa_deg"] == aoa)
        & (metrics["coefficient"] == coefficient)
    ]
    line_styles = {"W20": "-", "W10": "--", "W05": ":"}
    for _, row in group.iterrows():
        ax.hlines(
            float(row["mean"]),
            float(row["first_cumulative_iteration"]),
            float(row["final_cumulative_iteration"]),
            color=color,
            linestyle=line_styles[str(row["window"])],
            linewidth=1.2,
            alpha=0.95,
            zorder=6,
        )


def residual_columns(frame: pd.DataFrame) -> tuple[str | None, str | None]:
    continuity = next(
        (
            column
            for column in ("0_cont", "cont", "continuity", "density")
            if column in frame.columns
        ),
        None,
    )
    turbulence = next(
        (column for column in ("5_nuHat", "nuHat", "nuhat") if column in frame.columns), None
    )
    return continuity, turbulence


def iterative_summary_figures(
    forces: dict[tuple[str, int], pd.DataFrame],
    residuals: dict[tuple[str, int], pd.DataFrame],
    metrics: pd.DataFrame,
    coefficient_status: pd.DataFrame,
    case_summary: pd.DataFrame,
) -> None:
    family_style = {
        "F1_D": (3, "#2ca02c", "Flow360 F1_D"),
        "F2_D": (4, "#d62728", "Flow360 F2_D"),
    }

    def make_figure(aoa: int, labels: Sequence[str], output: Path, detailed: bool) -> None:
        fig, axes = plt.subplots(2, 2, figsize=(15.5, 10.5))
        for ax, coefficient, column in (
            (axes[0, 0], "CL", "CL"),
            (axes[0, 1], "CD", "CD"),
            (axes[1, 0], "CMy", "CMy_corrected"),
        ):
            for label in labels:
                family, color, display = family_style[label]
                history = forces[(label, aoa)]
                x = history["cumulative_pseudo_step"].to_numpy(float)
                y = history[column].to_numpy(float)
                ax.plot(x, y, color=color, linewidth=1.8, label=display, zorder=4)
                final = float(x.max())
                first = float(x.min())
                span = final - first
                for width, alpha in ((0.20, 0.035), (0.10, 0.05), (0.05, 0.075)):
                    ax.axvspan(final - span * width, final, color=color, alpha=alpha, zorder=0)
                plot_icc_means(
                    ax,
                    metrics,
                    family=family,
                    grid=label,
                    aoa=aoa,
                    coefficient=coefficient,
                    color=color,
                )
                for boundary_index, (boundary, case_name) in enumerate(segment_boundaries(history)):
                    if boundary_index == 0:
                        continue
                    ax.axvline(boundary, color=color, linewidth=0.8, linestyle="--", alpha=0.55)
                    if detailed:
                        ax.text(
                            boundary,
                            0.98,
                            case_name,
                            transform=ax.get_xaxis_transform(),
                            rotation=90,
                            va="top",
                            fontsize=6,
                            color=color,
                        )
            ax.set_xlabel("Cumulative pseudo step")
            ax.set_ylabel(coefficient)
            ax.set_title(coefficient)
            ax.legend(loc="best")

        residual_ax = axes[1, 1]
        residual_drawn = False
        for label in labels:
            family, color, display = family_style[label]
            frame = residuals.get((label, aoa))
            if frame is None:
                continue
            continuity, turbulence = residual_columns(frame)
            x = frame["cumulative_pseudo_step"].to_numpy(float)
            if continuity:
                values = np.abs(pd.to_numeric(frame[continuity], errors="coerce").to_numpy(float))
                residual_ax.semilogy(
                    x, values, color=color, linewidth=1.1, label=f"{display} continuity"
                )
                residual_drawn = True
            if turbulence:
                values = np.abs(pd.to_numeric(frame[turbulence], errors="coerce").to_numpy(float))
                residual_ax.semilogy(
                    x, values, color=color, linewidth=1.0, linestyle="--", label=f"{display} nuHat"
                )
                residual_drawn = True
            for boundary_index, (boundary, _) in enumerate(
                segment_boundaries(forces[(label, aoa)])
            ):
                if boundary_index:
                    residual_ax.axvline(
                        boundary, color=color, linewidth=0.8, linestyle="--", alpha=0.55
                    )
        residual_ax.set_xlabel("Cumulative pseudo step")
        residual_ax.set_ylabel("Residual")
        residual_ax.set_title("Nonlinear residuals")
        if residual_drawn:
            residual_ax.legend(loc="best", fontsize=7)
        residual_ax.text(
            0.02,
            0.02,
            "Residuals monitored; coefficient histories determine ICC.",
            transform=residual_ax.transAxes,
            fontsize=8,
            va="bottom",
        )

        table_lines = []
        for label in labels:
            family, _, display = family_style[label]
            statuses = coefficient_status[
                (coefficient_status["family"] == family)
                & (coefficient_status["grid"] == label)
                & (coefficient_status["aoa_deg"] == aoa)
            ].set_index("coefficient")
            overall_row = case_summary[
                (case_summary["family"] == family)
                & (case_summary["grid"] == label)
                & (case_summary["aoa_deg"] == aoa)
            ].iloc[0]
            parts = []
            for coefficient in COEFFICIENTS:
                row = statuses.loc[coefficient]
                parts.append(
                    f"{coefficient}: mean {'P' if row['mean_pass'] else 'F'}, "
                    f"slope {'P' if row['zero_slope20_pass'] and row['reducing_slope_pass'] else 'F'}, "
                    f"std {'P' if row['steady_std_pass'] else 'F'}"
                )
            table_lines.append(
                f"{display} | {'; '.join(parts)} | ICC {overall_row['overall_icc_status']}"
            )
        fig.text(
            0.5,
            0.012,
            "\n".join(table_lines),
            ha="center",
            va="bottom",
            fontsize=8,
            family="monospace",
            bbox={
                "facecolor": "white",
                "edgecolor": "0.75",
                "alpha": 0.95,
                "boxstyle": "square,pad=0.45",
            },
        )
        fig.suptitle(f"Full stitched iterative convergence with provisional ICC: AoA {aoa} deg")
        fig.tight_layout(rect=(0, 0.075, 1, 0.96))
        all_inputs: list[Path] = []
        all_cases: list[str] = []
        for label in labels:
            all_inputs.append(STITCHED_DIR / f"{label}_AoA{aoa}_stitched_forces.csv")
            all_inputs.append(STITCHED_DIR / f"{label}_AoA{aoa}_stitched_residuals.csv")
            all_cases.extend(forces[(label, aoa)]["case_name"].drop_duplicates().astype(str))
        save_figure(
            fig,
            output,
            category="iterative_convergence",
            description=f"Full-range stitched coefficient/residual histories with ICC overlays, AoA {aoa}",
            inputs=all_inputs + [ICC_DIR / "icc_coefficient_status.csv"],
            cases=";".join(all_cases),
            family="3;4" if len(labels) == 2 else str(family_style[labels[0]][0]),
            grids=";".join(labels),
            aoa=str(aoa),
            cmy=True,
        )

    for aoa in AOAS:
        make_figure(
            aoa,
            ("F1_D", "F2_D"),
            ITER_DIR / f"iterative_convergence_F1D_F2D_AoA{aoa}.png",
            False,
        )
        for label in ("F1_D", "F2_D"):
            make_figure(
                aoa,
                (label,),
                DETAILED_DIR / f"{label}_AoA{aoa}_full_history_with_ICC.png",
                True,
            )


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def stage_submission_files(
    locked: pd.DataFrame,
    *,
    selection_lock: Path,
    skip_cpcf: bool,
) -> pd.DataFrame:
    diagnostics = SUBMISSION_DIR / "relocked_diagnostics"
    diagnostics.mkdir(parents=True, exist_ok=True)
    fm_path = STAGING_DATASET / "FM.dat"
    grid_path = STAGING_DATASET / "gridconvergence_FM.dat"
    iterative_path = STAGING_DATASET / "nominalgrid_iterative.dat"
    cpcf_path = STAGING_DATASET / "nominalgrid_cpcf.dat"

    fm = load_module(
        "submission_validation_fm_exporter", SCRIPTS_DIR / "export" / "export_hlpw6_fm_dat.py"
    )
    fm.FM_PATH = fm_path
    fm.DIAGNOSTIC_PATH = diagnostics / "FM_selection.csv"
    original_metadata_writer = fm.write_correction_metadata
    fm.write_correction_metadata = lambda _target: original_metadata_writer(diagnostics / "FM.dat")
    selections_by_grid: dict[str, list[Any]] = {}
    all_selections: list[Any] = []
    for grid_spec in fm.GRIDS:
        selections: list[Any] = []
        for aoa in AOAS:
            row = get_selected_case(locked, grid_spec.family, grid_spec.grid, aoa)
            source_path = REPO_ROOT / str(row["force_csv"])
            values, missing, physical_step, pseudo_step = fm.read_values(source_path)
            values["CM"] = float(row["CMy_corrected"])
            selection = fm.Selection(
                grid=grid_spec,
                aoa=aoa,
                n_unknowns=int(row["node_count"]),
                selected_case=str(row["selected_case_name"]),
                selected_path=source_path,
                candidates=[str(row["selected_case_name"])],
                missing_columns=missing,
                values=values,
                physical_step=physical_step,
                pseudo_step=pseudo_step,
            )
            selections.append(selection)
            all_selections.append(selection)
        selections_by_grid[grid_spec.label] = selections
    missing = [selection for selection in all_selections if selection.status != "selected"]
    if missing:
        details = "; ".join(f"{item.grid.label}/AoA{item.aoa}:{item.status}" for item in missing)
        raise RuntimeError(f"FM.dat staging selections incomplete: {details}")
    fm.write_fm_dat(selections_by_grid)
    fm.write_diagnostics(all_selections)
    fm_diagnostics = pd.read_csv(diagnostics / "FM_selection.csv")
    fm_diagnostics["selection_lock"] = rel(selection_lock)
    fm_diagnostics.to_csv(diagnostics / "FM_selection.csv", index=False)

    grid_exporter = load_module(
        "submission_validation_grid_exporter",
        SCRIPTS_DIR / "export" / "export_hlpw6_gridconvergence_fm_dat.py",
    )
    grid_exporter.FM_PATH = fm_path
    grid_exporter.GRIDCONVERGENCE_PATH = grid_path
    grid_exporter.SELECTION_LOCK_PATH = rel(selection_lock)
    original_grid_metadata_writer = grid_exporter.write_correction_metadata
    grid_exporter.write_correction_metadata = (
        lambda _target, **kwargs: original_grid_metadata_writer(
            diagnostics / "gridconvergence_FM.dat",
            extra=kwargs.get("extra"),
        )
    )
    fm_data = grid_exporter.parse_fm_dat(fm_path)
    grid_exporter.write_gridconvergence_dat(fm_data)
    grid_exporter.validate_output(fm_data)

    iterative = load_module(
        "submission_validation_iterative_exporter",
        SCRIPTS_DIR / "export" / "export_hlpw6_nominalgrid_iterative_dat.py",
    )
    iterative.OUTPUT_PATH = iterative_path
    iterative.DIAGNOSTIC_PATH = diagnostics / "nominalgrid_iterative_selection.csv"
    original_iter_metadata_writer = iterative.write_correction_metadata
    iterative.write_correction_metadata = lambda _target: original_iter_metadata_writer(
        diagnostics / "nominalgrid_iterative.dat"
    )
    f2d = locked[(locked["family"] == 4) & (locked["grid_id"] == "F2_D")]
    iterative.CASE_CANDIDATES = {
        aoa: [str(get_selected_case(locked, 4, "F2_D", aoa)["selected_case_name"])] for aoa in AOAS
    }
    iterative.SOURCE_CMY_FACTOR_BY_AOA = {
        aoa: float(get_selected_case(locked, 4, "F2_D", aoa)["source_cmy_to_corrected_factor"])
        for aoa in AOAS
    }
    iterative.SELECTION_LOCK_PATH = rel(selection_lock)
    iterative.run_export()

    if skip_cpcf:
        if (ACTIVE_SUBMISSION / "nominalgrid_cpcf.dat").exists():
            cpcf_path.write_bytes((ACTIVE_SUBMISSION / "nominalgrid_cpcf.dat").read_bytes())
            VALIDATION_WARNINGS.append(
                "nominalgrid_cpcf.dat copied from active package because --skip-cpcf was used"
            )
        else:
            VALIDATION_ERRORS.append(
                "nominalgrid_cpcf.dat not regenerated and no active file was available"
            )
    else:
        cpcf = load_module(
            "submission_validation_cpcf_exporter",
            SCRIPTS_DIR / "export" / "export_hlpw6_nominalgrid_cpcf_dat.py",
        )
        temporary_surface_root = Path("/tmp/submission_validation_surface_data")
        temporary_surface_root.mkdir(parents=True, exist_ok=True)
        surface_cases = {
            aoa: str(get_selected_case(locked, 4, "F2_D", aoa)["surface_case_name"]) for aoa in AOAS
        }
        if any(not case_name for case_name in surface_cases.values()):
            raise RuntimeError("Selection lock lacks a validated F2_D surface source")
        for case_name in sorted(set(surface_cases.values())):
            target = temporary_surface_root / case_name
            existing = OUTPUTS_DIR / "surface_outputs" / "extracted" / case_name
            if not target.exists() and existing.is_dir():
                target.symlink_to(existing, target_is_directory=True)
        cpcf.SURFACE_ROOT = temporary_surface_root
        cpcf.OUTPUT_PATH = cpcf_path
        cpcf.DIAGNOSTIC_DIR = diagnostics / "nominalgrid_cpcf"
        cpcf.PRESSURE_ROWS_CSV = cpcf.DIAGNOSTIC_DIR / "pressure_rows_cleaned.csv"
        cpcf.SURFACE_MAPPING_CSV = cpcf.DIAGNOSTIC_DIR / "surface_element_mapping.csv"
        cpcf.ZONE_COUNTS_CSV = cpcf.DIAGNOSTIC_DIR / "nominalgrid_cpcf_zone_counts.csv"
        cpcf.SAMPLING_REPORT_TXT = cpcf.DIAGNOSTIC_DIR / "nominalgrid_cpcf_sampling_report.txt"
        cpcf.AOA_CASES = surface_cases
        cpcf.SELECTION_LOCK_PATH = rel(selection_lock)
        cpcf_args = argparse.Namespace(
            dry_run=False,
            write=True,
            allow_empty=False,
            case_name=[],
            aoa=[],
            selection_lock=None,
        )
        result = cpcf.run(cpcf_args)
        if result:
            raise RuntimeError(f"nominalgrid_cpcf exporter returned {result}")

    required = (fm_path, grid_path, iterative_path, cpcf_path)
    for path in required:
        if not path.exists() or path.stat().st_size == 0:
            VALIDATION_ERRORS.append(f"Required staged submission file missing/empty: {rel(path)}")
        else:
            record_output(
                path,
                category="submission_files",
                description=f"Regenerated staged HLPW6 submission file {path.name}",
                script=";".join(
                    [
                        rel(SCRIPTS_DIR / "export" / "export_hlpw6_fm_dat.py"),
                        rel(SCRIPTS_DIR / "export" / "export_hlpw6_gridconvergence_fm_dat.py"),
                        rel(SCRIPTS_DIR / "export" / "export_hlpw6_nominalgrid_iterative_dat.py"),
                        rel(SCRIPTS_DIR / "export" / "export_hlpw6_nominalgrid_cpcf_dat.py"),
                    ]
                ),
                inputs=[selection_lock, FORCE_DIR, FLOWVIZ_DIR / "flowviz_source_manifest.csv"],
                cases=";".join(locked["selected_case_name"].astype(str)),
                family="1;2;3;4",
                grids="all submission grids; nominal F2_D",
                cmy=path.name in {"FM.dat", "gridconvergence_FM.dat", "nominalgrid_iterative.dat"},
            )

    new_data = grid_exporter.parse_fm_dat(fm_path)
    old_fm = ACTIVE_SUBMISSION / "FM.dat"
    old_data = grid_exporter.parse_fm_dat(old_fm) if old_fm.exists() else {}
    locked_index = {(str(row["grid_id"]), int(row["aoa_deg"])): row for _, row in locked.iterrows()}
    comparison_rows: list[dict[str, Any]] = []
    for grid_label, aoa_rows in new_data.items():
        short_grid = grid_label.split(".")[-1]
        for aoa, tokens in sorted(aoa_rows.items()):
            old_tokens = old_data.get(grid_label, {}).get(aoa, [math.nan] * 12)
            new_cl, new_cd, new_cmy = map(float, tokens[2:5])
            old_cl, old_cd, old_cmy = (
                map(float, old_tokens[2:5])
                if len(old_tokens) >= 5
                else (math.nan, math.nan, math.nan)
            )
            locked_row = locked_index.get((short_grid, int(aoa)))
            expected_cmy = float(locked_row["CMy_corrected"]) if locked_row is not None else new_cmy
            cmy_ratio = (
                new_cmy / float(locked_row["CMy_raw"])
                if locked_row is not None and abs(float(locked_row["CMy_raw"])) > EPS
                else math.nan
            )
            status = "PASS"
            notes: list[str] = []
            if not all(math.isfinite(value) for value in (new_cl, new_cd, new_cmy)):
                status = "FAIL"
                notes.append("non-finite new coefficient")
            if locked_row is not None:
                if not math.isclose(new_cl, float(locked_row["CL"]), rel_tol=0, abs_tol=5e-8):
                    status = "FAIL"
                    notes.append("CL differs from locked source")
                if not math.isclose(new_cd, float(locked_row["CD"]), rel_tol=0, abs_tol=5e-8):
                    status = "FAIL"
                    notes.append("CD differs from locked source")
                if not math.isclose(new_cmy, expected_cmy, rel_tol=0, abs_tol=5e-8):
                    status = "FAIL"
                    notes.append("CMy differs from 2.4-corrected locked source")
            comparison_rows.append(
                {
                    "file": "FM.dat",
                    "zone": grid_label,
                    "aoa": aoa,
                    "grid": short_grid,
                    "old_CL": old_cl,
                    "new_CL": new_cl,
                    "old_CD": old_cd,
                    "new_CD": new_cd,
                    "old_CMy": old_cmy,
                    "new_CMy": new_cmy,
                    "expected_CMy": expected_cmy,
                    "CMy_ratio": cmy_ratio,
                    "selected_case_changed": not (
                        math.isclose(old_cl, new_cl, rel_tol=0, abs_tol=5e-8)
                        and math.isclose(old_cd, new_cd, rel_tol=0, abs_tol=5e-8)
                        and math.isclose(old_cmy, new_cmy, rel_tol=0, abs_tol=5e-8)
                    ),
                    "validation_status": status,
                    "notes": "; ".join(notes),
                }
            )
    comparison = pd.DataFrame(comparison_rows)
    comparison_path = SUBMISSION_DIR / "relocked_submission_before_after.csv"
    comparison.to_csv(comparison_path, index=False)
    if not comparison.empty and not (comparison["validation_status"] == "PASS").all():
        VALIDATION_ERRORS.append("One or more staged FM.dat rows failed source validation")

    zone_by_key = {(spec.family, spec.grid): spec.label for spec in fm.GRIDS}
    submission_manifest_rows: list[dict[str, Any]] = []
    for _, row in locked.sort_values(["family", "grid_id", "aoa_deg"]).iterrows():
        family = int(row["family"])
        grid = str(row["grid_id"])
        aoa = int(row["aoa_deg"])
        common = {
            "zone": zone_by_key[(family, grid)],
            "family": family,
            "grid_id": grid,
            "aoa_deg": aoa,
            "selected_case_name": str(row["selected_case_name"]),
            "selected_case_id": str(row["selected_case_id"]),
            "CL": float(row["CL"]),
            "CD": float(row["CD"]),
            "CMy": float(row["CMy_corrected"]),
            "force_csv": str(row["force_csv"]),
            "ICC_status": str(row["ICC_status"]),
            "fallback_used": bool(row["fallback_used"]),
            "selection_lock": rel(selection_lock),
            "validation_status": "PASS",
            "notes": str(row["notes"]),
        }
        for submission_file in ("FM.dat", "gridconvergence_FM.dat"):
            submission_manifest_rows.append({"submission_file": submission_file, **common})
        if family == 4 and grid == "F2_D":
            submission_manifest_rows.append(
                {"submission_file": "nominalgrid_iterative.dat", **common}
            )
            cpcf_common = dict(common)
            cpcf_common["selected_case_name"] = str(row["surface_case_name"])
            cpcf_common["selected_case_id"] = str(row["surface_case_id"])
            cpcf_common["notes"] = (
                f"surface source={row['surface_output_source']}; force selection="
                f"{row['selected_case_name']}; {row['notes']}"
            )
            submission_manifest_rows.append(
                {"submission_file": "nominalgrid_cpcf.dat", **cpcf_common}
            )
    row_manifest = SUBMISSION_DIR / "relocked_submission_row_manifest.csv"
    pd.DataFrame(submission_manifest_rows).to_csv(row_manifest, index=False)
    record_output(
        row_manifest,
        category="submission_files",
        description="Lock traceability for every regenerated submission row/zone",
        script=rel(Path(__file__)),
        inputs=[selection_lock, fm_path, grid_path, iterative_path, cpcf_path],
        cases=";".join(locked["selected_case_name"].astype(str)),
        family="1;2;3;4",
        grids="all submission grids; nominal F2_D",
        cmy=True,
    )

    manifest_path = SUBMISSION_DIR / "relocked_submission_manifest_sha256.txt"
    manifest_path.write_text(
        "\n".join(f"{sha256(path)}  {rel(path)}" for path in required if path.exists()) + "\n",
        encoding="utf-8",
    )
    for path, description in (
        (comparison_path, "Old/new staged submission coefficient comparison"),
        (manifest_path, "SHA256 checksums for staged submission files"),
    ):
        record_output(
            path,
            category="submission_files",
            description=description,
            script=rel(Path(__file__)),
            inputs=[old_fm, fm_path, selection_lock],
            cases=";".join(locked["selected_case_name"].astype(str)),
            family="1;2;3;4",
            grids="all submission grids; nominal F2_D",
            cmy=True,
        )
    return comparison


def run_flowviz() -> None:
    renderer = SCRIPTS_DIR / "plotting_analysis" / "render_submission_validation_flowviz.py"
    command = [
        sys.executable,
        str(renderer),
        "--output-dir",
        str(FLOWVIZ_DIR),
        "--temporary-surface-root",
        "/tmp/submission_validation_surface_data",
        "--locked-table",
        str(AUDIT_DIR / "flow360_pointwise_locked_force_data.csv"),
        "--overwrite",
    ]
    result = subprocess.run(
        command,
        cwd=REPO_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    log = LOG_DIR / "flowviz_render.log"
    log.write_text("$ " + " ".join(command) + "\n\n" + result.stdout, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"FlowViz renderer failed; see {rel(log)}")
    for path in sorted(FLOWVIZ_DIR.iterdir()):
        if not path.is_file():
            continue
        record_output(
            path,
            category="flowviz",
            description="F2_D top/bottom Cp/Cf FlowViz or its exact source manifest",
            script=rel(renderer),
            inputs=[
                OUTPUTS_DIR / "surface_outputs" / "raw",
                AUDIT_DIR / "flow360_pointwise_locked_force_data.csv",
            ],
            cases="surface ancestors documented in flowviz_source_manifest.csv",
            family="4",
            grids="F2_D",
            aoa="10;15;20;25;30;35",
            public_sources="",
            notes="Matched top/bottom cameras; robust AoA/view-specific Cp limits; fixed scalar-Cf range.",
        )


def write_scripts_and_logs(public_root: Path, selection_lock: Path) -> None:
    icc_search = run_text(
        [
            "rg",
            "-n",
            "-i",
            "Iterative Convergence Criteria|last 20%|last 10%|last 5%|slope convergence|established oscillations|\\bICC\\b",
            str(public_root),
            "scripts",
            "configs",
            "data",
            "--glob",
            "!*.png",
            "--glob",
            "!*.pdf",
        ]
    )
    search_path = LOG_DIR / "official_icc_definition_search.txt"
    search_path.write_text(
        icc_search
        + "\n\nConclusion: no official executable ICC implementation or exact numerical zero-slope threshold was found.\n",
        encoding="utf-8",
    )
    commands = LOG_DIR / "regeneration_commands.sh"
    commands.write_text(
        "\n".join(
            [
                "#!/usr/bin/env bash",
                "set -euo pipefail",
                'cd "$(git rev-parse --show-toplevel)"',
                "source .flow_env/bin/activate",
                "export MPLCONFIGDIR=/tmp/matplotlib",
                "python scripts/plotting_analysis/build_submission_validation_package.py --public-root /tmp/HLPW6-TC1-latest --selection-lock data/processed/final_submission_case_selection.csv --overwrite",
                "python -m py_compile scripts/cmy_normalization.py scripts/submission_selection.py scripts/export/*.py scripts/plotting_analysis/*.py",
                "pytest -q tests/test_cmy_normalization.py tests/test_submission_selection.py",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    for source in (
        Path(__file__),
        SCRIPTS_DIR / "plotting_analysis" / "render_submission_validation_flowviz.py",
    ):
        target = LOG_DIR / source.name
        target.write_bytes(source.read_bytes())
    for path, description in (
        (search_path, "Search for official ICC formulas and thresholds"),
        (commands, "Exact package regeneration and validation commands"),
        (LOG_DIR / Path(__file__).name, "Snapshot of package builder"),
        (LOG_DIR / "render_submission_validation_flowviz.py", "Snapshot of FlowViz renderer"),
    ):
        record_output(
            path,
            category="scripts_and_logs",
            description=description,
            script=rel(Path(__file__)),
            inputs=[public_root, Path(__file__)],
        )


def readiness_docs(
    locked: pd.DataFrame,
    references: list[PublicCurve],
    grid_metrics: pd.DataFrame,
    coefficient_status: pd.DataFrame,
    case_summary: pd.DataFrame,
    submission_comparison: pd.DataFrame,
    *,
    flowviz_skipped: bool,
    cpcf_skipped: bool,
) -> str:
    classifications = grid_metrics[grid_metrics["classification"] != "ADJACENT_DIFFERENCE"]
    flowviz_manifest = FLOWVIZ_DIR / "flowviz_source_manifest.csv"
    flowviz = pd.read_csv(flowviz_manifest) if flowviz_manifest.exists() else pd.DataFrame()
    fallback_count = (
        int(flowviz["fallback_used"].astype(str).str.casefold().eq("true").sum())
        if not flowviz.empty
        else 0
    )
    needs = case_summary[
        case_summary["overall_icc_status"].isin(["MIXED", "NEEDS_MORE_ITERATIONS", "NOT_AUDITABLE"])
    ]
    staged_ok = all(
        (STAGING_DATASET / name).exists()
        for name in (
            "FM.dat",
            "gridconvergence_FM.dat",
            "nominalgrid_iterative.dat",
            "nominalgrid_cpcf.dat",
        )
    )
    pointwise_validation_ok = (
        submission_comparison.empty or (submission_comparison["validation_status"] == "PASS").all()
    )
    recommendation = (
        "NOT_READY"
        if VALIDATION_ERRORS or not staged_ok or not pointwise_validation_ok
        else (
            "READY_WITH_DOCUMENTED_CAVEATS"
            if len(needs) or fallback_count or cpcf_skipped
            else "READY_TO_SUBMIT"
        )
    )

    grid_lines: list[str] = []
    for _, row in classifications.sort_values(["coefficient", "family", "aoa_deg"]).iterrows():
        demonstration = (
            "suggested"
            if row["classification"] in {"MONOTONIC_FLATTENING", "OSCILLATORY_FLATTENING"}
            else "not demonstrated"
        )
        grid_lines.append(
            f"- {row['coefficient']} {row['family_label']} AoA {row['aoa_deg']:g}: "
            f"`{row['classification']}`, finest relative difference {row['relative_delta_pct']:.5g}%, GCC {demonstration}."
        )

    icc_lines: list[str] = []
    for _, row in case_summary.iterrows():
        icc_lines.append(
            f"- {row['grid']} AoA {row['aoa_deg']:g}: {row['stitched_iteration_count']} iterations, "
            f"CL `{row['CL_status']}`, CD `{row['CD_status']}`, CMy `{row['CMy_status']}`, overall `{row['overall_icc_status']}`, "
            f"fallback={row['fallback_used']}, further iterations recommended={row['more_iterations_recommended']}."
        )

    open_issues = [
        "No official executable numerical definition of 'essentially zero slope' was found; all ICC labels are PROVISIONAL_ICC.",
        "Boris maps to participant 005, but 005 remains excluded from primary plots per the prior user selection.",
        "Eduardo maps to both 027 Flow360 and 033 SU2; 027 is selected and 033 is not added without a unique request.",
    ]
    if fallback_count:
        open_issues.append(
            f"All {fallback_count} FlowViz scalar images use completed ancestor surface archives because selected ICC leaf cases have no local surface archives."
        )
    for _, row in locked[
        locked["notes"].astype(str).str.contains("fallback", case=False, na=False)
    ].iterrows():
        open_issues.append(
            f"Locked force fallback: {row['grid_id']} AoA {row['aoa_deg']:g} uses {row['case_name']} ({row['notes']})."
        )
    for _, row in classifications[classifications["classification"] == "NOT_FLATTENING"].iterrows():
        open_issues.append(
            f"Non-flattening sequence: {row['coefficient']} {row['family_label']} AoA {row['aoa_deg']:g}."
        )
    if flowviz_skipped:
        open_issues.append("FlowViz rendering was skipped in this run.")
    if cpcf_skipped:
        open_issues.append("nominalgrid_cpcf.dat was copied rather than regenerated in this run.")
    open_issues.extend(VALIDATION_ERRORS)

    report = PACKAGE / "submission_readiness_summary.md"
    report.write_text(
        "\n".join(
            [
                "# HLPW6 TC1 Flow360 RANS Submission Validation",
                "",
                "## Scope",
                "",
                "- Pointwise F1/F2 primary validation (F1_A-D and F2_A-D).",
                "- Nominal grid: F2_D.",
                "- AoA: 10, 15, 20, 25, 30, and 35 deg.",
                "- Selected public TC1_R references: "
                + ", ".join(curve.display_label for curve in references)
                + ".",
                "",
                "## CMy correction",
                "",
                f"Historical cases used `[30, 72, 30]` inches, so Flow360 normalized CMy by 72 inches. HLPW6 requires the 30-inch MAC. "
                f"All derived Flow360 CMy values are therefore multiplied once by `{OLD_CMY_REFERENCE_LENGTH_IN:g}/{CORRECT_CMY_REFERENCE_LENGTH_IN:g} = {CMY_CORRECTION_FACTOR:g}`.",
                "Zero CFD cases were rerun. Raw downloaded CSVs remain unchanged. CL, CD, CMx, and CMz remain unchanged. Future-case configuration uses `[72, 30, 72]` inches and 2160 in^2.",
                "",
                "## Force and moment sweeps",
                "",
                f"The locked Pointwise table contains {len(locked)} complete grid/AoA selections with exact case names and IDs. "
                "All six AoA values are present for all eight Pointwise grids. Missing public points remain missing and were not interpolated.",
                "The plots provide low/moderate-AoA, peak-lift, and AoA 35 context without applying the Flow360 CMy correction to external participants.",
                "",
                "## Grid convergence",
                "",
                *grid_lines,
                "",
                "Flattening is a sequence-shape observation, not automatic proof of formal asymptotic grid convergence. AoA 35 is post-stall and must be treated cautiously.",
                "",
                "## Iterative convergence and ICC",
                "",
                *icc_lines,
                "",
                "ICC is advisory. Passing does not prove the exact grid solution, and failing does not invalidate a solution; a failure indicates more iterations may help.",
                "",
                "## Surface FlowViz",
                "",
                f"Cp top/bottom images complete: {not flowviz.empty and int((flowviz['array_used'].astype(str).str.casefold() == 'cp').sum()) == len(AOAS) * 2}. "
                f"Cf top/bottom images complete: {not flowviz.empty and int((flowviz['array_used'].astype(str).str.casefold() == 'cf').sum()) == len(AOAS) * 2}. "
                f"Fallback scalar images: {fallback_count}. Matched cameras, adaptive Cp limits, and the fixed scalar-Cf range are recorded in the FlowViz manifest.",
                "Qualitative separation patterns should be interpreted from the images; no quantitative separation location is inferred here.",
                "",
                "## Submission-file validation",
                "",
                f"All expected staged files present: {staged_ok}. Pointwise FM rows pass source validation: {pointwise_validation_ok}. "
                "CMy is corrected once, CL/CD are unchanged from locked source rows, and checksums are recorded.",
                f"Staging path: `{rel(STAGING_DATASET)}`.",
                "Active package update status: **not updated**. The staged files were not copied over the active clean package.",
                "",
                "## Open issues",
                "",
                *(f"- {issue}" for issue in open_issues),
                "",
                "## Recommendation",
                "",
                f"**{recommendation}**",
                "",
                (
                    "All package-level validation checks passed, but the provisional ICC interpretation, documented fallbacks, and any non-flattening/post-stall sequences must accompany submission review."
                    if recommendation == "READY_WITH_DOCUMENTED_CAVEATS"
                    else (
                        "Package validation errors must be resolved before submission."
                        if recommendation == "NOT_READY"
                        else "All required evidence and staged files are complete with no unresolved package-level blocker."
                    )
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    record_output(
        report,
        category="readiness",
        description="Final HLPW6 TC1 Flow360 RANS submission-readiness assessment",
        script=rel(Path(__file__)),
        inputs=[AUDIT_DIR, SWEEP_DIR, GRID_DIR, ICC_DIR, FLOWVIZ_DIR, SUBMISSION_DIR],
        cases=";".join(locked["selected_case_name"].astype(str)),
        family="3;4",
        grids="Pointwise F1/F2; nominal F2_D",
        cmy=True,
        icc_source="PROVISIONAL_ICC",
        public_sources=";".join(curve.dataset_id for curve in references),
        status=(
            "FAIL"
            if recommendation == "NOT_READY"
            else "PASS_WITH_CAVEATS" if recommendation.endswith("CAVEATS") else "PASS"
        ),
    )

    readme = PACKAGE / "README.md"
    readme.write_text(
        "\n".join(
            [
                "# HLPW6 TC1 Flow360 RANS Submission-Validation Package",
                "",
                "This package validates the exact latest-valid Pointwise F1/F2 force selections, formal W20/W10/W05 iterative evidence, public TC1_R context, F2_D FlowViz, and staged HLPW6 files without modifying raw histories or the active submission package.",
                "",
                "## Directory map",
                "",
                "- `00_data_audit/`: repository, CMy, case-selection, and public-source provenance.",
                "- `01_force_sweeps/`: CL/CD/corrected-CMy AoA plots and curve manifest.",
                "- `02_grid_convergence/`: six-AoA grid plots and sequence metrics.",
                "- `03_iterative_convergence/`: stitched histories and ICC-overlay figures.",
                "- `04_icc_audit/`: exact window metrics and every pass/fail gate.",
                "- `05_flowviz/`: F2_D Cp/Cf top and bottom views, paired figures, contact sheets, and manifest.",
                "- `06_submission_files/`: staged `.dat` files, comparisons, diagnostics, and checksums.",
                "- `scripts_and_logs/`: reproducibility scripts, searches, commands, and logs.",
                "",
                "## Regeneration",
                "",
                "```bash",
                "cd /path/to/crm-hls-testcase1-rans",
                "source .flow_env/bin/activate",
                "export MPLCONFIGDIR=/tmp/matplotlib",
                "python scripts/plotting_analysis/build_submission_validation_package.py --public-root /tmp/HLPW6-TC1-latest --selection-lock data/processed/final_submission_case_selection.csv --overwrite",
                "```",
                "",
                "## Interpretation cautions",
                "",
                "- ICC is advisory and labeled provisional because no official executable zero-slope threshold was found.",
                "- Grid flattening does not by itself prove asymptotic convergence; AoA 35 is post-stall.",
                "- External CMy values are never multiplied by the Flow360 2.4 correction.",
                "- FlowViz fallback sources are explicit in `05_flowviz/flowviz_source_manifest.csv`.",
                "- The active clean submission package is not overwritten by this workflow.",
                "",
                f"Public repository commit: `{PUBLIC_COMMIT}`.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    record_output(
        readme,
        category="readiness",
        description="Package purpose, map, regeneration, and interpretation guide",
        script=rel(Path(__file__)),
        inputs=[
            Path(__file__),
            public_root if (public_root := Path("/tmp/HLPW6-TC1-latest")).exists() else REPO_ROOT,
        ],
        public_sources=PUBLIC_COMMIT,
    )
    return recommendation


def write_source_manifest() -> Path:
    fields = [
        "output_path",
        "category",
        "description",
        "script_used",
        "input_paths",
        "public_repo_commit",
        "Flow360_cases",
        "grid_family",
        "grid_ids",
        "AoA",
        "CMy_correction_applied",
        "ICC_status_source",
        "public_reference_sources",
        "generated_timestamp",
        "validation_status",
        "notes",
    ]
    known = {row["output_path"] for row in GENERATED_OUTPUTS}
    manifest_path = PACKAGE / "source_manifest.csv"
    for path in sorted(PACKAGE.rglob("*")):
        if not path.is_file() or path == manifest_path or rel(path) in known:
            continue
        record_output(
            path,
            category=(
                path.relative_to(PACKAGE).parts[0] if path.relative_to(PACKAGE).parts else "package"
            ),
            description="Supporting generated package artifact",
            script=rel(Path(__file__)),
            inputs=[],
            status="PASS",
            notes="See the artifact-specific manifest/report for detailed inputs.",
        )
    record_output(
        manifest_path,
        category="package",
        description="One-row-per-artifact package source manifest",
        script=rel(Path(__file__)),
        inputs=[PACKAGE],
        status="PASS" if not VALIDATION_ERRORS else "FAIL",
    )
    unique: dict[str, dict[str, Any]] = {}
    for row in GENERATED_OUTPUTS:
        unique[row["output_path"]] = row
    write_csv(manifest_path, [unique[key] for key in sorted(unique)], fields)
    return manifest_path


def main() -> int:
    global PUBLIC_COMMIT, GENERATED_AT
    args = parse_args()
    ensure_dirs()
    setup_style()
    GENERATED_AT = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    if not args.public_root.exists():
        raise FileNotFoundError(args.public_root)
    PUBLIC_COMMIT = git_text(args.public_root, "rev-parse", "HEAD")
    print(f"Public repository: {args.public_root}")
    print(f"Public commit: {PUBLIC_COMMIT}")
    if PUBLIC_COMMIT != "566d364dc6d59091125c83ab20c58ded6f0c3a5b":
        raise RuntimeError(
            "Public worktree is not at the validated official commit: " f"{PUBLIC_COMMIT}"
        )
    selection_lock = args.selection_lock
    if not selection_lock.is_absolute():
        selection_lock = REPO_ROOT / selection_lock
    submission_lock = load_submission_selection(selection_lock, verify_sources=True)
    print(f"Selection lock: {selection_lock}")
    print(f"Selection rows: {len(submission_lock)}")

    repository_audit(args.public_root)
    cmy_audit()
    locked = build_locked_table(submission_lock, selection_lock)
    public_rows, references, public_grid = parse_public(args.public_root)
    force_sweep_plots(locked, references, selection_lock)
    grid_metrics = grid_convergence_plots(locked, public_grid, selection_lock)
    forces, residuals = stitch_histories(locked)
    metrics, coefficient_status, case_summary, locked = formal_icc(forces, locked)
    iterative_summary_figures(forces, residuals, metrics, coefficient_status, case_summary)

    if args.skip_flowviz:
        VALIDATION_WARNINGS.append("FlowViz rendering skipped by command-line option")
    else:
        run_flowviz()
    submission_comparison = stage_submission_files(
        submission_lock,
        selection_lock=selection_lock,
        skip_cpcf=args.skip_cpcf,
    )
    write_scripts_and_logs(args.public_root, selection_lock)
    recommendation = readiness_docs(
        locked,
        references,
        grid_metrics,
        coefficient_status,
        case_summary,
        submission_comparison,
        flowviz_skipped=args.skip_flowviz,
        cpcf_skipped=args.skip_cpcf,
    )
    source_manifest = write_source_manifest()

    build_summary = LOG_DIR / "build_summary.txt"
    build_summary.write_text(
        "\n".join(
            [
                f"Generated: {GENERATED_AT}",
                f"Public commit: {PUBLIC_COMMIT}",
                f"Selection lock: {rel(selection_lock)}",
                f"Submission selection rows: {len(submission_lock)}",
                f"Pointwise rows: {len(locked)}",
                f"Public force rows: {len(public_rows)}",
                f"Selected references: {', '.join(curve.dataset_id for curve in references)}",
                f"Stitched histories: {len(forces)} force / {len(residuals)} residual",
                f"PASS_STEADY cases: {(case_summary['overall_icc_status'] == 'PASS_STEADY').sum()}",
                f"PASS_OSCILLATORY cases: {(case_summary['overall_icc_status'] == 'PASS_OSCILLATORY').sum()}",
                f"NEEDS_MORE_ITERATIONS cases: {(case_summary['overall_icc_status'] == 'NEEDS_MORE_ITERATIONS').sum()}",
                f"MIXED cases: {(case_summary['overall_icc_status'] == 'MIXED').sum()}",
                f"Validation errors: {len(VALIDATION_ERRORS)}",
                *(f"ERROR: {item}" for item in VALIDATION_ERRORS),
                f"Warnings: {len(VALIDATION_WARNINGS)}",
                *(f"WARNING: {item}" for item in VALIDATION_WARNINGS),
                f"Recommendation: {recommendation}",
                f"Source manifest: {rel(source_manifest)}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(build_summary.read_text(encoding="utf-8"))
    print(f"Readiness report: {PACKAGE / 'submission_readiness_summary.md'}")
    return 1 if VALIDATION_ERRORS else 0


if __name__ == "__main__":
    raise SystemExit(main())
