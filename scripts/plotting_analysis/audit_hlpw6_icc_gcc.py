#!/usr/bin/env python3
"""Audit Flow360 HLPW6 iterative and grid convergence criteria."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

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


FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
STITCHED_DIR = (
    OUTPUTS_DIR
    / "convergence"
    / "combined"
    / "forces"
    / "presentation_force_histories"
    / "aoa35_stitched"
    / "csv"
)
REGISTRY_CSV = DATA_DIR / "processed" / "case_registry.csv"
FLOW_ROWS_CSV = OUTPUTS_DIR / "grid_convergence" / "flow360_gridconvergence_rows.csv"
ICC_DIR = OUTPUTS_DIR / "convergence" / "icc"
GCC_DIR = OUTPUTS_DIR / "grid_convergence" / "icc_gcc_audit"

WINDOW_METRICS_CSV = ICC_DIR / "icc_window_metrics.csv"
COEFFICIENT_STATUS_CSV = ICC_DIR / "icc_coefficient_status.csv"
CASE_SUMMARY_CSV = ICC_DIR / "icc_case_summary.csv"
ICC_REQUIREMENTS_CASES_CSV = ICC_DIR / "icc_requirements_and_cases_detailed.csv"
ICC_SUMMARY_MD = ICC_DIR / "icc_audit_summary.md"
ADJACENT_CSV = GCC_DIR / "gcc_adjacent_differences.csv"
GCC_STATUS_CSV = GCC_DIR / "gcc_family_coefficient_status.csv"
GCC_SUMMARY_MD = GCC_DIR / "gcc_audit_summary.md"
DEFAULT_BEST_VALUES_CSV = (
    OUTPUTS_DIR / "run_submission" / "icc_post_extension_best_available_values.csv"
)

COEFFICIENTS = ("CL", "CD", "CMy")
WINDOWS = (0.20, 0.10, 0.05)
FOCUS_AOAS = (10.0, 20.0, 25.0, 30.0, 35.0)
PRESENTATION_AOAS = (10.0, 25.0, 35.0)
EPSILON = 1.0e-14
NEAR_ZERO_MEAN = 0.05
NEAR_ZERO_NORMALIZED_SLOPE = 1.0e-4

FAMILY_STYLES = {
    "1": ("Family 1 fixed HeldenMesh", "#1f77b4", "o"),
    "2": ("Family 2 adapted HeldenMesh", "#ff7f0e", "s"),
    "3": ("Family 3 Pointwise F1", "#2ca02c", "^"),
    "4": ("Family 4 Pointwise F2", "#d62728", "D"),
}

PREBUILT_STITCHED = {
    ("1", "3f", 35.0): STITCHED_DIR / "stitched_family1_3f_aoa35_forces.csv",
    ("2", "4f", 35.0): STITCHED_DIR / "stitched_family2_4f_aoa35_forces.csv",
    ("3", "F1_D", 35.0): STITCHED_DIR / "stitched_family3_F1_D_aoa35_forces.csv",
    ("4", "F2_D", 35.0): STITCHED_DIR / "stitched_family4_F2_D_aoa35_forces.csv",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flow-rows", type=Path, default=FLOW_ROWS_CSV)
    parser.add_argument("--registry", type=Path, default=REGISTRY_CSV)
    parser.add_argument(
        "--continuation-plan",
        type=Path,
        help=(
            "Optional ICC continuation plan. Extended child results are selected when both "
            "the registry row and local force CSV exist; otherwise the plan's current best "
            "case is retained."
        ),
    )
    parser.add_argument(
        "--best-values-output",
        type=Path,
        default=DEFAULT_BEST_VALUES_CSV,
        help="CSV written when --continuation-plan is supplied.",
    )
    parser.add_argument(
        "--values-only",
        action="store_true",
        help=(
            "Write the plan-aware best-available values CSV without regenerating ICC/GCC "
            "tables or plots. Requires --continuation-plan."
        ),
    )
    return parser.parse_args()


def as_repo_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def finite_number(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) else None


def safe_pct(numerator: float, denominator: float) -> float:
    if not np.isfinite(numerator) or not np.isfinite(denominator) or abs(denominator) <= EPSILON:
        return math.nan
    return abs(numerator) / abs(denominator) * 100.0


def bool_text(value: object) -> str:
    return "PASS" if bool(value) else "FAIL"


def load_inputs(flow_rows_path: Path, registry_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not flow_rows_path.exists():
        raise FileNotFoundError(f"Missing Flow360 grid-convergence table: {flow_rows_path}")
    if not registry_path.exists():
        raise FileNotFoundError(f"Missing case registry: {registry_path}")
    flow = pd.read_csv(flow_rows_path)
    registry = pd.read_csv(registry_path)
    required = {"family", "grid_label", "case_name", "alpha", "N", "N_inv_cuberoot", *COEFFICIENTS}
    missing = required.difference(flow.columns)
    if missing:
        raise ValueError(f"{flow_rows_path} is missing columns: {sorted(missing)}")
    flow["family"] = flow["family"].astype(str)
    flow["grid_label"] = flow["grid_label"].astype(str)
    flow["case_name"] = flow["case_name"].astype(str)
    for column in ["alpha", "N", "N_inv_cuberoot", *COEFFICIENTS]:
        flow[column] = pd.to_numeric(flow[column], errors="coerce")
    flow = flow.dropna(subset=["alpha", "N", "N_inv_cuberoot"]).copy()
    return flow, registry


def force_csv(case_name: str) -> Path:
    return FORCE_DIR / f"{case_name}_total_forces.csv"


def read_force_history(path: Path) -> pd.DataFrame:
    df = correct_cmy_columns(
        pd.read_csv(path),
        source_is_raw=True,
        add_metadata=False,
    )
    if "pseudo_step" not in df.columns:
        df["pseudo_step"] = np.arange(len(df), dtype=float)
    for column in ["pseudo_step", *COEFFICIENTS]:
        if column not in df.columns:
            df[column] = np.nan
        df[column] = pd.to_numeric(df[column], errors="coerce")
    return df[["pseudo_step", *COEFFICIENTS]].sort_values("pseudo_step")


def registry_indexes(registry: pd.DataFrame) -> tuple[dict[str, pd.Series], dict[str, str]]:
    by_name: dict[str, pd.Series] = {}
    id_to_name: dict[str, str] = {}
    for _, row in registry.iterrows():
        name = str(row.get("case_name", ""))
        if name:
            by_name[name] = row
        case_id = str(row.get("case_id", ""))
        if case_id and case_id != "nan" and name:
            id_to_name[case_id] = name
    return by_name, id_to_name


def same_solution(row: pd.Series, family: str, grid_id: str, aoa: float) -> bool:
    row_family = str(row.get("family", ""))
    row_grid = str(row.get("grid_id", ""))
    row_aoa = finite_number(row.get("aoa_deg"))
    return (
        row_family == family
        and row_grid == grid_id
        and row_aoa is not None
        and math.isclose(row_aoa, aoa)
    )


def registry_chain(
    selected_case: str,
    family: str,
    grid_id: str,
    aoa: float,
    registry: pd.DataFrame,
) -> list[str]:
    by_name, id_to_name = registry_indexes(registry)
    chain: list[str] = []
    seen: set[str] = set()
    current = selected_case
    while current and current not in seen:
        seen.add(current)
        chain.append(current)
        row = by_name.get(current)
        if row is None:
            break
        parent_id = str(row.get("parent_case_id", ""))
        parent_name = id_to_name.get(parent_id, "")
        parent_row = by_name.get(parent_name)
        if (
            not parent_name
            or parent_row is None
            or not same_solution(parent_row, family, grid_id, aoa)
        ):
            break
        current = parent_name
    chain.reverse()
    return chain


def clean_complete_history(df: pd.DataFrame, step_column: str) -> pd.DataFrame:
    out = df.copy()
    out[step_column] = pd.to_numeric(out[step_column], errors="coerce")
    out = out.dropna(subset=[step_column]).sort_values(step_column)
    out = out.drop_duplicates(subset=[step_column], keep="last")
    out = out.rename(columns={step_column: "audit_step"})
    return out.reset_index(drop=True)


def load_selected_history(
    flow_row: pd.Series,
    registry: pd.DataFrame,
) -> tuple[pd.DataFrame, str, str, str, str]:
    family = str(flow_row["family"])
    grid_id = str(flow_row["grid_label"])
    aoa = float(flow_row["alpha"])
    case_name = str(flow_row["case_name"])
    prebuilt = PREBUILT_STITCHED.get((family, grid_id, aoa))
    if prebuilt is not None and prebuilt.exists():
        df = pd.read_csv(prebuilt)
        if not detect_likely_already_corrected(df):
            df = correct_cmy_columns(
                df,
                source_is_raw=False,
                add_metadata=False,
            )
        required = {"stitched_pseudo_step", *COEFFICIENTS}
        segment_names = {
            str(item) for item in df.get("case_name", pd.Series(dtype=str)).dropna().unique()
        }
        if required.issubset(df.columns) and case_name in segment_names:
            for column in COEFFICIENTS:
                df[column] = pd.to_numeric(df[column], errors="coerce")
            clean = clean_complete_history(
                df[["stitched_pseudo_step", *COEFFICIENTS]], "stitched_pseudo_step"
            )
            segments = ";".join(
                str(item) for item in df.get("case_name", pd.Series([case_name])).dropna().unique()
            )
            offsets: list[str] = []
            if {"case_name", "original_pseudo_step", "stitched_pseudo_step"}.issubset(df.columns):
                for segment_name, segment in df.groupby("case_name", sort=False):
                    offset = float(
                        pd.to_numeric(segment["stitched_pseudo_step"], errors="coerce").iloc[0]
                        - pd.to_numeric(segment["original_pseudo_step"], errors="coerce").iloc[0]
                    )
                    offsets.append(f"{segment_name}:{offset:g}")
            return clean, as_repo_path(prebuilt), "prebuilt_stitched", segments, ";".join(offsets)

    chain = registry_chain(case_name, family, grid_id, aoa, registry)
    available = [(name, force_csv(name)) for name in chain if force_csv(name).exists()]
    if not available:
        source = Path(str(flow_row.get("source_csv", force_csv(case_name))))
        if not source.is_absolute():
            source = REPO_ROOT / source
        if not source.exists():
            return pd.DataFrame(), as_repo_path(source), "missing", "", ""
        available = [(case_name, source)]

    segments: list[pd.DataFrame] = []
    paths: list[str] = []
    offset_records: list[str] = []
    previous_final: float | None = None
    for name, path in available:
        df = read_force_history(path)
        df = df.dropna(subset=["pseudo_step"]).sort_values("pseudo_step")
        if df.empty:
            continue
        first = float(df["pseudo_step"].iloc[0])
        if previous_final is None or first > previous_final:
            offset = 0.0
        else:
            offset = previous_final + 1.0 - first
        segment = df.copy()
        segment["audit_step"] = segment["pseudo_step"] + offset
        segment["segment_case_name"] = name
        segments.append(segment[["audit_step", *COEFFICIENTS, "segment_case_name"]])
        previous_final = float(segment["audit_step"].max())
        paths.append(as_repo_path(path))
        offset_records.append(f"{name}:{offset:g}")

    if not segments:
        return (
            pd.DataFrame(),
            ";".join(paths),
            "missing",
            ";".join(name for name, _ in available),
            "",
        )
    combined = pd.concat(segments, ignore_index=True)
    combined = combined.sort_values("audit_step").drop_duplicates(
        subset=["audit_step"], keep="last"
    )
    history_type = "registry_stitched" if len(segments) > 1 else "ordinary"
    return (
        combined.reset_index(drop=True),
        ";".join(paths),
        history_type,
        ";".join(name for name, _ in available),
        ";".join(offset_records),
    )


def resolve_cli_path(path: Path) -> Path:
    return path if path.is_absolute() else REPO_ROOT / path


def final_finite_value(history: pd.DataFrame, coefficient: str) -> float:
    values = pd.to_numeric(history[coefficient], errors="coerce").dropna()
    return float(values.iloc[-1]) if not values.empty else math.nan


def final_window_mean(history: pd.DataFrame, coefficient: str, fraction: float = 0.05) -> float:
    clean = history[["audit_step", coefficient]].copy()
    clean["audit_step"] = pd.to_numeric(clean["audit_step"], errors="coerce")
    clean[coefficient] = pd.to_numeric(clean[coefficient], errors="coerce")
    clean = clean.dropna().sort_values("audit_step")
    if clean.empty:
        return math.nan
    first_step = float(clean["audit_step"].iloc[0])
    final_step = float(clean["audit_step"].iloc[-1])
    threshold = final_step - fraction * (final_step - first_step)
    return float(clean.loc[clean["audit_step"].ge(threshold), coefficient].mean())


def direct_history_details(case_name: str) -> tuple[str, int, float]:
    path = force_csv(case_name)
    if not path.exists():
        return as_repo_path(path), 0, math.nan
    history = read_force_history(path)
    steps = pd.to_numeric(history["pseudo_step"], errors="coerce").dropna()
    final_step = float(steps.iloc[-1]) if not steps.empty else math.nan
    return as_repo_path(path), len(history), final_step


def apply_continuation_plan(
    flow: pd.DataFrame,
    registry: pd.DataFrame,
    plan_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    plan = pd.read_csv(plan_path)
    required = {
        "family",
        "grid_id",
        "aoa_deg",
        "audit_case_name",
        "audit_overall_status",
        "recommended_more_iterations",
        "current_best_case_name",
        "action",
        "proposed_child_case_name",
    }
    missing = required.difference(plan.columns)
    if missing:
        raise ValueError(f"{plan_path} is missing columns: {sorted(missing)}")

    updated = flow.copy()
    updated["family"] = updated["family"].astype(str)
    updated["grid_label"] = updated["grid_label"].astype(str)
    registry_by_name = {str(row.case_name): row for row in registry.itertuples(index=False)}
    records: list[dict[str, object]] = []

    for plan_row in plan.itertuples(index=False):
        family = str(plan_row.family)
        grid_id = str(plan_row.grid_id)
        aoa = float(plan_row.aoa_deg)
        current_case = str(plan_row.current_best_case_name)
        proposed_raw = getattr(plan_row, "proposed_child_case_name", "")
        proposed_case = "" if pd.isna(proposed_raw) else str(proposed_raw).strip()
        extension_requested = str(plan_row.action).startswith("EXTEND")
        child_available = bool(
            extension_requested
            and proposed_case
            and proposed_case in registry_by_name
            and force_csv(proposed_case).exists()
        )
        selected_case = proposed_case if child_available else current_case
        if child_available:
            values_status = "EXTENDED_RESULT_AVAILABLE"
            selection_reason = "selected registered extended child with a local force CSV"
        elif extension_requested:
            values_status = "AWAITING_EXTENSION_RESULT"
            selection_reason = (
                "retained current best case until the proposed child result is available"
            )
        else:
            values_status = "KEPT_AUDIT_PASS"
            selection_reason = "case passed the provisional ICC audit; retained current best result"

        mask = (
            updated["family"].eq(family)
            & updated["grid_label"].eq(grid_id)
            & np.isclose(updated["alpha"], aoa)
        )
        if int(mask.sum()) != 1:
            raise ValueError(
                f"Expected one flow row for family={family}, grid={grid_id}, AoA={aoa:g}; "
                f"found {int(mask.sum())}."
            )
        row_index = updated.index[mask][0]
        flow_row = updated.loc[row_index].copy()
        flow_row["case_name"] = selected_case
        history, history_path, history_type, segments, offsets = load_selected_history(
            flow_row, registry
        )
        if history.empty:
            raise FileNotFoundError(
                f"No local force history found for selected case {selected_case} "
                f"(family={family}, grid={grid_id}, AoA={aoa:g})."
            )

        updated.at[row_index, "case_name"] = selected_case
        final_values = {
            coefficient: final_finite_value(history, coefficient) for coefficient in COEFFICIENTS
        }
        for coefficient, value in final_values.items():
            updated.at[row_index, coefficient] = value

        selected_registry_row = registry_by_name.get(selected_case)
        selected_case_id = (
            str(getattr(selected_registry_row, "case_id", ""))
            if selected_registry_row is not None
            else ""
        )
        source_csv, n_force_rows, raw_final_step = direct_history_details(selected_case)
        cumulative_steps = pd.to_numeric(history["audit_step"], errors="coerce").dropna()
        cumulative_final_step = (
            float(cumulative_steps.iloc[-1]) if not cumulative_steps.empty else math.nan
        )
        records.append(
            {
                "family": family,
                "grid_id": grid_id,
                "aoa_deg": aoa,
                "audit_case_name": str(plan_row.audit_case_name),
                "audit_overall_status": str(plan_row.audit_overall_status),
                "recommended_more_iterations": bool(plan_row.recommended_more_iterations),
                "action": str(plan_row.action),
                "current_best_case_name": current_case,
                "proposed_child_case_name": proposed_case,
                "child_result_available": child_available,
                "selected_case_name": selected_case,
                "selected_case_id": selected_case_id,
                "values_status": values_status,
                "selection_reason": selection_reason,
                "source_csv": source_csv,
                "history_path": history_path,
                "history_type": history_type,
                "history_segments": segments,
                "segment_offsets": offsets,
                "n_force_rows": n_force_rows,
                "raw_final_pseudo_step": raw_final_step,
                "cumulative_points": len(history),
                "cumulative_final_pseudo_step": cumulative_final_step,
                "CL_final": final_values["CL"],
                "CD_final": final_values["CD"],
                "CMy_final": final_values["CMy"],
                "CL_mean_last_5pct": final_window_mean(history, "CL"),
                "CD_mean_last_5pct": final_window_mean(history, "CD"),
                "CMy_mean_last_5pct": final_window_mean(history, "CMy"),
            }
        )

    selection = (
        pd.DataFrame(records).sort_values(["family", "grid_id", "aoa_deg"]).reset_index(drop=True)
    )
    return updated, selection


def autocorrelation_peak(values: np.ndarray) -> float:
    if len(values) < 20:
        return math.nan
    x = np.asarray(values, dtype=float)
    coordinate = np.linspace(0.0, 1.0, len(x))
    slope, intercept = np.polyfit(coordinate, x, 1)
    residual = x - (slope * coordinate + intercept)
    scale = float(np.std(residual))
    if scale <= EPSILON:
        return 0.0
    residual -= residual.mean()
    max_lag = min(len(residual) // 3, 100)
    correlations: list[float] = []
    for lag in range(2, max_lag + 1):
        left = residual[:-lag]
        right = residual[lag:]
        if len(left) < 5 or np.std(left) <= EPSILON or np.std(right) <= EPSILON:
            continue
        correlations.append(float(np.corrcoef(left, right)[0, 1]))
    return max(correlations) if correlations else math.nan


def compute_window_metrics(
    case_name: str,
    family: str,
    grid_id: str,
    aoa: float,
    coefficient: str,
    history: pd.DataFrame,
    history_path: str,
    history_type: str,
    history_segments: str,
    segment_offsets: str,
) -> list[dict[str, object]]:
    clean = history[["audit_step", coefficient]].copy()
    clean[coefficient] = pd.to_numeric(clean[coefficient], errors="coerce")
    clean = clean.dropna(subset=["audit_step", coefficient]).sort_values("audit_step")
    clean = clean.drop_duplicates(subset=["audit_step"], keep="last").reset_index(drop=True)
    if clean.empty:
        return []
    first_step = float(clean["audit_step"].iloc[0])
    step_span = float(clean["audit_step"].iloc[-1]) - first_step
    if len(clean) == 1 or step_span <= 0.0:
        clean["global_x"] = 1.0
    else:
        clean["global_x"] = (clean["audit_step"] - first_step) / step_span
    total_points = len(clean)
    final_step = float(clean["audit_step"].iloc[-1])
    records: list[dict[str, object]] = []
    for fraction in WINDOWS:
        window = clean[clean["global_x"].ge(1.0 - fraction)].copy()
        values = window[coefficient].to_numpy(dtype=float)
        x = window["global_x"].to_numpy(dtype=float)
        mean = float(np.mean(values))
        std_population = float(np.std(values, ddof=0))
        std_sample = float(np.std(values, ddof=1)) if len(values) > 1 else math.nan
        if len(values) > 1 and np.ptp(x) > 0:
            slope = float(np.polyfit(x, values, 1)[0])
        else:
            slope = 0.0
        predicted_change = slope * fraction
        minimum = float(np.min(values))
        maximum = float(np.max(values))
        value_range = maximum - minimum
        records.append(
            {
                "case_name": case_name,
                "family": family,
                "grid_id": grid_id,
                "aoa_deg": aoa,
                "coefficient": coefficient,
                "history_path": history_path,
                "history_type": history_type,
                "history_segments": history_segments,
                "segment_offsets": segment_offsets,
                "total_points": total_points,
                "final_pseudo_step": final_step,
                "window_fraction": fraction,
                "window_count": len(window),
                "window_first_step": float(window["audit_step"].iloc[0]),
                "window_final_step": float(window["audit_step"].iloc[-1]),
                "mean": mean,
                "std_sample": std_sample,
                "std_population": std_population,
                "std_pct": safe_pct(std_population, mean),
                "slope_global_normalized_x": slope,
                "predicted_window_change": predicted_change,
                "predicted_window_change_pct": safe_pct(predicted_change, mean),
                "minimum": minimum,
                "maximum": maximum,
                "range": value_range,
                "range_pct": safe_pct(value_range, mean),
            }
        )
    return records


def coefficient_status_from_windows(
    metrics: list[dict[str, object]],
    history: pd.DataFrame,
    coefficient: str,
    segments: str,
) -> dict[str, object]:
    by_fraction = {round(float(row["window_fraction"]), 2): row for row in metrics}
    w20, w10, w05 = by_fraction[0.20], by_fraction[0.10], by_fraction[0.05]
    means = [float(w20["mean"]), float(w10["mean"]), float(w05["mean"])]
    stds = [
        float(w20["std_population"]),
        float(w10["std_population"]),
        float(w05["std_population"]),
    ]
    slopes = [
        float(w20["slope_global_normalized_x"]),
        float(w10["slope_global_normalized_x"]),
        float(w05["slope_global_normalized_x"]),
    ]
    max_pairwise = max(abs(means[i] - means[j]) for i in range(3) for j in range(i + 1, 3))
    mean_spread = max(means) - min(means)
    mean_spread_pct = safe_pct(mean_spread, means[0])
    normalized_drift20_pct = safe_pct(slopes[0] * 0.20, means[0])
    std_spread = max(stds) - min(stds)
    if abs(stds[0]) <= EPSILON:
        std_spread_pct = 0.0 if abs(std_spread) <= EPSILON else math.nan
    else:
        std_spread_pct = std_spread / abs(stds[0]) * 100.0
    mean_pass = bool(np.isfinite(mean_spread_pct) and mean_spread_pct < 1.0)
    slope_zero_pass = bool(np.isfinite(normalized_drift20_pct) and normalized_drift20_pct < 1.0)
    slope_order_pass = abs(slopes[2]) < abs(slopes[1]) < abs(slopes[0])
    w20_near_zero_slope_pass = abs(slopes[0]) <= NEAR_ZERO_NORMALIZED_SLOPE
    near_zero_slope_pass = w20_near_zero_slope_pass
    slope_order_or_near_zero_pass = slope_order_pass or near_zero_slope_pass
    steady_std_pass = bool(np.isfinite(float(w20["std_pct"])) and float(w20["std_pct"]) < 1.0)
    oscillatory_std_pass = bool(np.isfinite(std_spread_pct) and std_spread_pct < 1.0)
    steady_icc_pass = mean_pass and slope_order_or_near_zero_pass and steady_std_pass
    oscillatory_icc_pass = mean_pass and slope_order_or_near_zero_pass and oscillatory_std_pass

    coefficient_history = history[["audit_step", coefficient]].dropna().sort_values("audit_step")
    n20 = int(w20["window_count"])
    tail_values = coefficient_history[coefficient].tail(n20).to_numpy(dtype=float)
    ac_peak = autocorrelation_peak(tail_values)
    persistent_variation = bool(float(w20["std_pct"]) >= 0.05)
    defensible_oscillation = bool(
        oscillatory_icc_pass and np.isfinite(ac_peak) and ac_peak >= 0.50 and persistent_variation
    )
    if steady_icc_pass:
        classification = "STEADY"
        classification_reason = "All provisional steady ICC checks pass."
    elif defensible_oscillation:
        classification = "OSCILLATORY_CANDIDATE"
        classification_reason = "Oscillatory checks pass with stable standard deviation and detrended W20 autocorrelation >= 0.50."
    else:
        classification = "NEEDS_MORE_ITERATIONS"
        failed = [
            label
            for label, passed in [
                ("mean", mean_pass),
                ("slope-order-or-W20-near-zero", slope_order_or_near_zero_pass),
                ("steady-std", steady_std_pass),
            ]
            if not passed
        ]
        classification_reason = "Failed provisional steady checks: " + ", ".join(failed)

    notes: list[str] = [f"segments={segments}"]
    if abs(means[0]) < NEAR_ZERO_MEAN:
        notes.append(
            f"near-zero mean flag: abs(mean20) < {NEAR_ZERO_MEAN:g}; percentage metrics are sensitive"
        )
    return {
        "case_name": w20["case_name"],
        "family": w20["family"],
        "grid_id": w20["grid_id"],
        "aoa_deg": w20["aoa_deg"],
        "coefficient": coefficient,
        "mean20": means[0],
        "mean10": means[1],
        "mean05": means[2],
        "mean_spread_pct": mean_spread_pct,
        "max_pairwise_mean_difference": max_pairwise,
        "mean_denominator": abs(means[0]),
        "slope20": slopes[0],
        "slope10": slopes[1],
        "slope05": slopes[2],
        "normalized_drift20_pct": normalized_drift20_pct,
        "std20_pct": w20["std_pct"],
        "std_spread_pct": std_spread_pct,
        "mean_pass": mean_pass,
        "slope_zero_pass": slope_zero_pass,
        "slope_order_pass": slope_order_pass,
        "near_zero_normalized_slope_threshold": NEAR_ZERO_NORMALIZED_SLOPE,
        "w20_near_zero_slope_pass": w20_near_zero_slope_pass,
        "near_zero_slope_pass": near_zero_slope_pass,
        "slope_order_or_near_zero_pass": slope_order_or_near_zero_pass,
        "steady_std_pass": steady_std_pass,
        "oscillatory_std_pass": oscillatory_std_pass,
        "steady_icc_pass": steady_icc_pass,
        "oscillatory_icc_pass": oscillatory_icc_pass,
        "recommended_classification": classification,
        "classification_reason": classification_reason,
        "autocorrelation_peak_w20": ac_peak,
        "defensible_oscillatory_candidate": defensible_oscillation,
        "official_or_provisional": "PROVISIONAL_ICC",
        "notes": "; ".join(notes),
    }


def run_icc(
    flow: pd.DataFrame,
    registry: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    window_records: list[dict[str, object]] = []
    status_records: list[dict[str, object]] = []
    missing: list[str] = []
    for row in flow.sort_values(["family", "grid_label", "alpha"]).itertuples(index=False):
        flow_row = pd.Series(row._asdict())
        history, history_path, history_type, segments, offsets = load_selected_history(
            flow_row, registry
        )
        if history.empty:
            missing.append(str(flow_row["case_name"]))
            continue
        for coefficient in COEFFICIENTS:
            metrics = compute_window_metrics(
                case_name=str(flow_row["case_name"]),
                family=str(flow_row["family"]),
                grid_id=str(flow_row["grid_label"]),
                aoa=float(flow_row["alpha"]),
                coefficient=coefficient,
                history=history,
                history_path=history_path,
                history_type=history_type,
                history_segments=segments,
                segment_offsets=offsets,
            )
            if not metrics:
                missing.append(f"{flow_row['case_name']}:{coefficient}")
                continue
            window_records.extend(metrics)
            status_records.append(
                coefficient_status_from_windows(metrics, history, coefficient, segments)
            )

    windows = pd.DataFrame(window_records)
    statuses = pd.DataFrame(status_records)
    case_records: list[dict[str, object]] = []
    for key, group in statuses.groupby(["case_name", "family", "grid_id", "aoa_deg"], sort=True):
        case_name, family, grid_id, aoa = key
        classification_by_coefficient = {
            str(row.coefficient): str(row.recommended_classification)
            for row in group.itertuples(index=False)
        }
        coeff_status = {
            coefficient: classification_by_coefficient.get(coefficient, "MISSING")
            for coefficient in COEFFICIENTS
        }
        all_steady = bool(group["steady_icc_pass"].astype(bool).all())
        all_oscillatory_criteria = bool(group["oscillatory_icc_pass"].astype(bool).all())
        established_oscillation_evidence = bool(
            group["defensible_oscillatory_candidate"].astype(bool).any()
        )
        coefficient_path_pass = group["steady_icc_pass"].astype(bool) | group[
            "oscillatory_icc_pass"
        ].astype(bool)
        if all_steady:
            overall = "PASS_STEADY"
        elif all_oscillatory_criteria and established_oscillation_evidence:
            overall = "PASS_OSCILLATORY"
        elif bool(coefficient_path_pass.any()):
            overall = "MIXED"
        else:
            overall = "FAIL/NEEDS_MORE_ITERATIONS"
        case_records.append(
            {
                "case_name": case_name,
                "family": family,
                "grid_id": grid_id,
                "aoa_deg": aoa,
                "CL_status": coeff_status["CL"],
                "CD_status": coeff_status["CD"],
                "CMy_status": coeff_status["CMy"],
                "all_steady_criteria_pass": all_steady,
                "all_oscillatory_criteria_pass": all_oscillatory_criteria,
                "established_oscillation_evidence": established_oscillation_evidence,
                "coefficient_path_pass_count": int(coefficient_path_pass.sum()),
                "overall_case_status": overall,
                "recommended_more_iterations": overall not in {"PASS_STEADY", "PASS_OSCILLATORY"},
                "notes": "ICC is advisory; failure indicates additional iterations may help.",
            }
        )
    return windows, statuses, pd.DataFrame(case_records), sorted(set(missing))


def icc_lookup(statuses: pd.DataFrame) -> dict[tuple[str, str, float, str], dict[str, object]]:
    result: dict[tuple[str, str, float, str], dict[str, object]] = {}
    for row in statuses.to_dict("records"):
        key = (
            str(row["family"]),
            str(row["grid_id"]),
            float(row["aoa_deg"]),
            str(row["coefficient"]),
        )
        row["icc_acceptable"] = bool(row["steady_icc_pass"] or row["oscillatory_icc_pass"])
        result[key] = row
    return result


def compute_gcc(
    flow: pd.DataFrame,
    statuses: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    lookup = icc_lookup(statuses)
    adjacent_records: list[dict[str, object]] = []
    status_records: list[dict[str, object]] = []
    for (family, aoa), base_group in flow.groupby(["family", "alpha"], sort=True):
        for coefficient in COEFFICIENTS:
            group = base_group.dropna(subset=["N", "N_inv_cuberoot", coefficient]).copy()
            group = group.sort_values("N_inv_cuberoot", ascending=False).drop_duplicates(
                subset=["N"], keep="last"
            )
            rows = list(group.itertuples(index=False))
            for coarse, fine in zip(rows[:-1], rows[1:]):
                coarse_value = float(getattr(coarse, coefficient))
                fine_value = float(getattr(fine, coefficient))
                delta = fine_value - coarse_value
                coarse_key = (str(family), str(coarse.grid_label), float(aoa), coefficient)
                fine_key = (str(family), str(fine.grid_label), float(aoa), coefficient)
                adjacent_records.append(
                    {
                        "family": family,
                        "aoa_deg": aoa,
                        "coefficient": coefficient,
                        "coarser_grid": coarse.grid_label,
                        "finer_grid": fine.grid_label,
                        "coarser_N": coarse.N,
                        "finer_N": fine.N,
                        "coarser_h": coarse.N_inv_cuberoot,
                        "finer_h": fine.N_inv_cuberoot,
                        "coarser_value": coarse_value,
                        "finer_value": fine_value,
                        "delta": delta,
                        "abs_delta": abs(delta),
                        "relative_delta_pct": safe_pct(delta, fine_value),
                        "coarser_icc_pass": bool(
                            lookup.get(coarse_key, {}).get("icc_acceptable", False)
                        ),
                        "finer_icc_pass": bool(
                            lookup.get(fine_key, {}).get("icc_acceptable", False)
                        ),
                    }
                )

            grid_count = len(rows)
            if grid_count < 3:
                status_records.append(
                    {
                        "family": family,
                        "aoa_deg": aoa,
                        "coefficient": coefficient,
                        "grid_count": grid_count,
                        "three_finest_grids": "",
                        "three_finest_N": "",
                        "three_finest_h": "",
                        "three_finest_values": "",
                        "delta_coarse_medium": math.nan,
                        "delta_medium_fine": math.nan,
                        "flattening_ratio": math.nan,
                        "monotonicity": "INSUFFICIENT_GRIDS",
                        "finest_relative_difference_pct": math.nan,
                        "finest_point_reversal": False,
                        "finest_three_icc_pass": False,
                        "gcc_status": "GCC_INSUFFICIENT",
                        "notes": "Fewer than three distinct N values.",
                    }
                )
                continue

            three = rows[-3:]
            values = [float(getattr(row, coefficient)) for row in three]
            d1 = values[1] - values[0]
            d2 = values[2] - values[1]
            if abs(d1) <= EPSILON:
                ratio = math.nan
                monotonicity = "AMBIGUOUS"
            else:
                ratio = abs(d2) / abs(d1)
                same_sign = d1 * d2 > 0
                if ratio < 1.0 and same_sign:
                    monotonicity = "MONOTONIC_FLATTENING"
                elif ratio < 1.0 and d1 * d2 < 0:
                    monotonicity = "OSCILLATORY_FLATTENING"
                elif ratio >= 1.0:
                    monotonicity = "NOT_FLATTENING"
                else:
                    monotonicity = "AMBIGUOUS"
            icc_passes = [
                bool(
                    lookup.get(
                        (str(family), str(row.grid_label), float(aoa), coefficient),
                        {},
                    ).get("icc_acceptable", False)
                )
                for row in three
            ]
            all_icc = all(icc_passes)
            if monotonicity in {"MONOTONIC_FLATTENING", "OSCILLATORY_FLATTENING"}:
                gcc_status = "GCC_SUPPORTED" if all_icc else "GCC_TREND_ONLY"
            elif monotonicity == "INSUFFICIENT_GRIDS":
                gcc_status = "GCC_INSUFFICIENT"
            else:
                gcc_status = "GCC_NOT_DEMONSTRATED"
            status_records.append(
                {
                    "family": family,
                    "aoa_deg": aoa,
                    "coefficient": coefficient,
                    "grid_count": grid_count,
                    "three_finest_grids": ";".join(str(row.grid_label) for row in three),
                    "three_finest_N": ";".join(f"{float(row.N):g}" for row in three),
                    "three_finest_h": ";".join(
                        f"{float(row.N_inv_cuberoot):.10g}" for row in three
                    ),
                    "three_finest_values": ";".join(f"{value:.10g}" for value in values),
                    "delta_coarse_medium": d1,
                    "delta_medium_fine": d2,
                    "flattening_ratio": ratio,
                    "monotonicity": monotonicity,
                    "finest_relative_difference_pct": safe_pct(d2, values[2]),
                    "finest_point_reversal": d1 * d2 < 0,
                    "finest_three_icc_pass": all_icc,
                    "gcc_status": gcc_status,
                    "notes": "Qualitative GCC audit only; no claim of formal asymptotic convergence.",
                }
            )
    return pd.DataFrame(adjacent_records), pd.DataFrame(status_records)


def coefficient_marker_status(
    lookup: dict[tuple[str, str, float, str], dict[str, object]],
    family: str,
    grid_id: str,
    aoa: float,
    coefficient: str,
) -> str:
    row = lookup.get((family, grid_id, aoa, coefficient))
    if row is None:
        return "missing"
    if bool(row["steady_icc_pass"]):
        return "steady"
    if bool(row["oscillatory_icc_pass"]):
        return "oscillatory"
    return "fail"


def plot_icc_grid(
    flow: pd.DataFrame,
    statuses: pd.DataFrame,
    gcc_statuses: pd.DataFrame,
    windows: pd.DataFrame,
    aoas: tuple[float, float, float],
    out_path: Path,
    errorbars: bool = False,
) -> None:
    lookup = icc_lookup(statuses)
    std_lookup: dict[tuple[str, str, float, str], float] = {}
    w20 = windows[np.isclose(windows["window_fraction"], 0.20)]
    for row in w20.itertuples(index=False):
        std_lookup[
            (str(row.family), str(row.grid_id), float(row.aoa_deg), str(row.coefficient))
        ] = float(row.std_population)
    gcc_lookup = {
        (str(row.family), float(row.aoa_deg), str(row.coefficient)): str(row.monotonicity)
        for row in gcc_statuses.itertuples(index=False)
    }
    fig, axes = plt.subplots(3, 3, figsize=(17, 11))
    fig.patch.set_facecolor("white")
    for col, aoa in enumerate(aoas):
        aoa_rows = flow[np.isclose(flow["alpha"], aoa)]
        for row_index, coefficient in enumerate(COEFFICIENTS):
            ax = axes[row_index, col]
            ax.set_facecolor("white")
            status_lines: list[str] = []
            for family, (label, color, marker) in FAMILY_STYLES.items():
                group = aoa_rows[aoa_rows["family"].eq(family)].sort_values(
                    "N_inv_cuberoot", ascending=False
                )
                if group.empty:
                    continue
                ax.plot(
                    group["N_inv_cuberoot"],
                    group[coefficient],
                    color=color,
                    linewidth=2.0,
                    alpha=0.92,
                    zorder=2,
                )
                for point in group.itertuples(index=False):
                    state = coefficient_marker_status(
                        lookup,
                        family,
                        str(point.grid_label),
                        float(aoa),
                        coefficient,
                    )
                    x = float(point.N_inv_cuberoot)
                    y = float(getattr(point, coefficient))
                    if errorbars:
                        std = std_lookup.get(
                            (family, str(point.grid_label), float(aoa), coefficient), math.nan
                        )
                        if np.isfinite(std):
                            ax.errorbar(
                                x,
                                y,
                                yerr=std,
                                fmt="none",
                                color=color,
                                alpha=0.55,
                                capsize=2,
                                zorder=1,
                            )
                    if state == "steady":
                        ax.plot(
                            x,
                            y,
                            marker=marker,
                            color=color,
                            markerfacecolor=color,
                            markersize=6.5,
                            zorder=4,
                        )
                    elif state == "oscillatory":
                        ax.plot(
                            x,
                            y,
                            marker=marker,
                            color=color,
                            markerfacecolor=color,
                            markerfacecoloralt="white",
                            fillstyle="left",
                            markersize=6.5,
                            zorder=4,
                        )
                    elif state == "fail":
                        ax.plot(
                            x,
                            y,
                            marker=marker,
                            color=color,
                            markerfacecolor="white",
                            markersize=6.5,
                            zorder=4,
                        )
                    else:
                        ax.plot(x, y, marker="x", color=color, markersize=7.0, zorder=4)
                monotonicity = gcc_lookup.get((family, float(aoa), coefficient), "INSUFFICIENT")
                short = {
                    "MONOTONIC_FLATTENING": "monotonic flattening",
                    "OSCILLATORY_FLATTENING": "oscillatory flattening",
                    "NOT_FLATTENING": "not flattening",
                    "AMBIGUOUS": "ambiguous",
                    "INSUFFICIENT_GRIDS": "insufficient",
                }.get(monotonicity, monotonicity.lower().replace("_", " "))
                status_lines.append(f"F{family}: {short}")
            ax.text(
                0.02,
                0.98,
                "\n".join(status_lines),
                transform=ax.transAxes,
                va="top",
                fontsize=7.4,
                bbox={"facecolor": "white", "alpha": 0.76, "edgecolor": "0.82", "pad": 2.5},
            )
            ax.grid(True, alpha=0.25)
            if row_index == 0:
                ax.set_title(f"AoA {aoa:g} deg", fontsize=13)
            if col == 0:
                ax.set_ylabel(coefficient, fontsize=12)
            if row_index == 2:
                ax.set_xlabel(r"$N^{-1/3}$ (finer $\leftarrow$)", fontsize=11)
            ax.tick_params(labelsize=9)

    family_handles = [
        Line2D([0], [0], color=color, marker=marker, linewidth=2.2, label=label)
        for label, color, marker in FAMILY_STYLES.values()
    ]
    status_handles = [
        Line2D(
            [0],
            [0],
            color="0.2",
            marker="o",
            markerfacecolor="0.2",
            linestyle="none",
            label="steady ICC pass",
        ),
        Line2D(
            [0],
            [0],
            color="0.2",
            marker="o",
            markerfacecolor="0.2",
            markerfacecoloralt="white",
            fillstyle="left",
            linestyle="none",
            label="oscillatory ICC candidate",
        ),
        Line2D(
            [0],
            [0],
            color="0.2",
            marker="o",
            markerfacecolor="white",
            linestyle="none",
            label="ICC needs more iterations",
        ),
        Line2D([0], [0], color="0.2", marker="x", linestyle="none", label="history missing"),
    ]
    title = "Flow360 grid convergence with provisional ICC status"
    if errorbars:
        title += " and W20 iterative variation"
    fig.suptitle(title, fontsize=18, y=0.985)
    note = (
        "Error bars are +/-1 population standard deviation over W20; they are iterative variation, not mesh uncertainty."
        if errorbars
        else "Filled/half/open markers indicate steady pass, oscillatory candidate, or ICC needs more iterations."
    )
    fig.text(0.5, 0.948, note, ha="center", va="center", fontsize=10.5, color="0.28")
    fig.legend(
        handles=family_handles + status_handles,
        loc="center right",
        bbox_to_anchor=(0.995, 0.52),
        fontsize=8.5,
        frameon=True,
    )
    fig.tight_layout(rect=(0.035, 0.04, 0.82, 0.93), w_pad=2.0, h_pad=1.8)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=250, facecolor="white")
    plt.close(fig)


def finest_presentation_table(flow: pd.DataFrame, statuses: pd.DataFrame) -> list[str]:
    status_lookup = {
        (str(row.family), str(row.grid_id), float(row.aoa_deg), str(row.coefficient)): str(
            row.recommended_classification
        )
        for row in statuses.itertuples(index=False)
    }
    lines = [
        "| Family | AoA | Finest grid | CL / ICC | CD / ICC | CMy / ICC |",
        "| --- | ---: | --- | --- | --- | --- |",
    ]
    focus = flow[flow["alpha"].isin(PRESENTATION_AOAS)]
    for (family, aoa), group in focus.groupby(["family", "alpha"], sort=True):
        row = group.sort_values("N", ascending=False).iloc[0]
        grid_id = str(row["grid_label"])
        cells: list[str] = []
        for coefficient in COEFFICIENTS:
            status = status_lookup.get((str(family), grid_id, float(aoa), coefficient), "MISSING")
            cells.append(f"{float(row[coefficient]):.6g} / {status}")
        lines.append(f"| {family} | {aoa:g} | {grid_id} | {cells[0]} | {cells[1]} | {cells[2]} |")
    return lines


def family1_aoa10_cd_details(
    gcc: pd.DataFrame,
    windows: pd.DataFrame,
    statuses: pd.DataFrame,
) -> dict[str, object]:
    match = gcc[
        gcc["family"].astype(str).eq("1")
        & np.isclose(gcc["aoa_deg"], 10.0)
        & gcc["coefficient"].eq("CD")
    ]
    if match.empty:
        return {}
    row = match.iloc[0]
    grids = str(row["three_finest_grids"]).split(";")
    values = [float(item) for item in str(row["three_finest_values"]).split(";")]
    ns = [float(item) for item in str(row["three_finest_N"]).split(";")]
    hs = [float(item) for item in str(row["three_finest_h"]).split(";")]
    stds: list[float] = []
    ranges: list[float] = []
    icc_states: list[str] = []
    for grid_id in grids:
        window = windows[
            windows["family"].astype(str).eq("1")
            & windows["grid_id"].astype(str).eq(grid_id)
            & np.isclose(windows["aoa_deg"], 10.0)
            & windows["coefficient"].eq("CD")
            & np.isclose(windows["window_fraction"], 0.20)
        ]
        status = statuses[
            statuses["family"].astype(str).eq("1")
            & statuses["grid_id"].astype(str).eq(grid_id)
            & np.isclose(statuses["aoa_deg"], 10.0)
            & statuses["coefficient"].eq("CD")
        ]
        stds.append(float(window.iloc[0]["std_population"]) if not window.empty else math.nan)
        ranges.append(float(window.iloc[0]["range"]) if not window.empty else math.nan)
        icc_states.append(
            str(status.iloc[0]["recommended_classification"]) if not status.empty else "MISSING"
        )
    delta = float(row["delta_medium_fine"])
    previous = float(row["delta_coarse_medium"])
    combined_std = (
        math.sqrt(stds[1] ** 2 + stds[2] ** 2) if all(np.isfinite(stds[1:])) else math.nan
    )
    within_combined_std = bool(np.isfinite(combined_std) and abs(delta) <= combined_std)
    within_either_range = bool(
        all(np.isfinite(ranges[1:])) and abs(delta) <= max(ranges[1], ranges[2])
    )
    return {
        "grids": grids,
        "N": ns,
        "h": hs,
        "values": values,
        "delta_previous": previous,
        "delta_finest": delta,
        "flattening_ratio": float(row["flattening_ratio"]),
        "reversal": bool(row["finest_point_reversal"]),
        "icc_states": icc_states,
        "stds": stds,
        "ranges": ranges,
        "combined_std": combined_std,
        "within_combined_std": within_combined_std,
        "within_either_range": within_either_range,
        "gcc_status": str(row["gcc_status"]),
        "monotonicity": str(row["monotonicity"]),
    }


def markdown_list(items: list[str]) -> str:
    return ", ".join(f"`{item}`" for item in items) if items else "None"


def dataframe_markdown_table(frame: pd.DataFrame, index_label: str) -> list[str]:
    columns = [str(column) for column in frame.columns]
    lines = [
        "| " + " | ".join([index_label, *columns]) + " |",
        "| " + " | ".join(["---", *["---:" for _ in columns]]) + " |",
    ]
    for index, row in frame.iterrows():
        values = [
            str(int(row[column])) if float(row[column]).is_integer() else f"{float(row[column]):g}"
            for column in frame.columns
        ]
        lines.append("| " + " | ".join([f"{float(index):g}", *values]) + " |")
    return lines


def build_icc_requirements_case_table(
    windows: pd.DataFrame,
    statuses: pd.DataFrame,
    cases: pd.DataFrame,
) -> pd.DataFrame:
    """Build a readable case/coefficient table with every ICC gate and metric."""
    case_lookup = cases.set_index("case_name").to_dict(orient="index")
    window_lookup = {
        (
            str(row["case_name"]),
            str(row["coefficient"]),
            round(float(row["window_fraction"]), 2),
        ): row
        for row in windows.to_dict("records")
    }
    coefficient_order = {"CL": 0, "CD": 1, "CMy": 2}
    records: list[dict[str, object]] = []

    for status in statuses.to_dict("records"):
        case_name = str(status["case_name"])
        coefficient = str(status["coefficient"])
        case = case_lookup[case_name]
        w20 = window_lookup[(case_name, coefficient, 0.20)]
        w10 = window_lookup[(case_name, coefficient, 0.10)]
        w05 = window_lookup[(case_name, coefficient, 0.05)]

        mean_pass = bool(status["mean_pass"])
        slope_pass = bool(status["slope_order_or_near_zero_pass"])
        steady_sd_pass = bool(status["steady_std_pass"])
        oscillatory_sd_pass = bool(status["oscillatory_std_pass"])
        steady_pass = bool(status["steady_icc_pass"])
        oscillatory_formula_pass = bool(status["oscillatory_icc_pass"])
        oscillatory_evidence = bool(status["defensible_oscillatory_candidate"])

        if steady_pass:
            coefficient_result = "PASS_STEADY"
            selected_path = "STEADY"
        elif oscillatory_evidence:
            coefficient_result = "PASS_OSCILLATORY"
            selected_path = "OSCILLATORY"
        else:
            coefficient_result = "FAIL_NEEDS_MORE_ITERATIONS"
            selected_path = ""

        case_status = str(case["overall_case_status"])
        if case_status.startswith("PASS_"):
            case_result = "PASS"
        elif case_status == "MIXED":
            case_result = "PARTIAL"
        else:
            case_result = "FAIL"

        failed_steady = [
            label
            for label, passed in (
                ("MEAN_VARIATION", mean_pass),
                ("SLOPE", slope_pass),
                ("W20_STANDARD_DEVIATION", steady_sd_pass),
            )
            if not passed
        ]
        failed_oscillatory = [
            label
            for label, passed in (
                ("MEAN_VARIATION", mean_pass),
                ("SLOPE", slope_pass),
                ("STANDARD_DEVIATION_VARIATION", oscillatory_sd_pass),
                ("ESTABLISHED_OSCILLATION_EVIDENCE", oscillatory_evidence),
            )
            if not passed
        ]

        records.append(
            {
                "case_name": case_name,
                "family": status["family"],
                "grid_id": status["grid_id"],
                "aoa_deg": status["aoa_deg"],
                "final_pseudo_step": w20["final_pseudo_step"],
                "history_points": w20["total_points"],
                "history_segments": w20["history_segments"],
                "history_csv": w20["history_path"],
                "case_result": case_result,
                "case_overall_status": case_status,
                "case_coefficient_paths_passed": case["coefficient_path_pass_count"],
                "case_recommended_more_iterations": case["recommended_more_iterations"],
                "coefficient": coefficient,
                "coefficient_result": coefficient_result,
                "selected_icc_path": selected_path,
                "official_or_provisional": status["official_or_provisional"],
                "mean_requirement": "max W20/W10/W05 mean spread < 1%",
                "mean_limit_pct": 1.0,
                "mean_result": bool_text(mean_pass),
                "mean_w20": status["mean20"],
                "mean_w10": status["mean10"],
                "mean_w05": status["mean05"],
                "mean_spread_pct": status["mean_spread_pct"],
                "max_pairwise_mean_difference": status["max_pairwise_mean_difference"],
                "slope_requirement": ("|slope| W05 < W10 < W20 OR |slope W20| <= 1e-4"),
                "slope_w20_near_zero_limit": status["near_zero_normalized_slope_threshold"],
                "slope_result": bool_text(slope_pass),
                "slope_w20": status["slope20"],
                "slope_w10": status["slope10"],
                "slope_w05": status["slope05"],
                "slope_order_result": bool_text(status["slope_order_pass"]),
                "slope_w20_near_zero_result": bool_text(status["w20_near_zero_slope_pass"]),
                "normalized_w20_drift_pct_reference_only": status["normalized_drift20_pct"],
                "steady_sd_requirement": "W20 population SD / |mean W20| < 1%",
                "steady_sd_limit_pct": 1.0,
                "steady_sd_result": bool_text(steady_sd_pass),
                "std_w20": w20["std_population"],
                "std_w10": w10["std_population"],
                "std_w05": w05["std_population"],
                "std_w20_pct": w20["std_pct"],
                "std_w10_pct": w10["std_pct"],
                "std_w05_pct": w05["std_pct"],
                "oscillatory_sd_requirement": (
                    "(max SD - min SD) / |SD W20| across W20/W10/W05 < 1%"
                ),
                "oscillatory_sd_limit_pct": 1.0,
                "oscillatory_sd_result": bool_text(oscillatory_sd_pass),
                "std_spread_pct": status["std_spread_pct"],
                "oscillatory_formula_result": bool_text(oscillatory_formula_pass),
                "oscillation_evidence_requirement": (
                    "audit safeguard: W20 autocorrelation >= 0.50 and " "W20 SD% >= 0.05"
                ),
                "oscillation_evidence_result": bool_text(oscillatory_evidence),
                "autocorrelation_peak_w20": status["autocorrelation_peak_w20"],
                "failed_steady_requirements": (
                    "NONE" if not failed_steady else " | ".join(failed_steady)
                ),
                "failed_oscillatory_requirements": (
                    "NONE" if not failed_oscillatory else " | ".join(failed_oscillatory)
                ),
                "classification_reason": status["classification_reason"],
                "near_zero_mean_warning": abs(float(status["mean20"])) < NEAR_ZERO_MEAN,
                "cmy_normalization_status": status["cmy_normalization_status"],
                "cmy_normalization_factor": status["cmy_normalization_factor"],
                "_coefficient_order": coefficient_order[coefficient],
            }
        )

    result = pd.DataFrame(records)
    result = result.sort_values(
        ["family", "grid_id", "aoa_deg", "_coefficient_order"],
        kind="stable",
    ).drop(columns="_coefficient_order")
    return result


def write_reports(
    flow: pd.DataFrame,
    windows: pd.DataFrame,
    statuses: pd.DataFrame,
    cases: pd.DataFrame,
    gcc: pd.DataFrame,
    missing: list[str],
) -> None:
    presentation_table = finest_presentation_table(flow, statuses)
    case_groups = {
        status: sorted(group["case_name"].astype(str).tolist())
        for status, group in cases.groupby("overall_case_status")
    }
    steady_cases = case_groups.get("PASS_STEADY", [])
    oscillatory_cases = case_groups.get("PASS_OSCILLATORY", [])
    more_cases = sorted(
        cases.loc[cases["recommended_more_iterations"].astype(bool), "case_name"].astype(str)
    )
    coefficient_counts = statuses["recommended_classification"].value_counts().to_dict()
    focused = cases[cases["aoa_deg"].isin(FOCUS_AOAS)]
    focused_counts = (
        focused.groupby(["aoa_deg", "overall_case_status"]).size().unstack(fill_value=0)
    )

    icc_lines = [
        "# HLPW6 Iterative Convergence Criteria Audit",
        "",
        "## Method Status",
        "",
        "No official ICC computation script, spreadsheet, or complete numerical definition of 'essentially zero slope' was found in the local workshop or working repositories. These results are therefore labeled **PROVISIONAL_ICC**.",
        "",
        "The prior zero-slope metric, `abs(slope20) * 0.20 / abs(mean20) * 100 < 1%`, is retained as a reference but is not a gate. The slope gate passes when slope magnitudes strictly decrease across W20/W10/W05 or when the W20 normalized slope has magnitude at most `1e-4` coefficient units. Slopes are fitted against the globally normalized ordered iteration coordinate. No histories were smoothed.",
        "",
        "## Plain Answers",
        "",
        f"1. Cases satisfying steady ICC ({len(steady_cases)}): {markdown_list(steady_cases)}.",
        f"2. Defensible oscillatory ICC candidates ({len(oscillatory_cases)}): {markdown_list(oscillatory_cases)}.",
        f"3. Cases that could benefit from more iterations ({len(more_cases)}): {markdown_list(more_cases)}.",
        f"4. Missing or unauditable selected histories: {markdown_list(missing)}.",
        "",
        "ICC is advisory rather than a grade. `NEEDS_MORE_ITERATIONS` means additional iterations could improve the convergence evidence; it does not invalidate the solution.",
        "",
        "## Counts",
        "",
        f"- Selected grid/AoA cases audited: {len(cases)}",
        f"- Coefficient audits: {len(statuses)}",
        f"- Steady coefficient passes: {int(coefficient_counts.get('STEADY', 0))}",
        f"- Oscillatory coefficient candidates: {int(coefficient_counts.get('OSCILLATORY_CANDIDATE', 0))}",
        f"- Coefficients needing more iterations: {int(coefficient_counts.get('NEEDS_MORE_ITERATIONS', 0))}",
        "",
        "## Focused AoA Case Counts",
        "",
        *dataframe_markdown_table(focused_counts, "AoA"),
        "",
        "## Finest-Grid Presentation Table",
        "",
        *presentation_table,
        "",
        "## Interpretation Notes",
        "",
        f"- Means with `abs(mean20) < {NEAR_ZERO_MEAN:g}` are flagged because relative percentage checks are sensitive, especially CMy. The formulas and pass criteria were not altered.",
        "- Oscillatory classification additionally requires a W20 detrended autocorrelation peak of at least 0.50 and non-negligible variation; an oscillatory formula pass alone is not called an established oscillation.",
        "- Exact metric values and failed subchecks are in `icc_coefficient_status.csv`; all W20/W10/W05 statistics, source segments, and stitch offsets are in `icc_window_metrics.csv`.",
        "- A human-readable joined export with all requirements, measured values, and PASS/FAIL fields is in `icc_requirements_and_cases_detailed.csv`.",
        "",
    ]
    ICC_SUMMARY_MD.write_text("\n".join(icc_lines))

    f1 = family1_aoa10_cd_details(gcc, windows, statuses)
    supported = gcc[gcc["gcc_status"].eq("GCC_SUPPORTED")]
    trend_only = gcc[gcc["gcc_status"].eq("GCC_TREND_ONLY")]
    not_demonstrated = gcc[gcc["gcc_status"].eq("GCC_NOT_DEMONSTRATED")]
    insufficient = gcc[gcc["gcc_status"].eq("GCC_INSUFFICIENT")]

    def sequence_names(frame: pd.DataFrame) -> list[str]:
        return [
            f"F{row.family} AoA {float(row.aoa_deg):g} {row.coefficient}"
            for row in frame.itertuples(index=False)
        ]

    gcc_lines = [
        "# HLPW6 Grid Convergence Criteria Audit",
        "",
        "## Method",
        "",
        "This is a qualitative finest-three-grid flattening audit using `h = N^(-1/3)`. It does not claim formal asymptotic convergence or compute a grid-convergence index.",
        "",
        "`GCC_SUPPORTED` requires a flattening finest-three sequence and acceptable provisional ICC at all three points. `GCC_TREND_ONLY` has a flattening shape but incomplete ICC support.",
        "",
        "## Plain Answers",
        "",
        f"1. GCC-supported sequences ({len(supported)}): {markdown_list(sequence_names(supported))}.",
        f"2. Flattening trends without full ICC support ({len(trend_only)}): {markdown_list(sequence_names(trend_only))}.",
        f"3. GCC not demonstrated ({len(not_demonstrated)}): {markdown_list(sequence_names(not_demonstrated))}.",
        f"4. GCC insufficient ({len(insufficient)}): {markdown_list(sequence_names(insufficient))}.",
        "",
        "## Family 1 AoA 10 CD Investigation",
        "",
    ]
    if f1:
        direction = "larger" if abs(f1["delta_finest"]) > abs(f1["delta_previous"]) else "smaller"
        gcc_lines.extend(
            [
                f"- Three finest grids, coarse to fine: `{'; '.join(f1['grids'])}`",
                f"- N: `{'; '.join(f'{value:g}' for value in f1['N'])}`",
                f"- h: `{'; '.join(f'{value:.8g}' for value in f1['h'])}`",
                f"- CD: `{'; '.join(f'{value:.9g}' for value in f1['values'])}`",
                f"- Coarse-to-medium delta: `{f1['delta_previous']:.9g}`",
                f"- Medium-to-fine delta: `{f1['delta_finest']:.9g}`",
                f"- Flattening ratio: `{f1['flattening_ratio']:.6g}`; the finest change is {direction} than the previous change.",
                f"- Finest point reverses direction: `{f1['reversal']}`",
                f"- CD ICC classifications: `{'; '.join(f1['icc_states'])}`",
                f"- W20 population standard deviations: `{'; '.join(f'{value:.6g}' for value in f1['stds'])}`",
                f"- Combined one-sigma variation for the two finest grids: `{f1['combined_std']:.6g}`",
                f"- Finest CD change within combined one-sigma iterative variation: `{f1['within_combined_std']}`",
                f"- Finest CD change within either two-finest W20 peak-to-peak range: `{f1['within_either_range']}`",
                f"- Classification: `{f1['monotonicity']}` / `{f1['gcc_status']}`",
            ]
        )
    else:
        gcc_lines.append("- Family 1 AoA 10 CD sequence was not available.")
    gcc_lines.extend(
        [
            "",
            "## Finest-Grid Presentation Table",
            "",
            *presentation_table,
            "",
            "## Points Requiring Caution",
            "",
            "Do not use open-marker points (provisional ICC needs more iterations) for strong mesh-convergence claims. `GCC_TREND_ONLY` curves may show a useful grid trend, but their finest-three iterative convergence support is incomplete.",
            "",
            "Detailed adjacent changes are in `gcc_adjacent_differences.csv`; finest-three classifications are in `gcc_family_coefficient_status.csv`.",
            "",
        ]
    )
    GCC_SUMMARY_MD.write_text("\n".join(gcc_lines))


def main() -> int:
    args = parse_args()
    if args.values_only and args.continuation_plan is None:
        raise ValueError("--values-only requires --continuation-plan")

    flow_path = resolve_cli_path(args.flow_rows)
    registry_path = resolve_cli_path(args.registry)
    ICC_DIR.mkdir(parents=True, exist_ok=True)
    GCC_DIR.mkdir(parents=True, exist_ok=True)

    flow, registry = load_inputs(flow_path, registry_path)
    if args.continuation_plan is not None:
        plan_path = resolve_cli_path(args.continuation_plan)
        best_values_path = resolve_cli_path(args.best_values_output)
        flow, best_values = apply_continuation_plan(flow, registry, plan_path)
        best_values_path.parent.mkdir(parents=True, exist_ok=True)
        for column, value in correction_metadata().items():
            best_values[column] = value
        best_values.to_csv(best_values_path, index=False)
        print(f"plan-aware best-available values: {best_values_path}")
        print(
            "extended child results available: "
            f"{int(best_values['child_result_available'].astype(bool).sum())}"
        )
        print(
            "awaiting extended child results: "
            f"{int(best_values['values_status'].eq('AWAITING_EXTENSION_RESULT').sum())}"
        )
        print(
            "audit-pass cases retained: "
            f"{int(best_values['values_status'].eq('KEPT_AUDIT_PASS').sum())}"
        )
        if args.values_only:
            return 0

    windows, statuses, cases, missing = run_icc(flow, registry)
    adjacent, gcc = compute_gcc(flow, statuses)

    for frame in (windows, statuses, cases, adjacent, gcc):
        for column, value in correction_metadata().items():
            frame[column] = value
    windows.to_csv(WINDOW_METRICS_CSV, index=False)
    statuses.to_csv(COEFFICIENT_STATUS_CSV, index=False)
    cases.to_csv(CASE_SUMMARY_CSV, index=False)
    requirements_cases = build_icc_requirements_case_table(
        windows,
        statuses,
        cases,
    )
    requirements_cases.to_csv(
        ICC_REQUIREMENTS_CASES_CSV,
        index=False,
        float_format="%.10g",
    )
    adjacent.to_csv(ADJACENT_CSV, index=False)
    gcc.to_csv(GCC_STATUS_CSV, index=False)

    plot_icc_grid(
        flow,
        statuses,
        gcc,
        windows,
        (10.0, 20.0, 30.0),
        GCC_DIR / "grid_convergence_flow360_icc_annotated_aoa10_20_30.png",
    )
    plot_icc_grid(
        flow,
        statuses,
        gcc,
        windows,
        (10.0, 25.0, 35.0),
        GCC_DIR / "grid_convergence_flow360_icc_annotated_aoa10_25_35.png",
    )
    plot_icc_grid(
        flow,
        statuses,
        gcc,
        windows,
        (10.0, 25.0, 35.0),
        GCC_DIR / "grid_convergence_flow360_icc_errorbars_aoa10_25_35.png",
        errorbars=True,
    )
    write_reports(flow, windows, statuses, cases, gcc, missing)

    steady_count = int(cases["overall_case_status"].eq("PASS_STEADY").sum())
    oscillatory_count = int(cases["overall_case_status"].eq("PASS_OSCILLATORY").sum())
    more_count = int(cases["recommended_more_iterations"].astype(bool).sum())
    supported_count = int(gcc["gcc_status"].eq("GCC_SUPPORTED").sum())
    not_count = int(gcc["gcc_status"].eq("GCC_NOT_DEMONSTRATED").sum())
    f1 = family1_aoa10_cd_details(gcc, windows, statuses)
    print("official ICC implementation found: no")
    print("official ICC path: none; using PROVISIONAL_ICC")
    print(f"cases audited: {len(cases)}")
    print(f"detailed ICC requirements/cases CSV: {ICC_REQUIREMENTS_CASES_CSV}")
    print(f"steady ICC pass count: {steady_count}")
    print(f"oscillatory ICC candidate count: {oscillatory_count}")
    print(f"cases needing more iterations: {more_count}")
    print(f"GCC_SUPPORTED count: {supported_count}")
    print(f"GCC_NOT_DEMONSTRATED count: {not_count}")
    if f1:
        print(
            "Family 1 AoA 10 CD conclusion: "
            f"{f1['monotonicity']}, flattening_ratio={f1['flattening_ratio']:.6g}, "
            f"within_combined_one_sigma={f1['within_combined_std']}, gcc_status={f1['gcc_status']}"
        )
    print(f"ICC output path: {ICC_DIR}")
    print(f"GCC output path: {GCC_DIR}")
    if missing:
        print("missing histories: " + ", ".join(missing))
    else:
        print("missing histories: none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
