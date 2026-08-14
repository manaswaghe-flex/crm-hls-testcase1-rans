#!/usr/bin/env python3
"""Pull meter-based HRLES/DDES force histories and regenerate RANS comparison plots."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import re
from pathlib import Path
from typing import Iterable

import flow360 as fl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

from cmy_normalization import (
    correction_metadata,
    correct_cmy_columns,
)

HRLES_ROOT = Path(__file__).resolve().parents[1]
RANS_ROOT = HRLES_ROOT.parent
PROJECT_ID = "prj-28f73a2f-547a-4f1c-a9ae-b5391dd7c8a8"
OLD_INCH_PROJECT_ID = "prj-6911a09e-b058-4e3e-bf50-5dc31bb7552e"
CONFIG_PATH = HRLES_ROOT / "config" / "flow360_cases.yaml"
TARGET_AOAS = [10, 15, 20, 25, 30, 35]
CASE_NAME_TOKENS = ["CRM-HLS", "HRLES", "DDES", "meters", "400TPC", "3500steps"]
RANS_LABEL = "RANS Family 4 Mesh D"
HRLES_LABEL = "HRLES/DDES Hybrid"
HRLES_NORMAL_LABEL = "HRLES/DDES mean over last 3 CT"
HRLES_ERRORBAR_LABEL = "HRLES/DDES mean, min-max over last 3 CT"

AOA_ALIASES = ["aoa", "alpha", "angle_of_attack", "Alpha", "AOA", "aoa_deg"]
CL_ALIASES = ["CL", "cl", "c_l", "lift_coefficient", "liftCoeff", "lift"]
CD_ALIASES = ["CD", "cd", "c_d", "drag_coefficient", "dragCoeff", "drag"]
CMY_ALIASES = ["CMy", "cmy", "c_my", "pitching_moment", "pitch_moment", "CM"]
STEP_ALIASES = [
    "physical_step",
    "physicalStep",
    "step",
    "Step",
    "iteration",
    "Iteration",
    "pseudo_step",
    "time",
    "Time",
    "physical_time",
]

RANS_F4_MESH_D_FORCE_FILES = {
    10.0: "tc1_f4_F2_D_aoa10_total_forces.csv",
    15.0: "tc1_f4_F2_D_aoa15_total_forces.csv",
    20.0: "tc1_f4_F2_D_aoa20_total_forces.csv",
    25.0: "tc1_f4_F2_D_aoa25_total_forces.csv",
    30.0: "tc1_f4_F2_D_aoa30_total_forces.csv",
    35.0: "tc1_f4_F2_D_aoa35_20k_total_forces.csv",
}

# Fallback if automatic project case listing changes or is unavailable.
MANUAL_CASE_IDS: dict[int, str | None] = {
    10: "case-a32c1629-8ef5-4240-95e3-0af9b7978ec1",
    15: "case-5d0216aa-ba18-49b5-b88e-ed061362aa1a",
    20: "case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8",
    25: "case-e5835a3b-269f-4af2-91f2-e8daa320c253",
    30: "case-de1205d9-1f15-433c-a150-4d459e2e6c1e",
    35: "case-8431ae18-88d3-45f3-a8c9-4672cae8a513",
}


@dataclass
class CloudCaseInfo:
    aoa: int
    case_id: str
    case_name: str
    status: str
    discovery_index: int
    case: object
    configured_from: str = "cloud_discovery"
    priority: int = 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pull Flow360 HRLES/DDES forces and regenerate HRLES-vs-RANS plots."
    )
    parser.add_argument("--hrles-root", type=Path, default=HRLES_ROOT)
    parser.add_argument("--rans-root", type=Path, default=RANS_ROOT)
    parser.add_argument("--project-id", default=PROJECT_ID)
    parser.add_argument("--out-dir", type=Path, default=HRLES_ROOT / "results")
    parser.add_argument("--steps-per-chord", type=int, default=400)
    parser.add_argument("--convective-times", type=float, default=3)
    parser.add_argument("--use-manual-case-ids", action="store_true")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument(
        "--local-results-only",
        action="store_true",
        help="Use configured case IDs and existing per-case CSVs; do not contact Flow360.",
    )
    parser.add_argument(
        "--skip-residuals",
        action="store_true",
        help="Do not export nonlinear residual histories for selected cloud cases.",
    )
    parser.add_argument(
        "--download-surfaces",
        action="store_true",
        help="Download selected cases' potentially large ParaView surface archives.",
    )
    return parser.parse_args()


def normalize_token(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    renamed: dict[object, str] = {}
    seen: dict[str, int] = {}
    for col in df.columns:
        clean = re.sub(r"\s+", "_", str(col).strip())
        count = seen.get(clean, 0)
        seen[clean] = count + 1
        renamed[col] = clean if count == 0 else f"{clean}_{count}"
    return df.rename(columns=renamed)


def find_column(df: pd.DataFrame, aliases: Iterable[str]) -> str | None:
    normalized = {normalize_token(col): col for col in df.columns}
    for alias in aliases:
        match = normalized.get(normalize_token(alias))
        if match is not None:
            return match
    return None


def infer_aoa_from_text(text: str) -> int | None:
    patterns = [
        r"aoa[_\-\s]*(-?\d+(?:\.\d+)?)",
        r"alpha[_\-\s]*(-?\d+(?:\.\d+)?)",
        r"\ba[_\-\s]*(-?\d+(?:\.\d+)?)\b",
        r"(-?\d+(?:\.\d+)?)\s*deg",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return int(round(float(match.group(1))))
    return None


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")


def status_text(case: object) -> str:
    status = getattr(case, "status", "")
    return getattr(status, "name", str(status)).upper()


def is_completed(status: str) -> bool:
    return "COMPLETED" in status.upper()


def matches_meter_case(name: str) -> bool:
    text = name.lower()
    return all(token.lower() in text for token in CASE_NAME_TOKENS)


def case_set_priority(case_set_name: str, case_set_data: dict) -> int:
    text = f"{case_set_name} {case_set_data.get('description', '')}".lower()
    role = str(case_set_data.get("selection_role", "production")).lower()
    if role != "production":
        return -1_000_000

    total_steps = int(case_set_data.get("total_steps", 0) or 0)
    base_steps = int(case_set_data.get("base_steps", 0) or 0)
    extra_steps = int(case_set_data.get("extra_steps", 0) or 0)
    priority = total_steps or base_steps or extra_steps
    if any(token in text for token in ["extension", "continuation", "fork", "plus", "extend"]):
        priority += 100
    return priority


def load_configured_cases(config_path: Path, project_id: str) -> list[CloudCaseInfo]:
    if not config_path.exists():
        print(f"No config found at {config_path}; using cloud discovery.")
        return []
    with config_path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}
    active_project = config.get("active_project")
    projects = config.get("projects", {})
    active_project_id = projects.get(active_project, {}).get("project_id")
    infos: list[CloudCaseInfo] = []
    case_sets = config.get("case_sets", {}) or {}
    discovery_index = 0
    for set_name, set_data in case_sets.items():
        if not isinstance(set_data, dict):
            continue
        set_project = set_data.get("project")
        set_project_id = projects.get(set_project, {}).get("project_id", active_project_id)
        if set_project_id != project_id:
            continue
        priority = case_set_priority(set_name, set_data)
        for aoa_text, case_id in (set_data.get("case_ids") or {}).items():
            if not case_id:
                continue
            try:
                aoa = int(float(aoa_text))
            except (TypeError, ValueError):
                continue
            if aoa not in TARGET_AOAS:
                continue
            case = fl.Case.from_cloud(str(case_id))
            if str(getattr(case, "project_id", project_id)) == OLD_INCH_PROJECT_ID:
                continue
            infos.append(
                CloudCaseInfo(
                    aoa=aoa,
                    case_id=str(case_id),
                    case_name=str(getattr(case, "name", "")),
                    status=status_text(case),
                    discovery_index=discovery_index,
                    case=case,
                    configured_from=f"{config_path}:{set_name}",
                    priority=priority,
                )
            )
            discovery_index += 1
    return infos


def discover_cases(project_id: str, use_manual: bool, config_path: Path) -> list[CloudCaseInfo]:
    infos: list[CloudCaseInfo] = []
    if use_manual:
        print("Using manual CASE_IDS fallback.")
        for idx, (aoa, case_id) in enumerate(MANUAL_CASE_IDS.items()):
            if not case_id:
                continue
            case = fl.Case.from_cloud(case_id)
            infos.append(
                CloudCaseInfo(
                    aoa=aoa,
                    case_id=case_id,
                    case_name=str(getattr(case, "name", "")),
                    status=status_text(case),
                    discovery_index=idx,
                    case=case,
                    configured_from="manual_case_ids",
                    priority=1000 if aoa == 35 else 0,
                )
            )
        return infos

    configured = load_configured_cases(config_path, project_id)
    if configured:
        print(f"Configured case IDs loaded from {config_path}:")
        for info in sorted(configured, key=lambda item: (item.aoa, -item.priority, item.case_id)):
            print(
                f"  AoA {info.aoa}: {info.case_id} | {info.status} | "
                f"priority={info.priority} | {info.configured_from}"
            )
        infos.extend(configured)

    project = fl.Project.from_cloud(project_id)
    case_ids = project.get_case_ids()
    print(f"Discovered {len(case_ids)} cloud case IDs.")
    for idx, case_id in enumerate(case_ids):
        try:
            case = project.get_case(case_id)
        except Exception:
            case = fl.Case.from_cloud(case_id)
        case_name = str(getattr(case, "name", ""))
        aoa = infer_aoa_from_text(case_name)
        if aoa is None or aoa not in TARGET_AOAS:
            continue
        if not matches_meter_case(case_name):
            continue
        if str(getattr(case, "project_id", project_id)) == OLD_INCH_PROJECT_ID:
            continue
        infos.append(
            CloudCaseInfo(
                aoa=aoa,
                case_id=case_id,
                case_name=case_name,
                status=status_text(case),
                discovery_index=idx,
                case=case,
            )
        )

    deduped: dict[str, CloudCaseInfo] = {}
    for info in infos:
        previous = deduped.get(info.case_id)
        if previous is None or info.priority > previous.priority:
            deduped[info.case_id] = info
    return list(deduped.values())


def select_cases(case_infos: list[CloudCaseInfo]) -> tuple[dict[int, CloudCaseInfo], list[str]]:
    selected: dict[int, CloudCaseInfo] = {}
    messages: list[str] = []
    for aoa in TARGET_AOAS:
        matches = [info for info in case_infos if info.aoa == aoa]
        if not matches:
            messages.append(f"WARNING: AoA {aoa} missing; skipping.")
            continue
        completed = [info for info in matches if is_completed(info.status)]
        if not completed:
            statuses = ", ".join(f"{info.case_id}:{info.status}" for info in matches)
            messages.append(f"WARNING: AoA {aoa} has no completed case ({statuses}); skipping.")
            continue
        # Prefer configured continuation/extension sets; discovery order is only a fallback tie-breaker.
        selected[aoa] = sorted(completed, key=lambda info: (info.priority, info.discovery_index))[
            -1
        ]
    return selected, messages


def pull_total_forces(
    info: CloudCaseInfo, out_dir: Path, project_id: str
) -> tuple[pd.DataFrame, Path]:
    try:
        forces = info.case.results.total_forces.as_dataframe()
    except Exception as exc:
        raise RuntimeError(f"could not read total_forces for {info.case_id}: {exc}") from exc
    if forces is None or len(forces) == 0:
        raise RuntimeError(f"total_forces dataframe is empty for {info.case_id}")

    forces = normalize_columns(forces.copy()).dropna(how="all")
    for col in ["status", "project_id", "case_name", "case_id", "aoa"]:
        if col in forces.columns:
            forces = forces.drop(columns=[col])
    forces.insert(0, "aoa", info.aoa)
    forces.insert(1, "case_id", info.case_id)
    forces.insert(2, "case_name", info.case_name)
    forces.insert(3, "project_id", project_id)
    forces.insert(4, "status", info.status)

    per_case_csv = out_dir / f"total_forces_aoa_{info.aoa}_{safe_name(info.case_id)}.csv"
    forces.to_csv(per_case_csv, index=False)
    corrected = correct_cmy_columns(
        forces,
        source_is_raw=True,
        add_metadata=False,
    )
    return corrected, per_case_csv


def pull_nonlinear_residuals(info: CloudCaseInfo, out_dir: Path) -> tuple[int, Path]:
    residuals = info.case.results.nonlinear_residuals.as_dataframe()
    if residuals is None or len(residuals) == 0:
        raise RuntimeError(f"nonlinear_residuals dataframe is empty for {info.case_id}")
    residuals = normalize_columns(residuals.copy()).dropna(how="all")
    residuals.insert(0, "aoa", info.aoa)
    residuals.insert(1, "case_id", info.case_id)
    residuals.insert(2, "case_name", info.case_name)
    path = out_dir / f"nonlinear_residuals_aoa_{info.aoa}_{safe_name(info.case_id)}.csv"
    residuals.to_csv(path, index=False)
    return len(residuals), path


def download_surface_archive(info: CloudCaseInfo, out_dir: Path) -> Path:
    surface_dir = out_dir / "surface_snapshots"
    surface_dir.mkdir(parents=True, exist_ok=True)
    path = surface_dir / f"surfaces_aoa_{info.aoa}_{safe_name(info.case_id)}.tar.gz"
    info.case.results.surfaces.to_file(str(path), overwrite=True)
    return path


def load_local_results(
    config_path: Path,
    out_dir: Path,
) -> tuple[list[pd.DataFrame], dict[int, Path], list[int], list[str]]:
    with config_path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}
    candidates: dict[int, list[tuple[int, str, str]]] = {}
    for set_name, set_data in (config.get("case_sets") or {}).items():
        if not isinstance(set_data, dict):
            continue
        priority = case_set_priority(set_name, set_data)
        for aoa_text, case_id in (set_data.get("case_ids") or {}).items():
            if not case_id:
                continue
            try:
                aoa = int(float(aoa_text))
            except (TypeError, ValueError):
                continue
            candidates.setdefault(aoa, []).append((priority, str(case_id), set_name))

    frames: list[pd.DataFrame] = []
    paths: dict[int, Path] = {}
    loaded: list[int] = []
    messages: list[str] = []
    for aoa in TARGET_AOAS:
        choices = sorted(candidates.get(aoa, []), reverse=True)
        selected: tuple[int, str, str, Path] | None = None
        for priority, case_id, set_name in choices:
            path = out_dir / f"total_forces_aoa_{aoa}_{safe_name(case_id)}.csv"
            if path.exists():
                selected = priority, case_id, set_name, path
                break
        if selected is None:
            messages.append(f"AoA {aoa}: no configured local per-case CSV found")
            continue
        priority, case_id, set_name, path = selected
        raw = normalize_columns(pd.read_csv(path)).dropna(how="all")
        corrected = correct_cmy_columns(
            raw,
            source_is_raw=True,
            add_metadata=False,
        )
        frames.append(corrected)
        paths[aoa] = path
        loaded.append(aoa)
        print(
            f"Local AoA {aoa}: {case_id} | priority={priority} | "
            f"{set_name} | rows={len(corrected)} | {path}"
        )
    return frames, paths, loaded, messages


def prepare_last_physical_steps(
    df: pd.DataFrame, window_steps: int
) -> tuple[pd.DataFrame, str | None]:
    step_col = find_column(df, STEP_ALIASES)
    pseudo_col = find_column(df, ["pseudo_step", "pseudoStep"])
    working = df.copy()
    warning: str | None = None
    if step_col is not None:
        working["_step"] = pd.to_numeric(working[step_col], errors="coerce")
        working = working.dropna(subset=["_step"]).sort_values("_step")
        if normalize_token(step_col) == "physicalstep" and pseudo_col is not None:
            working["_pseudo_step"] = pd.to_numeric(working[pseudo_col], errors="coerce")
            working = (
                working.sort_values(["_step", "_pseudo_step"], na_position="first")
                .drop_duplicates(subset=["_step"], keep="last")
                .copy()
            )
        if working.empty:
            working = df.copy()
            working["_step"] = np.arange(len(working))
            selected = working.tail(window_steps).copy()
        else:
            max_step = float(working["_step"].max())
            selected = working.loc[working["_step"] >= max_step - window_steps + 1].copy()
    else:
        working["_step"] = np.arange(len(working))
        selected = working.tail(window_steps).copy()

    if len(selected) < window_steps:
        warning = f"fewer than {window_steps} samples available ({len(selected)}); used all available samples"
    return selected, warning


def compute_hrles_stats(
    combined: pd.DataFrame,
    per_case_files: dict[int, Path],
    steps_per_chord: int,
    convective_times: float,
) -> tuple[pd.DataFrame, list[str]]:
    window_steps = int(round(steps_per_chord * convective_times))
    rows: list[dict] = []
    warnings: list[str] = []
    cl_col = find_column(combined, CL_ALIASES)
    cd_col = find_column(combined, CD_ALIASES)
    cmy_col = find_column(combined, CMY_ALIASES)
    if cl_col is None or cd_col is None or cmy_col is None:
        raise ValueError(
            f"Could not detect CL/CD/CMy columns in HRLES force history: {list(combined.columns)}"
        )

    for aoa, group in combined.groupby("aoa"):
        selected, warning = prepare_last_physical_steps(group, window_steps)
        if warning:
            warnings.append(f"AoA {aoa}: {warning}")
        if selected.empty:
            warnings.append(f"AoA {aoa}: no rows selected for summary")
            continue
        cl = pd.to_numeric(selected[cl_col], errors="coerce").dropna()
        cd = pd.to_numeric(selected[cd_col], errors="coerce").dropna()
        cmy = pd.to_numeric(selected[cmy_col], errors="coerce").dropna()
        common_index = cl.index.intersection(cd.index).intersection(cmy.index)
        selected = selected.loc[common_index].copy()
        cl = pd.to_numeric(selected[cl_col], errors="coerce")
        cd = pd.to_numeric(selected[cd_col], errors="coerce")
        cmy = pd.to_numeric(selected[cmy_col], errors="coerce")
        if cl.empty or cd.empty or cmy.empty:
            warnings.append(f"AoA {aoa}: no numeric CL/CD/CMy values")
            continue
        cl_mean = float(cl.mean())
        cd_mean = float(cd.mean())
        cl_min = float(cl.min())
        cl_max = float(cl.max())
        cd_min = float(cd.min())
        cd_max = float(cd.max())
        cmy_mean = float(cmy.mean())
        cmy_min = float(cmy.min())
        cmy_max = float(cmy.max())
        row0 = selected.iloc[-1]
        rows.append(
            {
                "dataset": HRLES_LABEL,
                "aoa": float(aoa),
                "case_id": str(row0.get("case_id", "")),
                "case_name": str(row0.get("case_name", "")),
                "source_file": str(per_case_files.get(int(aoa), "")),
                "CL_mean": cl_mean,
                "CL_min": cl_min,
                "CL_max": cl_max,
                "CL_err_low": cl_mean - cl_min,
                "CL_err_high": cl_max - cl_mean,
                "CD_mean": cd_mean,
                "CD_min": cd_min,
                "CD_max": cd_max,
                "CD_err_low": cd_mean - cd_min,
                "CD_err_high": cd_max - cd_mean,
                "CMy_mean": cmy_mean,
                "CMy_min": cmy_min,
                "CMy_max": cmy_max,
                "CMy_err_low": cmy_mean - cmy_min,
                "CMy_err_high": cmy_max - cmy_mean,
                "n_samples": int(len(selected)),
                "first_step": float(selected["_step"].min()),
                "last_step": float(selected["_step"].max()),
                **correction_metadata(),
            }
        )
    return pd.DataFrame(rows).sort_values("aoa") if rows else pd.DataFrame(), warnings


def load_rans_values(rans_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    force_dir = rans_root / "outputs" / "convergence" / "csv" / "forces"
    for aoa, filename in RANS_F4_MESH_D_FORCE_FILES.items():
        path = force_dir / filename
        df = normalize_columns(
            correct_cmy_columns(
                pd.read_csv(path),
                source_is_raw=True,
                add_metadata=False,
            )
        ).dropna(how="all")
        cl_col = find_column(df, CL_ALIASES)
        cd_col = find_column(df, CD_ALIASES)
        cmy_col = find_column(df, CMY_ALIASES)
        step_col = find_column(df, ["pseudo_step", "pseudoStep"]) or find_column(df, STEP_ALIASES)
        if cl_col is None or cd_col is None or cmy_col is None:
            raise ValueError(f"Missing CL/CD/CMy columns in {path}")
        final_row = df.iloc[-1]
        final_step = np.nan
        if step_col is not None:
            step_values = pd.to_numeric(df[step_col], errors="coerce").dropna()
            if not step_values.empty:
                final_step = float(step_values.iloc[-1])
        rows.append(
            {
                "dataset": RANS_LABEL,
                "aoa": float(aoa),
                "CL": float(pd.to_numeric(pd.Series([final_row[cl_col]]), errors="coerce").iloc[0]),
                "CD": float(pd.to_numeric(pd.Series([final_row[cd_col]]), errors="coerce").iloc[0]),
                "CMy": float(
                    pd.to_numeric(pd.Series([final_row[cmy_col]]), errors="coerce").iloc[0]
                ),
                "CL_min": float(
                    pd.to_numeric(pd.Series([final_row[cl_col]]), errors="coerce").iloc[0]
                ),
                "CL_max": float(
                    pd.to_numeric(pd.Series([final_row[cl_col]]), errors="coerce").iloc[0]
                ),
                "CD_min": float(
                    pd.to_numeric(pd.Series([final_row[cd_col]]), errors="coerce").iloc[0]
                ),
                "CD_max": float(
                    pd.to_numeric(pd.Series([final_row[cd_col]]), errors="coerce").iloc[0]
                ),
                "CL_err_low": 0.0,
                "CL_err_high": 0.0,
                "CD_err_low": 0.0,
                "CD_err_high": 0.0,
                "CMy_min": float(
                    pd.to_numeric(pd.Series([final_row[cmy_col]]), errors="coerce").iloc[0]
                ),
                "CMy_max": float(
                    pd.to_numeric(pd.Series([final_row[cmy_col]]), errors="coerce").iloc[0]
                ),
                "CMy_err_low": 0.0,
                "CMy_err_high": 0.0,
                "source_file": str(path),
                "notes": "explicit_corrected_rans_mapping_final_row",
                "source_type": "steady",
                "final_step": final_step,
            }
        )
    return pd.DataFrame(rows).sort_values("aoa")


def build_plot_data(
    rans_df: pd.DataFrame, hrles_stats: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    hrles_rows = pd.DataFrame()
    if not hrles_stats.empty:
        hrles_rows = hrles_stats.copy()
        hrles_rows["CL"] = hrles_rows["CL_mean"]
        hrles_rows["CD"] = hrles_rows["CD_mean"]
        hrles_rows["CMy"] = hrles_rows["CMy_mean"]
        hrles_rows["notes"] = ""
        hrles_rows["source_type"] = "unsteady_last3ct"
        hrles_rows = hrles_rows[
            [
                "dataset",
                "aoa",
                "CL",
                "CD",
                "CMy",
                "CL_min",
                "CL_max",
                "CD_min",
                "CD_max",
                "CL_err_low",
                "CL_err_high",
                "CD_err_low",
                "CD_err_high",
                "CMy_min",
                "CMy_max",
                "CMy_err_low",
                "CMy_err_high",
                "source_file",
                "notes",
                "source_type",
            ]
        ]
    rans_rows = rans_df[
        [
            "dataset",
            "aoa",
            "CL",
            "CD",
            "CMy",
            "CL_min",
            "CL_max",
            "CD_min",
            "CD_max",
            "CL_err_low",
            "CL_err_high",
            "CD_err_low",
            "CD_err_high",
            "CMy_min",
            "CMy_max",
            "CMy_err_low",
            "CMy_err_high",
            "source_file",
            "notes",
            "source_type",
        ]
    ]
    errorbar_df = pd.concat([hrles_rows, rans_rows], ignore_index=True).sort_values(
        ["dataset", "aoa"]
    )
    simple_df = errorbar_df[["dataset", "aoa", "CL", "CD", "CMy", "source_file", "notes"]].copy()
    for frame in (simple_df, errorbar_df):
        for column, value in correction_metadata().items():
            frame[column] = value
    return simple_df, errorbar_df


def plot_normal(simple_df: pd.DataFrame, quantity: str, title: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    q = "CMy" if quantity.casefold() == "cmy" else quantity.upper()
    for dataset, label, marker in [
        (RANS_LABEL, RANS_LABEL, "o"),
        (HRLES_LABEL, HRLES_NORMAL_LABEL, "s"),
    ]:
        group = simple_df.loc[simple_df["dataset"] == dataset].sort_values("aoa")
        if group.empty:
            continue
        ax.plot(group["aoa"], group[q], marker=marker, linewidth=2, label=label)
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel(q)
    ax.set_title(title)
    ax.grid(True, alpha=0.35)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_errorbar(
    rans_df: pd.DataFrame, hrles_stats: pd.DataFrame, quantity: str, out_path: Path
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    q = "CMy" if quantity.casefold() == "cmy" else quantity.upper()
    if not rans_df.empty:
        rans = rans_df.sort_values("aoa")
        ax.plot(rans["aoa"], rans[q], marker="o", linewidth=2, label=RANS_LABEL)
    if not hrles_stats.empty:
        hrles = hrles_stats.sort_values("aoa")
        yerr = np.vstack([hrles[f"{q}_err_low"], hrles[f"{q}_err_high"]])
        ax.errorbar(
            hrles["aoa"],
            hrles[f"{q}_mean"],
            yerr=yerr,
            fmt="s",
            markersize=6,
            capsize=5,
            linewidth=1.8,
            label=HRLES_ERRORBAR_LABEL,
        )
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel(q)
    ax.set_title(f"{q} vs AoA: RANS F4 Mesh D vs HRLES/DDES, last 3 convective times")
    ax.grid(True, alpha=0.35)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def resolve_out_dir(out_dir: Path, hrles_root: Path) -> Path:
    out_dir = out_dir.expanduser()
    if out_dir.is_absolute():
        return out_dir
    return hrles_root / out_dir


def main() -> None:
    args = parse_args()
    hrles_root = args.hrles_root.expanduser().resolve()
    rans_root = args.rans_root.expanduser().resolve()
    out_dir = resolve_out_dir(args.out_dir, hrles_root)
    plot_dir = out_dir / "plots"
    out_dir.mkdir(parents=True, exist_ok=True)
    plot_dir.mkdir(parents=True, exist_ok=True)

    print(f"Project ID used: {args.project_id}")
    config_path = args.config.expanduser()
    if not config_path.is_absolute():
        config_path = hrles_root / config_path
    case_infos = (
        []
        if args.local_results_only
        else discover_cases(
            args.project_id,
            args.use_manual_case_ids,
            config_path,
        )
    )
    print("\nMatching cloud cases found:")
    for info in sorted(case_infos, key=lambda item: (item.aoa, item.discovery_index)):
        print(
            f"  AoA {info.aoa}: {info.case_id} | {info.status} | "
            f"priority={info.priority} | {info.configured_from} | {info.case_name}"
        )

    selected, selection_messages = (
        select_cases(case_infos) if not args.local_results_only else ({}, [])
    )
    print("\nSelected completed cases:")
    for aoa in TARGET_AOAS:
        info = selected.get(aoa)
        if info is None:
            continue
        print(
            f"  AoA {aoa}: {info.case_id} | {info.status} | "
            f"{info.configured_from} | {info.case_name}"
        )
    print("\nSkipped/missing cases:")
    if selection_messages:
        for message in selection_messages:
            print(f"  {message}")
    else:
        print("  none")

    if args.local_results_only:
        all_frames, per_case_files, pulled_aoas, skipped_pull = load_local_results(
            config_path,
            out_dir,
        )
    else:
        all_frames = []
        per_case_files = {}
        pulled_aoas = []
        skipped_pull = []
        diagnostic_paths: list[Path] = []
        for aoa in TARGET_AOAS:
            info = selected.get(aoa)
            if info is None:
                continue
            try:
                forces, per_case_csv = pull_total_forces(info, out_dir, args.project_id)
                all_frames.append(forces)
                per_case_files[aoa] = per_case_csv
                pulled_aoas.append(aoa)
                print(f"Pulled AoA {aoa}: {len(forces)} force rows -> {per_case_csv}")
                if not args.skip_residuals:
                    residual_rows, residual_path = pull_nonlinear_residuals(info, out_dir)
                    diagnostic_paths.append(residual_path)
                    print(
                        f"Pulled AoA {aoa}: {residual_rows} nonlinear residual rows "
                        f"-> {residual_path}"
                    )
                if args.download_surfaces:
                    surface_path = download_surface_archive(info, out_dir)
                    diagnostic_paths.append(surface_path)
                    print(f"Downloaded AoA {aoa} ParaView surfaces -> {surface_path}")
            except Exception as exc:
                skipped_pull.append(f"AoA {aoa}: {exc}")
                print(f"WARNING: skipping AoA {aoa}: {exc}")

    if not all_frames:
        raise SystemExit("No completed HRLES force histories were pulled.")

    combined = pd.concat(all_frames, ignore_index=True)
    for column, value in correction_metadata().items():
        combined[column] = value
    combined_csv = out_dir / "unsteady_total_forces_all_aoa.csv"
    combined.to_csv(combined_csv, index=False)

    hrles_stats, stats_warnings = compute_hrles_stats(
        combined,
        per_case_files,
        steps_per_chord=args.steps_per_chord,
        convective_times=args.convective_times,
    )
    summary_csv = out_dir / "unsteady_total_forces_summary.csv"
    hrles_stats.to_csv(summary_csv, index=False)
    errorbar_stats_csv = out_dir / "hrles_errorbar_stats_last3ct.csv"
    hrles_stats.to_csv(errorbar_stats_csv, index=False)

    rans_df = load_rans_values(rans_root)
    simple_df, errorbar_df = build_plot_data(rans_df, hrles_stats)

    simple_csv = out_dir / "hrles_vs_rans_f4_mesh_d_plot_data.csv"
    errorbar_csv = out_dir / "hrles_vs_rans_f4_mesh_d_errorbar_plot_data_last3ct.csv"
    simple_df.to_csv(simple_csv, index=False)
    errorbar_df.to_csv(errorbar_csv, index=False)

    normal_cl = plot_dir / "hrles_vs_rans_f4_mesh_d_cl_vs_aoa.png"
    normal_cd = plot_dir / "hrles_vs_rans_f4_mesh_d_cd_vs_aoa.png"
    errorbar_cl = plot_dir / "hrles_vs_rans_f4_mesh_d_cl_errorbars_last3ct.png"
    errorbar_cd = plot_dir / "hrles_vs_rans_f4_mesh_d_cd_errorbars_last3ct.png"
    normal_cmy = plot_dir / "hrles_vs_rans_f4_mesh_d_cmy_vs_aoa.png"
    errorbar_cmy = plot_dir / "hrles_vs_rans_f4_mesh_d_cmy_errorbars_last3ct.png"
    plot_normal(simple_df, "CL", "CL vs AoA: RANS F4 Mesh D vs HRLES/DDES", normal_cl)
    plot_normal(simple_df, "CD", "CD vs AoA: RANS F4 Mesh D vs HRLES/DDES", normal_cd)
    plot_normal(simple_df, "CMy", "CMy vs AoA: RANS F4 Mesh D vs HRLES/DDES", normal_cmy)
    plot_errorbar(rans_df, hrles_stats, "CL", errorbar_cl)
    plot_errorbar(rans_df, hrles_stats, "CD", errorbar_cd)
    plot_errorbar(rans_df, hrles_stats, "CMy", errorbar_cmy)

    aoa35 = rans_df.loc[rans_df["aoa"] == 35.0]
    aoa35_ok = not aoa35.empty and str(aoa35["source_file"].iloc[0]).endswith(
        "tc1_f4_F2_D_aoa35_20k_total_forces.csv"
    )

    print("\nCompleted and pulled HRLES AoAs:", pulled_aoas)
    skipped_aoas = sorted(set(TARGET_AOAS) - set(pulled_aoas))
    print("Missing/incomplete/skipped HRLES AoAs:", skipped_aoas)
    for message in [*selection_messages, *skipped_pull, *stats_warnings]:
        print(f"WARNING: {message}")

    print("\nHRLES error-bar stats table:")
    print(hrles_stats.to_string(index=False))

    print("\nRANS files used:")
    print(rans_df[["aoa", "CL", "CD", "final_step", "source_file"]].to_string(index=False))
    if aoa35_ok:
        print("AoA 35 RANS source verified: tc1_f4_F2_D_aoa35_20k_total_forces.csv")
    else:
        print("WARNING: AoA 35 RANS source is not the required 20k file")

    print("\nOverwritten CSVs and PNGs:")
    for path in [
        combined_csv,
        summary_csv,
        errorbar_stats_csv,
        simple_csv,
        errorbar_csv,
        normal_cl,
        normal_cd,
        errorbar_cl,
        errorbar_cd,
        normal_cmy,
        errorbar_cmy,
    ]:
        print(f"  {path}")
    if not args.local_results_only and diagnostic_paths:
        print("\nDiagnostic histories and archives:")
        for path in diagnostic_paths:
            print(f"  {path}")


if __name__ == "__main__":
    main()
