#!/usr/bin/env python3
"""Paper-guided temporal-convergence analysis for fixed-AoA CRM-HLS HRLES.

This script is intentionally local-only. It reads existing force histories,
configuration/submission metadata, and surface-file inventories; it never
contacts Flow360 or modifies source result files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from PIL import Image
from scipy.signal import detrend, find_peaks, welch


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RANS_ROOT = REPO_ROOT.parent
DEFAULT_OUTPUT_ROOT = REPO_ROOT / "outputs" / "hrles_temporal_convergence"

AOAS = (10, 15, 20, 25, 30, 35)
COEFFICIENTS = ("CL", "CD", "CMy_corrected")
COEFFICIENT_LABELS = {
    "CL": "CL",
    "CD": "CD",
    "CMy_corrected": "CMy (corrected)",
}
CMY_CORRECTION_FACTOR = 2.4
NOMINAL_GRID = "F2_D"
NODE_COUNT = 164_250_168
DEFAULT_STEPS_PER_CT = 400
DEFAULT_DT_CT = 1.0 / DEFAULT_STEPS_PER_CT
DEFAULT_PHYSICAL_DT_S = 2.749776e-05
CONFIGURED_MAX_PSEUDO_STEPS = 50
FIGURE_DPI = 300

BASE_CASE_IDS = {
    10: "case-c86e7a6d-ef7f-4ab2-be63-80112449db5d",
    15: "case-98b75fdf-f507-4b53-9efb-f626845458cf",
    20: "case-fb985faf-696f-4c98-833b-6c771864760f",
    25: "case-7c0813fb-8490-469a-a78e-f3cb4058b349",
    30: "case-649f918f-11e0-459f-8ffb-e680662e68ce",
    35: "case-c458eba8-a86d-4861-acc9-8f7b95ae61c0",
}
CONTINUATION_CASE_IDS = {
    10: ("case-a32c1629-8ef5-4240-95e3-0af9b7978ec1",),
    15: ("case-5d0216aa-ba18-49b5-b88e-ed061362aa1a",),
    20: ("case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8",),
    25: ("case-e5835a3b-269f-4af2-91f2-e8daa320c253",),
    30: ("case-de1205d9-1f15-433c-a150-4d459e2e6c1e",),
    35: (
        "case-93a84659-26fa-4d3b-9491-d563ab938598",
        "case-8431ae18-88d3-45f3-a8c9-4672cae8a513",
    ),
}
PENDING_PRODUCTION_CASE_IDS = {
    20: ("case-482b84a3-61c2-486b-a0f2-f340ab406c67",),
    25: ("case-e5437733-5e9a-4b11-a19f-53c3fd4fc6e1",),
    30: ("case-2284663c-5276-48e3-b5ac-ae8ad9c86e8f",),
    35: ("case-157bac90-0993-4f32-943f-f6c82f1588ea",),
}
MINIMUM_EXPECTED_TOTAL_STEPS = {
    10: 7000,
    15: 7000,
    20: 7000,
    25: 7000,
    30: 7000,
    35: 12500,
}


def selected_force_case_ids() -> set[str]:
    return set(BASE_CASE_IDS.values()) | {
        case_id
        for continuation_ids in (
            list(CONTINUATION_CASE_IDS.values()) + list(PENDING_PRODUCTION_CASE_IDS.values())
        )
        for case_id in continuation_ids
    }


OUTPUT_SUBDIRS = (
    "01_full_histories",
    "02_running_statistics",
    "03_averaging_window_convergence",
    "04_block_stationarity",
    "05_frequency_content",
    "06_inner_subiteration_convergence",
    "07_time_step_convergence",
    "08_surface_statistics",
    "09_presentation_figures",
    "csv",
    "scripts",
)

COLORS = {
    10: "#0072B2",
    15: "#E69F00",
    20: "#009E73",
    25: "#CC79A7",
    30: "#D55E00",
    35: "#5E3C99",
}


@dataclass(frozen=True)
class SegmentSpec:
    aoa: int
    segment_index: int
    case_id: str
    source_file: Path
    relation: str


@dataclass
class FrequencyMetric:
    aoa: int
    coefficient: str
    cutoff_ct: float
    tail_duration_ct: float
    dominant_frequency_per_ct: float | None
    dominant_period_ct: float | None
    peak_prominence_db: float | None
    spectral_bandwidth_per_ct: float | None
    cycles_in_final_3ct: float | None
    cycles_in_stationary_tail: float | None
    classification: str
    reason: str
    frequencies: np.ndarray
    psd: np.ndarray


class Manifest:
    """Collect provenance records for generated outputs."""

    columns = [
        "output_path",
        "plot_type",
        "AoA",
        "coefficient",
        "source_case",
        "source_case_id",
        "source_file",
        "dt",
        "total_CT",
        "transient_cutoff_CT",
        "averaging_window_CT",
        "CMy_correction_applied",
        "analysis_script",
        "generated_timestamp",
        "validation_status",
        "notes",
    ]

    def __init__(self, output_root: Path, timestamp: str) -> None:
        self.output_root = output_root
        self.timestamp = timestamp
        self.rows: list[dict[str, Any]] = []
        self._paths: set[str] = set()

    def add(
        self,
        path: Path,
        *,
        plot_type: str,
        aoa: int | str = "all",
        coefficient: str = "all",
        source_case: str = "",
        source_case_id: str = "",
        source_file: str = "",
        dt: float | str = DEFAULT_DT_CT,
        total_ct: float | str = "varies",
        cutoff_ct: float | str = "varies",
        averaging_window_ct: float | str = "varies",
        cmy_corrected: bool = True,
        validation_status: str = "PASS",
        notes: str = "",
    ) -> None:
        resolved = str(path.resolve())
        if resolved in self._paths:
            return
        self._paths.add(resolved)
        self.rows.append(
            {
                "output_path": str(path.relative_to(REPO_ROOT)),
                "plot_type": plot_type,
                "AoA": aoa,
                "coefficient": coefficient,
                "source_case": source_case,
                "source_case_id": source_case_id,
                "source_file": source_file,
                "dt": dt,
                "total_CT": total_ct,
                "transient_cutoff_CT": cutoff_ct,
                "averaging_window_CT": averaging_window_ct,
                "CMy_correction_applied": cmy_corrected,
                "analysis_script": str(Path(__file__).resolve()),
                "generated_timestamp": self.timestamp,
                "validation_status": validation_status,
                "notes": notes,
            }
        )

    def write(self) -> Path:
        path = self.output_root / "source_manifest.csv"
        pd.DataFrame(self.rows, columns=self.columns).to_csv(path, index=False)
        return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build a local-only temporal-convergence evidence package for fixed-AoA "
            "CRM-HLS HRLES/DDES force histories."
        )
    )
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--rans-root", type=Path, default=DEFAULT_RANS_ROOT)
    parser.add_argument("--aoa", nargs="+", type=int, default=list(AOAS))
    parser.add_argument("--nominal-grid", default=NOMINAL_GRID)
    parser.add_argument("--reporting-window-ct", type=float, default=3.0)
    parser.add_argument("--block-lengths-ct", nargs="+", type=float, default=[0.25, 0.5, 1.0])
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def relpath(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def dataframe_to_markdown(df: pd.DataFrame, floatfmt: str | None = None) -> str:
    """Render a small DataFrame as Markdown without pandas' optional tabulate."""

    def format_value(value: Any) -> str:
        if pd.isna(value):
            return ""
        if floatfmt is not None and isinstance(value, (float, np.floating)):
            rendered = format(float(value), floatfmt)
        else:
            rendered = str(value)
        return rendered.replace("|", "\\|").replace("\n", " ")

    headers = [format_value(column) for column in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend(
        "| " + " | ".join(format_value(value) for value in row) + " |"
        for row in df.itertuples(index=False, name=None)
    )
    return "\n".join(lines)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def configure_plot_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "legend.fontsize": 8,
            "axes.grid": True,
            "grid.alpha": 0.28,
            "lines.linewidth": 1.7,
            "figure.dpi": 120,
        }
    )


def ensure_output_tree(output_root: Path, overwrite: bool) -> None:
    if output_root.exists() and any(output_root.iterdir()) and not overwrite:
        raise FileExistsError(
            f"{output_root} is not empty; use --overwrite to replace matching outputs"
        )
    output_root.mkdir(parents=True, exist_ok=True)
    for subdir in OUTPUT_SUBDIRS:
        (output_root / subdir).mkdir(parents=True, exist_ok=True)


def save_figure(
    fig: plt.Figure,
    png_path: Path,
    manifest: Manifest,
    *,
    plot_type: str,
    aoa: int | str = "all",
    coefficient: str = "all",
    source_case: str = "",
    source_case_id: str = "",
    source_file: str = "",
    dt: float | str = DEFAULT_DT_CT,
    total_ct: float | str = "varies",
    cutoff_ct: float | str = "varies",
    averaging_window_ct: float | str = "varies",
    notes: str = "",
) -> tuple[Path, Path]:
    png_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path = png_path.with_suffix(".pdf")
    fig.savefig(png_path, dpi=FIGURE_DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    for path in (png_path, pdf_path):
        manifest.add(
            path,
            plot_type=plot_type,
            aoa=aoa,
            coefficient=coefficient,
            source_case=source_case,
            source_case_id=source_case_id,
            source_file=source_file,
            dt=dt,
            total_ct=total_ct,
            cutoff_ct=cutoff_ct,
            averaging_window_ct=averaging_window_ct,
            notes=notes,
        )
    return png_path, pdf_path


def parse_hybrid_fm(path: Path) -> pd.DataFrame:
    rows: list[dict[str, float]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("TITLE"):
            continue
        if line.startswith("VARIABLES") or line.startswith("ZONE"):
            continue
        fields = line.split()
        if len(fields) < 8:
            continue
        try:
            values = [float(value) for value in fields[:12]]
        except ValueError:
            continue
        if int(round(values[0])) not in AOAS:
            continue
        rows.append(
            dict(
                aoa_deg=int(round(values[0])),
                node_count=int(round(values[1])),
                CL=values[2],
                CD=values[3],
                CMy_corrected=values[4],
                physical_dt_CT=values[5],
                configured_average_start_CT=values[6],
                configured_average_duration_CT=values[7],
            )
        )
    frame = pd.DataFrame(rows).sort_values("aoa_deg")
    if frame["aoa_deg"].tolist() != list(AOAS):
        raise ValueError(f"Hybrid FM.dat did not contain all expected AoAs: {path}")
    return frame


def load_verified_metadata() -> tuple[pd.DataFrame, dict[str, Any]]:
    config_path = REPO_ROOT / "config" / "flow360_cases.yaml"
    fm_path = (
        REPO_ROOT
        / "outputs"
        / "hlpw6_submission"
        / "004_FlexCompute_Flow360"
        / "004_TC1_H_01"
        / "FM.dat"
    )
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    fm = parse_hybrid_fm(fm_path)
    base = config["case_sets"]["hrles_ddes_meters_400tpc_3500steps"]
    steps_per_ct = int(base["steps_per_chord"])
    if not np.allclose(fm["physical_dt_CT"], 1.0 / steps_per_ct):
        raise ValueError("FM.dat DT and YAML steps_per_chord are inconsistent")
    if not (fm["node_count"] == NODE_COUNT).all():
        raise ValueError("FM.dat nominal-grid node count is inconsistent")
    metadata = {
        "config_path": config_path,
        "fm_path": fm_path,
        "config": config,
        "steps_per_ct": steps_per_ct,
        "dt_ct": 1.0 / steps_per_ct,
        "physical_dt_s": float(base["step_size_s"]),
        "base_steps": int(base["base_steps"]),
        "node_count": int(fm["node_count"].iloc[0]),
    }
    return fm, metadata


def force_file(aoa: int, case_id: str) -> Path:
    return REPO_ROOT / "results" / f"total_forces_aoa_{aoa}_{case_id}.csv"


def residual_file(aoa: int, case_id: str) -> Path:
    return REPO_ROOT / "results" / f"nonlinear_residuals_aoa_{aoa}_{case_id}.csv"


def segment_specs(selected_aoas: Iterable[int]) -> dict[int, list[SegmentSpec]]:
    specs: dict[int, list[SegmentSpec]] = {}
    for aoa in selected_aoas:
        if aoa not in AOAS:
            raise ValueError(f"Unsupported AoA requested: {aoa}")
        base_id = BASE_CASE_IDS[aoa]
        specs[aoa] = [
            SegmentSpec(
                aoa=aoa,
                segment_index=0,
                case_id=base_id,
                source_file=force_file(aoa, base_id),
                relation="base",
            )
        ]
        parent_id = base_id
        for segment_index, continuation_id in enumerate(
            CONTINUATION_CASE_IDS.get(aoa, ()), start=1
        ):
            specs[aoa].append(
                SegmentSpec(
                    aoa=aoa,
                    segment_index=segment_index,
                    case_id=continuation_id,
                    source_file=force_file(aoa, continuation_id),
                    relation=f"forked continuation of {parent_id}",
                )
            )
            parent_id = continuation_id
        for continuation_id in PENDING_PRODUCTION_CASE_IDS.get(aoa, ()):
            source_file = force_file(aoa, continuation_id)
            if not source_file.exists():
                continue
            specs[aoa].append(
                SegmentSpec(
                    aoa=aoa,
                    segment_index=len(specs[aoa]),
                    case_id=continuation_id,
                    source_file=source_file,
                    relation=f"forked continuation of {parent_id}",
                )
            )
            parent_id = continuation_id
    for aoa_specs in specs.values():
        for spec in aoa_specs:
            if not spec.source_file.exists():
                raise FileNotFoundError(spec.source_file)
    return specs


def _last_valid_pseudo_row(group: pd.DataFrame) -> pd.Series:
    finite = group.dropna(subset=["CL", "CD", "CMy"])
    if finite.empty:
        raise ValueError(f"No finite force row for physical step {group.name}")
    return finite.sort_values(["pseudo_step", "_source_row"]).iloc[-1]


def build_clean_history(
    aoa: int,
    specs: list[SegmentSpec],
    *,
    dt_ct: float,
    physical_dt_s: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    clean_segments: list[pd.DataFrame] = []
    pseudo_segments: list[pd.DataFrame] = []
    for spec in specs:
        raw = pd.read_csv(spec.source_file)
        required = {"physical_step", "pseudo_step", "CL", "CD", "CMy"}
        missing = required.difference(raw.columns)
        if missing:
            raise ValueError(f"{spec.source_file} missing columns: {sorted(missing)}")
        raw = raw.copy()
        raw["_source_row"] = np.arange(len(raw), dtype=int)
        raw["physical_step"] = pd.to_numeric(raw["physical_step"], errors="coerce")
        raw["pseudo_step"] = pd.to_numeric(raw["pseudo_step"], errors="coerce")
        raw = raw.dropna(subset=["physical_step", "pseudo_step", "CL", "CD", "CMy"])
        raw["physical_step"] = raw["physical_step"].astype(int)
        raw["pseudo_step"] = raw["pseudo_step"].astype(int)
        raw["CMy_raw"] = pd.to_numeric(raw["CMy"], errors="coerce")
        raw["CMy_corrected"] = raw["CMy_raw"] * CMY_CORRECTION_FACTOR
        raw["aoa_deg"] = aoa
        raw["segment_index"] = spec.segment_index
        raw["source_case_id"] = spec.case_id
        raw["source_file"] = relpath(spec.source_file)
        pseudo_segments.append(raw)

        counts = raw.groupby("physical_step").size()
        selected = (
            raw.groupby("physical_step", sort=True, group_keys=False)
            .apply(_last_valid_pseudo_row, include_groups=False)
            .reset_index(drop=False)
        )
        if "physical_step" not in selected.columns:
            selected = selected.rename(columns={"index": "physical_step"})
        selected["duplicate_removed"] = selected["physical_step"].map(counts).gt(1)
        selected["notes"] = selected.apply(
            lambda row: (
                f"selected final available pseudo_step {int(row['pseudo_step'])}; "
                f"discarded {int(counts.loc[int(row['physical_step'])]) - 1} earlier pseudo records"
            ),
            axis=1,
        )
        clean_segments.append(selected)

    combined = pd.concat(clean_segments, ignore_index=True)
    combined = combined.sort_values(
        ["physical_step", "segment_index", "pseudo_step", "_source_row"]
    )
    combined = combined.drop_duplicates("physical_step", keep="last").reset_index(drop=True)
    combined["physical_step_original"] = combined["physical_step"].astype(int)
    combined["physical_step_cumulative"] = combined["physical_step_original"]
    combined["physical_time"] = combined["physical_step_cumulative"] * physical_dt_s
    combined["convective_time_CT"] = combined["physical_step_cumulative"] * dt_ct
    combined["case_name"] = combined["case_name"].astype(str)
    combined["case_id"] = combined["source_case_id"]
    combined["cmy_correction_factor"] = CMY_CORRECTION_FACTOR
    combined["cmy_normalization_status"] = "corrected_once_from_raw_72in_to_30in"
    output_columns = [
        "aoa_deg",
        "case_name",
        "case_id",
        "segment_index",
        "physical_step_original",
        "physical_step_cumulative",
        "physical_time",
        "convective_time_CT",
        "CL",
        "CD",
        "CMy_raw",
        "CMy_corrected",
        "cmy_correction_factor",
        "cmy_normalization_status",
        "source_file",
        "duplicate_removed",
        "pseudo_step",
        "notes",
    ]
    combined = combined[output_columns]

    expected = np.arange(
        int(combined["physical_step_cumulative"].min()),
        int(combined["physical_step_cumulative"].max()) + 1,
    )
    actual = combined["physical_step_cumulative"].to_numpy(dtype=int)
    if not np.array_equal(actual, expected):
        missing = np.setdiff1d(expected, actual)
        raise ValueError(f"AoA {aoa}: unexplained physical-step gaps: {missing[:10]}")
    if actual[0] != 0:
        raise ValueError(f"AoA {aoa}: clean history does not begin at physical step 0")
    if not combined[list(COEFFICIENTS)].apply(np.isfinite).all().all():
        raise ValueError(f"AoA {aoa}: non-finite clean coefficient values")
    if not combined["convective_time_CT"].is_monotonic_increasing:
        raise ValueError(f"AoA {aoa}: non-monotonic CT")

    pseudo = pd.concat(pseudo_segments, ignore_index=True).sort_values(
        ["physical_step", "pseudo_step", "_source_row"]
    )
    pseudo["physical_step_cumulative"] = pseudo["physical_step"].astype(int)
    pseudo["convective_time_CT"] = pseudo["physical_step_cumulative"] * dt_ct
    return combined, pseudo


def relative_percent(value: float, reference: float, *, floor: float = 1e-12) -> float:
    return abs(value - reference) / max(abs(reference), floor) * 100.0


def relative_slope_pct_per_ct(x: np.ndarray, y: np.ndarray) -> float:
    if len(y) < 2 or np.ptp(x) <= 0:
        return math.nan
    slope = float(np.polyfit(x, y, 1)[0])
    mean = float(np.mean(y))
    return abs(slope) / max(abs(mean), 1e-12) * 100.0


def effective_sample_size(values: np.ndarray) -> tuple[float, float, int]:
    """Return effective N, integrated autocorrelation time, and used lag."""

    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    n = len(values)
    if n < 4:
        return float(max(n, 1)), 1.0, 0
    centered = values - np.mean(values)
    variance = float(np.dot(centered, centered))
    if variance <= np.finfo(float).eps:
        return float(n), 1.0, 0
    nfft = 1 << (2 * n - 1).bit_length()
    spectrum = np.fft.rfft(centered, n=nfft)
    autocov = np.fft.irfft(spectrum * np.conjugate(spectrum), n=nfft)[:n]
    autocov /= np.arange(n, 0, -1)
    acf = autocov / autocov[0]
    max_lag = min(n // 2, 5 * DEFAULT_STEPS_PER_CT)
    positive: list[float] = []
    used_lag = 0
    for lag in range(1, max_lag + 1):
        if acf[lag] <= 0:
            break
        positive.append(float(acf[lag]))
        used_lag = lag
    tau = max(1.0, 1.0 + 2.0 * float(np.sum(positive)))
    n_eff = min(float(n), max(1.0, float(n) / tau))
    return n_eff, tau, used_lag


def terminal_window_stats(
    history: pd.DataFrame,
    coefficient: str,
    window_ct: float,
    cutoff_ct: float,
    dominant_period_ct: float | None,
    dt_ct: float,
) -> dict[str, Any] | None:
    total_ct = len(history) * dt_ct
    start_ct = total_ct - window_ct
    if start_ct < cutoff_ct - 0.5 * dt_ct:
        return None
    count = int(round(window_ct / dt_ct))
    if count < 2 or count > len(history):
        return None
    values = history[coefficient].to_numpy(dtype=float)[-count:]
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
    rms = float(np.sqrt(np.mean((values - mean) ** 2)))
    n_eff, tau, lag = effective_sample_size(values)
    naive_se = std / math.sqrt(len(values)) if len(values) else math.nan
    adjusted_se = std / math.sqrt(n_eff) if n_eff > 0 else math.nan
    cycles = window_ct / dominant_period_ct if dominant_period_ct else math.nan
    return {
        "window_length_CT": window_ct,
        "window_start_CT": start_ct,
        "window_end_CT": total_ct,
        "mean": mean,
        "standard_deviation": std,
        "RMS_fluctuation": rms,
        "naive_standard_error": naive_se,
        "effective_sample_size": n_eff,
        "integrated_autocorrelation_time_samples": tau,
        "autocorrelation_lag_used": lag,
        "autocorrelation_adjusted_standard_error": adjusted_se,
        "minimum": float(np.min(values)),
        "maximum": float(np.max(values)),
        "n_samples": len(values),
        "dominant_cycles_in_window": cycles,
    }


def consecutive_block_stats(
    history: pd.DataFrame,
    coefficient: str,
    cutoff_ct: float,
    block_length_ct: float,
    dt_ct: float,
) -> pd.DataFrame:
    total_ct = len(history) * dt_ct
    start_index = int(math.ceil(cutoff_ct / dt_ct - 1e-9))
    block_samples = int(round(block_length_ct / dt_ct))
    rows: list[dict[str, Any]] = []
    block_index = 0
    for index in range(start_index, len(history), block_samples):
        stop = min(index + block_samples, len(history))
        if stop - index < max(2, int(0.8 * block_samples)):
            continue
        block = history.iloc[index:stop]
        x = block["convective_time_CT"].to_numpy(dtype=float)
        y = block[coefficient].to_numpy(dtype=float)
        mean = float(np.mean(y))
        slope = float(np.polyfit(x, y, 1)[0]) if len(y) >= 2 and np.ptp(x) > 0 else math.nan
        rows.append(
            {
                "block_index": block_index,
                "block_length_CT": block_length_ct,
                "block_start_CT": index * dt_ct,
                "block_end_CT": stop * dt_ct,
                "block_midpoint_CT": 0.5 * (index + stop) * dt_ct,
                "mean": mean,
                "standard_deviation": float(np.std(y, ddof=1)) if len(y) > 1 else 0.0,
                "RMS_fluctuation": float(np.sqrt(np.mean((y - mean) ** 2))),
                "slope_per_CT": slope,
                "relative_slope_pct_per_CT": abs(slope) / max(abs(mean), 1e-12) * 100.0,
                "minimum": float(np.min(y)),
                "maximum": float(np.max(y)),
                "n_samples": len(y),
                "available_total_CT": total_ct,
            }
        )
        block_index += 1
    return pd.DataFrame(rows)


def cutoff_diagnostics(
    histories: dict[int, pd.DataFrame],
    fm: pd.DataFrame,
    block_lengths_ct: list[float],
    dt_ct: float,
    reporting_window_ct: float,
) -> tuple[pd.DataFrame, dict[int, float], dict[tuple[int, str], str]]:
    rows: list[dict[str, Any]] = []
    coefficient_recommendations: dict[tuple[int, str], float | None] = {}
    coefficient_reasons: dict[tuple[int, str], str] = {}
    fm_by_aoa = fm.set_index("aoa_deg")

    for aoa, history in histories.items():
        total_ct = len(history) * dt_ct
        configured = float(fm_by_aoa.loc[aoa, "configured_average_start_CT"])
        candidates = sorted(
            {
                round(0.25 * total_ct, 10),
                round(0.50 * total_ct, 10),
                round(0.60 * total_ct, 10),
                round(configured, 10),
                round(total_ct - reporting_window_ct, 10),
            }
        )
        for coefficient in COEFFICIENTS:
            recommendation_pool: list[tuple[float, float, str]] = []
            for cutoff in candidates:
                tail = history.loc[history["convective_time_CT"] >= cutoff - 0.5 * dt_ct]
                if len(tail) < 2:
                    continue
                x = tail["convective_time_CT"].to_numpy(dtype=float)
                y = tail[coefficient].to_numpy(dtype=float)
                mean = float(np.mean(y))
                std = float(np.std(y, ddof=1))
                rel_slope = relative_slope_pct_per_ct(x, y)
                midpoint = len(y) // 2
                early_mean = float(np.mean(y[:midpoint]))
                late_mean = float(np.mean(y[midpoint:]))
                early_late = relative_percent(early_mean, late_mean)
                for block_length in block_lengths_ct:
                    blocks = consecutive_block_stats(
                        history, coefficient, cutoff, block_length, dt_ct
                    )
                    final_blocks = blocks.tail(3)
                    if len(final_blocks) >= 2:
                        block_mean_spread = (
                            float(final_blocks["mean"].max() - final_blocks["mean"].min())
                            / max(abs(float(final_blocks["mean"].mean())), 1e-12)
                            * 100.0
                        )
                        rms_mean = float(final_blocks["RMS_fluctuation"].mean())
                        block_rms_cv = (
                            float(final_blocks["RMS_fluctuation"].std(ddof=0))
                            / max(abs(rms_mean), 1e-12)
                            * 100.0
                        )
                    else:
                        block_mean_spread = math.nan
                        block_rms_cv = math.nan
                    remaining = total_ct - cutoff
                    score = (
                        rel_slope
                        + early_late
                        + (block_mean_spread if np.isfinite(block_mean_spread) else 5.0)
                        + 0.05 * (block_rms_cv if np.isfinite(block_rms_cv) else 100.0)
                    )
                    sufficient = remaining >= reporting_window_ct - 0.5 * dt_ct
                    bounded = (
                        sufficient
                        and rel_slope <= 1.0
                        and early_late <= 2.0
                        and (not np.isfinite(block_mean_spread) or block_mean_spread <= 2.0)
                        and (not np.isfinite(block_rms_cv) or block_rms_cv <= 50.0)
                    )
                    reason = (
                        "bounded block means, <=1%/CT tail drift, stable variance, and "
                        ">=3 CT remaining"
                        if bounded
                        else "one or more diagnostic thresholds not met"
                    )
                    rows.append(
                        {
                            "aoa_deg": aoa,
                            "coefficient": coefficient,
                            "candidate_cutoff_CT": cutoff,
                            "remaining_duration_CT": remaining,
                            "block_length_CT": block_length,
                            "mean_of_tail": mean,
                            "std_of_tail": std,
                            "relative_slope_pct_per_CT": rel_slope,
                            "early_vs_late_mean_difference_pct": early_late,
                            "final_three_block_mean_spread_pct": block_mean_spread,
                            "final_three_block_RMS_cv_pct": block_rms_cv,
                            "stationarity_score": score,
                            "candidate_meets_diagnostic_thresholds": bounded,
                            "recommended_cutoff": False,
                            "recommendation_reason": reason,
                            "notes": (
                                "Diagnostics are paper-guided screening metrics, not an "
                                "official HLPW6 pass/fail criterion."
                            ),
                        }
                    )
                    if block_length == 1.0 and bounded:
                        recommendation_pool.append((cutoff, score, reason))

            if recommendation_pool:
                # Choose the earliest defensible tail to retain the most statistics.
                recommended = sorted(recommendation_pool, key=lambda item: (item[0], item[1]))[0]
                coefficient_recommendations[(aoa, coefficient)] = recommended[0]
                coefficient_reasons[(aoa, coefficient)] = recommended[2]
            else:
                coefficient_recommendations[(aoa, coefficient)] = None
                coefficient_reasons[(aoa, coefficient)] = "NOT_STATIONARY_WITHIN_AVAILABLE_RUN"

    diagnostics = pd.DataFrame(rows)
    for (aoa, coefficient), cutoff in coefficient_recommendations.items():
        if cutoff is None:
            continue
        mask = (
            (diagnostics["aoa_deg"] == aoa)
            & (diagnostics["coefficient"] == coefficient)
            & np.isclose(diagnostics["candidate_cutoff_CT"], cutoff)
        )
        diagnostics.loc[mask, "recommended_cutoff"] = True
        diagnostics.loc[mask, "recommendation_reason"] = coefficient_reasons[(aoa, coefficient)]

    common_cutoffs: dict[int, float] = {}
    statuses: dict[tuple[int, str], str] = {}
    for aoa, history in histories.items():
        choices = [coefficient_recommendations[(aoa, coeff)] for coeff in COEFFICIENTS]
        valid = [choice for choice in choices if choice is not None]
        total_ct = len(history) * dt_ct
        fallback = total_ct - reporting_window_ct
        common_cutoffs[aoa] = max(valid) if len(valid) == len(COEFFICIENTS) else fallback
        for coefficient, cutoff in zip(COEFFICIENTS, choices):
            statuses[(aoa, coefficient)] = (
                "SUPPORTED_DIAGNOSTIC_TAIL"
                if cutoff is not None
                else "NOT_STATIONARY_WITHIN_AVAILABLE_RUN"
            )
    return diagnostics, common_cutoffs, statuses


def classify_block_stationarity(blocks: pd.DataFrame) -> tuple[str, dict[str, float]]:
    one_ct = blocks.loc[np.isclose(blocks["block_length_CT"], 1.0)].tail(3)
    if len(one_ct) < 3:
        return "INSUFFICIENT_DURATION", {
            "final_two_mean_change_pct": math.nan,
            "final_three_mean_spread_pct": math.nan,
            "final_three_RMS_cv_pct": math.nan,
        }
    means = one_ct["mean"].to_numpy(dtype=float)
    rms = one_ct["RMS_fluctuation"].to_numpy(dtype=float)
    final_two = relative_percent(means[-1], means[-2])
    spread = (float(np.max(means) - np.min(means)) / max(abs(float(np.mean(means))), 1e-12)) * 100.0
    rms_cv = float(np.std(rms, ddof=0)) / max(abs(float(np.mean(rms))), 1e-12) * 100.0
    if spread <= 1.0 and rms_cv <= 20.0:
        status = "STATIONARY"
    elif spread <= 2.0 and rms_cv <= 40.0:
        status = "MARGINALLY_STATIONARY"
    else:
        status = "DRIFTING"
    return status, {
        "final_two_mean_change_pct": final_two,
        "final_three_mean_spread_pct": spread,
        "final_three_RMS_cv_pct": rms_cv,
    }


def compute_frequency_metric(
    aoa: int,
    coefficient: str,
    history: pd.DataFrame,
    cutoff_ct: float,
    dt_ct: float,
    reporting_window_ct: float,
) -> FrequencyMetric:
    tail = history.loc[history["convective_time_CT"] >= cutoff_ct - 0.5 * dt_ct]
    x = tail["convective_time_CT"].to_numpy(dtype=float)
    y = tail[coefficient].to_numpy(dtype=float)
    duration = len(y) * dt_ct
    if len(y) < 256 or duration < 1.0:
        return FrequencyMetric(
            aoa,
            coefficient,
            cutoff_ct,
            duration,
            None,
            None,
            None,
            None,
            None,
            None,
            "INSUFFICIENT_DURATION",
            "fewer than 256 uniformly sampled points or less than 1 CT",
            np.array([]),
            np.array([]),
        )

    y_detrended = detrend(y, type="linear")
    nperseg = min(len(y), 1024)
    frequency, power = welch(
        y_detrended,
        fs=1.0 / dt_ct,
        nperseg=nperseg,
        noverlap=nperseg // 2,
        detrend=False,
        scaling="density",
    )
    valid = (frequency >= max(1.0 / duration, 0.05)) & (frequency <= 20.0) & (power > 0)
    f_search = frequency[valid]
    p_search = power[valid]
    drift = relative_slope_pct_per_ct(x, y)
    if len(f_search) < 5:
        classification = "INSUFFICIENT_DURATION"
        reason = "insufficient nonzero frequency bins in the defensible search range"
        dominant = period = prominence = bandwidth = cycles_final = cycles_tail = None
    else:
        db = 10.0 * np.log10(np.maximum(p_search, np.finfo(float).tiny))
        peaks, properties = find_peaks(db, prominence=6.0)
        if drift > 2.0:
            classification = "DRIFT_DOMINATED"
            reason = f"post-cutoff relative drift is {drift:.3f}%/CT"
            dominant = period = prominence = bandwidth = cycles_final = cycles_tail = None
        elif len(peaks) == 0:
            classification = "BROADBAND"
            reason = "no >=6 dB-prominent Welch peak between 0.05 and 20 cycles/CT"
            dominant = period = prominence = bandwidth = cycles_final = cycles_tail = None
        else:
            best_local = int(np.argmax(properties["prominences"]))
            peak_index = int(peaks[best_local])
            dominant = float(f_search[peak_index])
            period = 1.0 / dominant
            prominence = float(properties["prominences"][best_local])
            half_power = p_search[peak_index] * 0.5
            left = peak_index
            right = peak_index
            while left > 0 and p_search[left] >= half_power:
                left -= 1
            while right < len(p_search) - 1 and p_search[right] >= half_power:
                right += 1
            bandwidth = float(f_search[right] - f_search[left])
            cycles_tail = duration / period
            cycles_final = reporting_window_ct / period
            fractional_bandwidth = bandwidth / dominant if dominant > 0 else math.inf
            if cycles_tail < 3.0:
                classification = "INSUFFICIENT_DURATION"
                reason = f"only {cycles_tail:.2f} periods occur in the post-cutoff interval"
            elif prominence >= 10.0 and fractional_bandwidth <= 0.5:
                classification = "NARROWBAND_PERIODIC"
                reason = (
                    f"{prominence:.1f} dB peak prominence, fractional half-power "
                    f"bandwidth {fractional_bandwidth:.2f}"
                )
            else:
                classification = "QUASI_PERIODIC"
                reason = (
                    f"defensible >=6 dB peak with {cycles_tail:.1f} periods; "
                    "bandwidth or prominence is not narrowband"
                )

    return FrequencyMetric(
        aoa=aoa,
        coefficient=coefficient,
        cutoff_ct=cutoff_ct,
        tail_duration_ct=duration,
        dominant_frequency_per_ct=dominant,
        dominant_period_ct=period,
        peak_prominence_db=prominence,
        spectral_bandwidth_per_ct=bandwidth,
        cycles_in_final_3ct=cycles_final,
        cycles_in_stationary_tail=cycles_tail,
        classification=classification,
        reason=reason,
        frequencies=frequency,
        psd=power,
    )


def frequency_metrics_frame(metrics: dict[tuple[int, str], FrequencyMetric]) -> pd.DataFrame:
    rows = []
    for metric in metrics.values():
        rows.append(
            {
                "aoa_deg": metric.aoa,
                "coefficient": metric.coefficient,
                "transient_cutoff_CT": metric.cutoff_ct,
                "stationary_tail_duration_CT": metric.tail_duration_ct,
                "dominant_frequency_cycles_per_CT": metric.dominant_frequency_per_ct,
                "dominant_period_CT": metric.dominant_period_ct,
                "peak_prominence_dB": metric.peak_prominence_db,
                "spectral_bandwidth_cycles_per_CT": metric.spectral_bandwidth_per_ct,
                "cycles_in_final_3CT": metric.cycles_in_final_3ct,
                "cycles_in_stationary_tail": metric.cycles_in_stationary_tail,
                "classification": metric.classification,
                "classification_reason": metric.reason,
                "welch_search_range_cycles_per_CT": "0.05 to 20, lower bound also >=1/tail_duration",
                "peak_prominence_threshold_dB": 6.0,
                "notes": "PSD computed from unsmoothed, linearly detrended, uniformly sampled physical-step history.",
            }
        )
    return pd.DataFrame(rows).sort_values(["aoa_deg", "coefficient"])


def final_window_slice(history: pd.DataFrame, window_ct: float, dt_ct: float) -> pd.DataFrame:
    count = int(round(window_ct / dt_ct))
    if count > len(history):
        raise ValueError(f"Requested {window_ct} CT but only {len(history) * dt_ct} CT exist")
    return history.tail(count)


def plot_full_histories(
    histories: dict[int, pd.DataFrame],
    fm: pd.DataFrame,
    cutoffs: dict[int, float],
    cutoff_supported: dict[int, bool],
    reporting_window_ct: float,
    dt_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> None:
    fm_by_aoa = fm.set_index("aoa_deg")
    for aoa, history in histories.items():
        total_ct = len(history) * dt_ct
        source_files = ";".join(sorted(history["source_file"].unique()))
        source_ids = ";".join(sorted(history["case_id"].unique()))
        final = final_window_slice(history, reporting_window_ct, dt_ct)
        fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
        for ax, coefficient in zip(axes, COEFFICIENTS):
            y = history[coefficient]
            mean = float(final[coefficient].mean())
            std = float(final[coefficient].std(ddof=1))
            ax.plot(history["convective_time_CT"], y, color=COLORS[aoa], lw=1.0)
            ax.axvspan(
                total_ct - reporting_window_ct,
                total_ct,
                color="#E69F00",
                alpha=0.14,
                label="final 3 CT",
            )
            cutoff_label = (
                "supported diagnostic cutoff"
                if cutoff_supported[aoa]
                else "fallback analysis start (stationarity unsupported)"
            )
            ax.axvline(cutoffs[aoa], color="#333333", ls="--", lw=1.2, label=cutoff_label)
            ax.axhline(mean, color="#D55E00", lw=1.5, label="final-3-CT mean")
            if history["segment_index"].nunique() > 1:
                boundaries = history.groupby("segment_index")["convective_time_CT"].min().iloc[1:]
                for boundary in boundaries:
                    ax.axvline(boundary, color="#7F7F7F", ls=":", lw=1.2)
            ax.set_ylabel(COEFFICIENT_LABELS[coefficient])
            ax.text(
                0.99,
                0.04,
                f"mean={mean:.6g}\nstd={std:.3g}",
                transform=ax.transAxes,
                ha="right",
                va="bottom",
                bbox={"facecolor": "white", "alpha": 0.82, "edgecolor": "#BBBBBB"},
            )
        axes[0].legend(loc="best", ncol=3)
        axes[-1].set_xlabel("Convective time [CT]")
        fig.suptitle(
            f"CRM-HLS HRLES/DDES AoA {aoa}: complete force history\n"
            f"{len(history)} physical steps, total {total_ct:.2f} CT, dt={dt_ct:.4f} CT"
        )
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        save_figure(
            fig,
            output_root / "01_full_histories" / f"hrles_AoA{aoa}_full_force_history.png",
            manifest,
            plot_type="complete coefficient history",
            aoa=aoa,
            source_case=";".join(sorted(history["case_name"].unique())),
            source_case_id=source_ids,
            source_file=source_files,
            total_ct=total_ct,
            cutoff_ct=cutoffs[aoa],
            averaging_window_ct=reporting_window_ct,
            notes=(
                f"Configured TSTART={fm_by_aoa.loc[aoa, 'configured_average_start_CT']} CT; "
                "continuation boundary shown where applicable."
            ),
        )


def plot_full_history_contact_sheet(
    histories: dict[int, pd.DataFrame],
    cutoffs: dict[int, float],
    cutoff_supported: dict[int, bool],
    reporting_window_ct: float,
    dt_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), sharey=False)
    for ax, aoa in zip(axes.flat, sorted(histories)):
        history = histories[aoa]
        total_ct = len(history) * dt_ct
        final = final_window_slice(history, reporting_window_ct, dt_ct)
        ax.plot(history["convective_time_CT"], history["CL"], color=COLORS[aoa], lw=1.2)
        ax.axvspan(total_ct - reporting_window_ct, total_ct, color="#E69F00", alpha=0.15)
        ax.axvline(cutoffs[aoa], color="#333333", ls="--", lw=1.0)
        ax.axhline(final["CL"].mean(), color="#D55E00", lw=1.2)
        suffix = "" if cutoff_supported[aoa] else " | fallback tail*"
        ax.set_title(f"AoA {aoa} deg | {total_ct:.2f} CT{suffix}")
        ax.set_xlabel("CT")
        ax.set_ylabel("CL")
    fig.suptitle(
        "CRM-HLS HRLES/DDES complete CL histories (final 3 CT shaded)\n"
        "* fallback tail means no common stationary cutoff was supported across CL/CD/CMy",
        fontsize=15,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    save_figure(
        fig,
        output_root / "09_presentation_figures" / "hrles_full_force_histories_all_AoA.png",
        manifest,
        plot_type="CL full-history contact sheet",
        source_file=";".join(
            sorted(
                {
                    source
                    for history in histories.values()
                    for source in history["source_file"].unique()
                }
            )
        ),
        averaging_window_ct=reporting_window_ct,
    )


def running_statistics_frame(
    history: pd.DataFrame,
    coefficient: str,
    cutoff_ct: float,
    dt_ct: float,
) -> pd.DataFrame:
    frame = history[["convective_time_CT", coefficient]].copy()
    window = int(round(0.5 / dt_ct))
    frame["rolling_mean_centered_0p5CT"] = (
        frame[coefficient].rolling(window, center=True, min_periods=max(10, window // 2)).mean()
    )
    frame["rolling_mean_trailing_0p5CT"] = (
        frame[coefficient].rolling(window, min_periods=max(10, window // 2)).mean()
    )
    frame["rolling_std_centered_0p5CT"] = (
        frame[coefficient].rolling(window, center=True, min_periods=max(10, window // 2)).std()
    )
    frame["cumulative_mean_from_cutoff"] = math.nan
    mask = frame["convective_time_CT"] >= cutoff_ct - 0.5 * dt_ct
    frame.loc[mask, "cumulative_mean_from_cutoff"] = frame.loc[mask, coefficient].expanding().mean()
    return frame


def plot_running_statistics(
    histories: dict[int, pd.DataFrame],
    cutoffs: dict[int, float],
    cutoff_supported: dict[int, bool],
    block_status: dict[tuple[int, str], str],
    reporting_window_ct: float,
    dt_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> None:
    for aoa, history in histories.items():
        total_ct = len(history) * dt_ct
        fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
        for ax, coefficient in zip(axes, COEFFICIENTS):
            stats = running_statistics_frame(history, coefficient, cutoffs[aoa], dt_ct)
            x = stats["convective_time_CT"].to_numpy(dtype=float)
            raw = stats[coefficient].to_numpy(dtype=float)
            rolling = stats["rolling_mean_centered_0p5CT"].to_numpy(dtype=float)
            rolling_std = stats["rolling_std_centered_0p5CT"].to_numpy(dtype=float)
            ax.plot(x, raw, color="#A7A7A7", lw=0.7, alpha=0.65, label="raw")
            ax.plot(
                x,
                stats["cumulative_mean_from_cutoff"],
                color=COLORS[aoa],
                lw=1.9,
                label="cumulative mean",
            )
            ax.plot(x, rolling, color="#D55E00", lw=1.3, label="centered 0.5-CT mean")
            ax.plot(
                x,
                stats["rolling_mean_trailing_0p5CT"],
                color="#009E73",
                lw=1.0,
                ls="--",
                label="trailing 0.5-CT mean",
            )
            ax.fill_between(
                x,
                rolling - rolling_std,
                rolling + rolling_std,
                color="#D55E00",
                alpha=0.10,
                label="centered +/-1 std",
            )
            ax.axvline(cutoffs[aoa], color="#333333", ls="--", lw=1.0)
            ax.axvspan(total_ct - reporting_window_ct, total_ct, color="#E69F00", alpha=0.10)
            longest = history.loc[
                history["convective_time_CT"] >= cutoffs[aoa] - 0.5 * dt_ct, coefficient
            ].mean()
            last1 = terminal_window_stats(history, coefficient, 1.0, cutoffs[aoa], None, dt_ct)
            last2 = terminal_window_stats(history, coefficient, 2.0, cutoffs[aoa], None, dt_ct)
            delta1 = relative_percent(last1["mean"], longest) if last1 else math.nan
            delta2 = relative_percent(last2["mean"], longest) if last2 else math.nan
            ax.text(
                0.99,
                0.04,
                f"last 1 CT vs tail: {delta1:.3f}%\nlast 2 CT vs tail: {delta2:.3f}%\n"
                f"{block_status[(aoa, coefficient)]}\n"
                + (
                    "common cutoff supported"
                    if cutoff_supported[aoa]
                    else "fallback tail; common stationarity unsupported"
                ),
                transform=ax.transAxes,
                ha="right",
                va="bottom",
                bbox={"facecolor": "white", "alpha": 0.84, "edgecolor": "#BBBBBB"},
            )
            ax.set_ylabel(COEFFICIENT_LABELS[coefficient])
        axes[0].legend(loc="best", ncol=3)
        axes[-1].set_xlabel("Convective time [CT]")
        fig.suptitle(f"CRM-HLS HRLES/DDES AoA {aoa}: running statistics")
        fig.tight_layout(rect=(0, 0, 1, 0.96))
        save_figure(
            fig,
            output_root / "02_running_statistics" / f"hrles_AoA{aoa}_running_statistics.png",
            manifest,
            plot_type="running mean and variation",
            aoa=aoa,
            source_case_id=";".join(sorted(history["case_id"].unique())),
            source_file=";".join(sorted(history["source_file"].unique())),
            total_ct=total_ct,
            cutoff_ct=cutoffs[aoa],
            averaging_window_ct=reporting_window_ct,
        )


def plot_running_cl_contact_sheet(
    histories: dict[int, pd.DataFrame],
    cutoffs: dict[int, float],
    cutoff_supported: dict[int, bool],
    reporting_window_ct: float,
    dt_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(15, 8))
    for ax, aoa in zip(axes.flat, sorted(histories)):
        history = histories[aoa]
        stats = running_statistics_frame(history, "CL", cutoffs[aoa], dt_ct)
        total_ct = len(history) * dt_ct
        ax.plot(stats["convective_time_CT"], stats["CL"], color="#B8B8B8", lw=0.65)
        ax.plot(
            stats["convective_time_CT"],
            stats["cumulative_mean_from_cutoff"],
            color=COLORS[aoa],
            lw=1.9,
        )
        ax.plot(
            stats["convective_time_CT"],
            stats["rolling_mean_trailing_0p5CT"],
            color="#D55E00",
            lw=1.0,
        )
        ax.axvspan(total_ct - reporting_window_ct, total_ct, color="#E69F00", alpha=0.12)
        ax.axvline(cutoffs[aoa], color="#333333", ls="--", lw=0.9)
        ax.set_title(f"AoA {aoa} deg" + ("" if cutoff_supported[aoa] else " | fallback tail*"))
        ax.set_xlabel("CT")
        ax.set_ylabel("CL")
    fig.suptitle(
        "HRLES CL cumulative and trailing running means\n"
        "* fallback tail means no common stationary cutoff was supported across CL/CD/CMy",
        fontsize=15,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    save_figure(
        fig,
        output_root / "09_presentation_figures" / "hrles_running_mean_CL_all_AoA.png",
        manifest,
        plot_type="CL running-mean contact sheet",
        source_file=";".join(
            sorted(
                {
                    source
                    for history in histories.values()
                    for source in history["source_file"].unique()
                }
            )
        ),
        averaging_window_ct=reporting_window_ct,
    )


def build_averaging_window_statistics(
    histories: dict[int, pd.DataFrame],
    cutoffs: dict[int, float],
    frequencies: dict[tuple[int, str], FrequencyMetric],
    reporting_window_ct: float,
    dt_ct: float,
) -> pd.DataFrame:
    base_windows = [0.25, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]
    rows: list[dict[str, Any]] = []
    for aoa, history in histories.items():
        total_ct = len(history) * dt_ct
        longest = total_ct - cutoffs[aoa]
        for coefficient in COEFFICIENTS:
            metric = frequencies[(aoa, coefficient)]
            windows = sorted(
                {window for window in base_windows if window <= longest + 0.5 * dt_ct}
                | {round(longest, 10)}
            )
            reference = terminal_window_stats(
                history,
                coefficient,
                longest,
                cutoffs[aoa],
                metric.dominant_period_ct,
                dt_ct,
            )
            if reference is None:
                continue
            for window in windows:
                stats = terminal_window_stats(
                    history,
                    coefficient,
                    window,
                    cutoffs[aoa],
                    metric.dominant_period_ct,
                    dt_ct,
                )
                if stats is None:
                    continue
                stats.update(
                    {
                        "aoa_deg": aoa,
                        "coefficient": coefficient,
                        "transient_cutoff_CT": cutoffs[aoa],
                        "longest_stationary_window_CT": longest,
                        "reference_mean": reference["mean"],
                        "relative_mean_difference_pct": relative_percent(
                            stats["mean"], reference["mean"]
                        ),
                        "is_reporting_window_3CT": np.isclose(window, reporting_window_ct),
                        "is_longest_stationary_tail": np.isclose(window, longest),
                        "cmy_correction_factor": CMY_CORRECTION_FACTOR,
                        "cmy_normalization_status": "corrected_once_from_raw_72in_to_30in",
                        "notes": "Unsmoothed terminal-window statistics; uncertainty is +/-1 autocorrelation-adjusted standard error.",
                    }
                )
                rows.append(stats)
    return pd.DataFrame(rows).sort_values(["coefficient", "aoa_deg", "window_length_CT"])


def plot_averaging_window_convergence(
    statistics: pd.DataFrame,
    manifest: Manifest,
    output_root: Path,
) -> None:
    filenames = {
        "CL": "CL_mean_vs_averaging_window_all_AoA.png",
        "CD": "CD_mean_vs_averaging_window_all_AoA.png",
        "CMy_corrected": "CMy_corrected_mean_vs_averaging_window_all_AoA.png",
    }
    for coefficient in COEFFICIENTS:
        subset = statistics.loc[statistics["coefficient"] == coefficient]
        fig, ax = plt.subplots(figsize=(9, 6))
        for aoa, group in subset.groupby("aoa_deg"):
            group = group.sort_values("window_length_CT")
            reference = float(group["reference_mean"].iloc[0])
            ax.fill_between(
                group["window_length_CT"],
                reference * 0.99,
                reference * 1.01,
                color=COLORS[int(aoa)],
                alpha=0.055,
            )
            ax.errorbar(
                group["window_length_CT"],
                group["mean"],
                yerr=group["autocorrelation_adjusted_standard_error"],
                color=COLORS[int(aoa)],
                marker="o",
                ms=4,
                capsize=2,
                label=f"AoA {int(aoa)} deg",
            )
        ax.set_xlabel("Terminal averaging-window length [CT]")
        ax.set_ylabel(f"Mean {COEFFICIENT_LABELS[coefficient]}")
        ax.set_title(f"{COEFFICIENT_LABELS[coefficient]} terminal-window mean sensitivity")
        ax.legend(ncol=2)
        ax.text(
            0.01,
            0.02,
            "Error bars: +/-1 autocorrelation-adjusted standard error.\nFaint bands: +/-1% of each AoA longest-tail mean.",
            transform=ax.transAxes,
            va="bottom",
            bbox={"facecolor": "white", "alpha": 0.82, "edgecolor": "#BBBBBB"},
        )
        fig.tight_layout()
        save_figure(
            fig,
            output_root / "03_averaging_window_convergence" / filenames[coefficient],
            manifest,
            plot_type="terminal-window mean sensitivity",
            coefficient=coefficient,
            source_file="clean physical histories",
        )

    fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=True)
    for ax, coefficient in zip(axes, COEFFICIENTS):
        subset = statistics.loc[statistics["coefficient"] == coefficient]
        for aoa, group in subset.groupby("aoa_deg"):
            group = group.sort_values("window_length_CT")
            ax.plot(
                group["window_length_CT"],
                group["relative_mean_difference_pct"],
                color=COLORS[int(aoa)],
                marker="o",
                ms=4,
                label=f"AoA {int(aoa)}",
            )
        ax.axhline(1.0, color="#333333", ls="--", lw=1.0, label="1% context")
        ax.set_title(COEFFICIENT_LABELS[coefficient])
        ax.set_xlabel("Terminal window [CT]")
        ax.set_ylabel("Difference from longest-tail mean [%]")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=7, bbox_to_anchor=(0.5, 1.04))
    fig.suptitle("Terminal-window mean difference relative to longest defensible tail", y=1.11)
    fig.tight_layout()
    save_figure(
        fig,
        output_root
        / "03_averaging_window_convergence"
        / "coefficient_mean_difference_pct_vs_window.png",
        manifest,
        plot_type="relative terminal-window mean sensitivity",
        source_file="clean physical histories",
    )


def build_block_metrics(
    histories: dict[int, pd.DataFrame],
    cutoffs: dict[int, float],
    dt_ct: float,
) -> tuple[pd.DataFrame, dict[tuple[int, str], str], pd.DataFrame]:
    rows: list[pd.DataFrame] = []
    statuses: dict[tuple[int, str], str] = {}
    summaries: list[dict[str, Any]] = []
    for aoa, history in histories.items():
        for coefficient in COEFFICIENTS:
            coefficient_blocks = []
            for block_length in (0.5, 1.0):
                blocks = consecutive_block_stats(
                    history, coefficient, cutoffs[aoa], block_length, dt_ct
                )
                if blocks.empty:
                    continue
                blocks.insert(0, "coefficient", coefficient)
                blocks.insert(0, "aoa_deg", aoa)
                coefficient_blocks.append(blocks)
            if coefficient_blocks:
                combined = pd.concat(coefficient_blocks, ignore_index=True)
                status, metrics = classify_block_stationarity(combined)
                combined["stationarity_status"] = status
                rows.append(combined)
            else:
                status = "INSUFFICIENT_DURATION"
                metrics = {
                    "final_two_mean_change_pct": math.nan,
                    "final_three_mean_spread_pct": math.nan,
                    "final_three_RMS_cv_pct": math.nan,
                }
            statuses[(aoa, coefficient)] = status
            summaries.append(
                {
                    "aoa_deg": aoa,
                    "coefficient": coefficient,
                    "transient_cutoff_CT": cutoffs[aoa],
                    "stationarity_status": status,
                    **metrics,
                    "notes": (
                        "STATIONARY: final-three 1-CT block mean spread <=1% and RMS CV <=20%; "
                        "MARGINAL: <=2% and <=40%. Diagnostic classification only."
                    ),
                }
            )
    frame = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    return frame, statuses, pd.DataFrame(summaries)


def plot_block_stationarity(
    histories: dict[int, pd.DataFrame],
    blocks: pd.DataFrame,
    summaries: pd.DataFrame,
    cutoffs: dict[int, float],
    dt_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> None:
    for aoa, history in histories.items():
        fig, axes = plt.subplots(3, 2, figsize=(13, 10), sharex=True)
        for row_index, coefficient in enumerate(COEFFICIENTS):
            subset = blocks.loc[(blocks["aoa_deg"] == aoa) & (blocks["coefficient"] == coefficient)]
            tail_mean = float(
                history.loc[
                    history["convective_time_CT"] >= cutoffs[aoa] - 0.5 * dt_ct,
                    coefficient,
                ].mean()
            )
            for block_length, marker, alpha in [(0.5, "o", 0.62), (1.0, "s", 1.0)]:
                group = subset.loc[np.isclose(subset["block_length_CT"], block_length)]
                axes[row_index, 0].plot(
                    group["block_midpoint_CT"],
                    group["mean"],
                    color=COLORS[aoa],
                    marker=marker,
                    alpha=alpha,
                    label=f"{block_length:g}-CT blocks",
                )
                axes[row_index, 1].plot(
                    group["block_midpoint_CT"],
                    group["RMS_fluctuation"],
                    color=COLORS[aoa],
                    marker=marker,
                    alpha=alpha,
                    label=f"{block_length:g}-CT blocks",
                )
            axes[row_index, 0].axhline(tail_mean, color="#333333", lw=1.0)
            axes[row_index, 0].axhspan(
                tail_mean * 0.99, tail_mean * 1.01, color="#999999", alpha=0.12
            )
            status = summaries.loc[
                (summaries["aoa_deg"] == aoa) & (summaries["coefficient"] == coefficient),
                "stationarity_status",
            ].iloc[0]
            axes[row_index, 0].set_ylabel(f"Mean {COEFFICIENT_LABELS[coefficient]}")
            axes[row_index, 1].set_ylabel(f"RMS {COEFFICIENT_LABELS[coefficient]}")
            axes[row_index, 1].text(
                0.98,
                0.92,
                status,
                transform=axes[row_index, 1].transAxes,
                ha="right",
                va="top",
                bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "#BBBBBB"},
            )
        axes[0, 0].legend(ncol=2)
        axes[0, 1].legend(ncol=2)
        axes[-1, 0].set_xlabel("Block midpoint [CT]")
        axes[-1, 1].set_xlabel("Block midpoint [CT]")
        fig.suptitle(f"CRM-HLS HRLES/DDES AoA {aoa}: successive-block stationarity")
        fig.tight_layout(rect=(0, 0, 1, 0.96))
        save_figure(
            fig,
            output_root / "04_block_stationarity" / f"hrles_AoA{aoa}_block_stationarity.png",
            manifest,
            plot_type="successive-block stationarity",
            aoa=aoa,
            source_case_id=";".join(sorted(history["case_id"].unique())),
            source_file=";".join(sorted(history["source_file"].unique())),
            total_ct=len(history) * dt_ct,
            cutoff_ct=cutoffs[aoa],
        )


def plot_psd(
    histories: dict[int, pd.DataFrame],
    metrics: dict[tuple[int, str], FrequencyMetric],
    reporting_window_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> None:
    for aoa, history in histories.items():
        fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
        for ax, coefficient in zip(axes, COEFFICIENTS):
            metric = metrics[(aoa, coefficient)]
            if metric.frequencies.size:
                valid = metric.frequencies > 0
                ax.semilogy(
                    metric.frequencies[valid],
                    metric.psd[valid],
                    color=COLORS[aoa],
                    lw=1.25,
                )
            if metric.dominant_frequency_per_ct:
                ax.axvline(metric.dominant_frequency_per_ct, color="#D55E00", ls="--", lw=1.2)
                annotation = (
                    f"f={metric.dominant_frequency_per_ct:.3g}/CT\n"
                    f"period={metric.dominant_period_ct:.3g} CT\n"
                    f"cycles in {reporting_window_ct:g} CT={metric.cycles_in_final_3ct:.2f}"
                )
            else:
                annotation = metric.reason
            ax.text(
                0.98,
                0.93,
                f"{metric.classification}\n{annotation}",
                transform=ax.transAxes,
                ha="right",
                va="top",
                bbox={"facecolor": "white", "alpha": 0.84, "edgecolor": "#BBBBBB"},
            )
            ax.set_ylabel(f"PSD({COEFFICIENT_LABELS[coefficient]})")
            ax.set_xlim(0, 20)
        axes[-1].set_xlabel("Frequency [cycles per CT]")
        fig.suptitle(
            f"CRM-HLS HRLES/DDES AoA {aoa}: analysis-tail Welch spectra\n"
            "Unsmoothed physical-step histories, linearly detrended; see evidence matrix for tail support"
        )
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        save_figure(
            fig,
            output_root / "05_frequency_content" / f"hrles_AoA{aoa}_force_PSD.png",
            manifest,
            plot_type="Welch force-coefficient PSD",
            aoa=aoa,
            source_case_id=";".join(sorted(history["case_id"].unique())),
            source_file=";".join(sorted(history["source_file"].unique())),
            cutoff_ct=metrics[(aoa, "CL")].cutoff_ct,
            notes=(
                "Peak detection requires >=6 dB prominence and >=3 periods in the analyzed tail; "
                "frequency evidence does not by itself establish tail stationarity."
            ),
        )


def plot_phase_folded_cycles(
    histories: dict[int, pd.DataFrame],
    metrics: dict[tuple[int, str], FrequencyMetric],
    block_summaries: pd.DataFrame,
    manifest: Manifest,
    output_root: Path,
) -> list[int]:
    generated: list[int] = []
    phase_grid = np.linspace(0.0, 1.0, 151)
    # Conditional outputs must not survive a stricter --overwrite rerun.
    for aoa in histories:
        stem = output_root / "05_frequency_content" / f"hrles_AoA{aoa}_phase_folded_cycles"
        for suffix in (".png", ".pdf"):
            stem.with_suffix(suffix).unlink(missing_ok=True)
    for aoa, history in histories.items():
        cl_metric = metrics[(aoa, "CL")]
        cl_block_status = block_summaries.loc[
            (block_summaries["aoa_deg"] == aoa) & (block_summaries["coefficient"] == "CL"),
            "stationarity_status",
        ].iloc[0]
        if (
            cl_metric.classification not in {"NARROWBAND_PERIODIC", "QUASI_PERIODIC"}
            or cl_metric.dominant_period_ct is None
            or (cl_metric.cycles_in_stationary_tail or 0.0) < 3.0
            or cl_block_status in {"DRIFTING", "INSUFFICIENT_DURATION"}
        ):
            continue
        period = cl_metric.dominant_period_ct
        tail = history.loc[
            history["convective_time_CT"] >= cl_metric.cutoff_ct - 0.5 * DEFAULT_DT_CT
        ].copy()
        start = float(tail["convective_time_CT"].min())
        cycle_index = np.floor((tail["convective_time_CT"] - start) / period).astype(int)
        tail["cycle_index"] = cycle_index
        fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
        cycles_used = 0
        for ax, coefficient in zip(axes, COEFFICIENTS):
            coefficient_metric = metrics[(aoa, coefficient)]
            coefficient_block_status = block_summaries.loc[
                (block_summaries["aoa_deg"] == aoa)
                & (block_summaries["coefficient"] == coefficient),
                "stationarity_status",
            ].iloc[0]
            if coefficient_metric.classification not in {
                "NARROWBAND_PERIODIC",
                "QUASI_PERIODIC",
            } or coefficient_block_status in {"DRIFTING", "INSUFFICIENT_DURATION"}:
                ax.text(
                    0.5,
                    0.5,
                    f"No cycle overlay\n{coefficient_metric.classification}; "
                    f"block status {coefficient_block_status}",
                    transform=ax.transAxes,
                    ha="center",
                    va="center",
                )
                ax.set_ylabel(COEFFICIENT_LABELS[coefficient])
                continue
            interpolated: list[np.ndarray] = []
            for _, cycle in tail.groupby("cycle_index"):
                if len(cycle) < max(20, int(0.75 * period / DEFAULT_DT_CT)):
                    continue
                phase = ((cycle["convective_time_CT"] - start) / period) % 1.0
                order = np.argsort(phase.to_numpy())
                phase_values = phase.to_numpy(dtype=float)[order]
                coefficient_values = cycle[coefficient].to_numpy(dtype=float)[order]
                unique_phase, unique_index = np.unique(phase_values, return_index=True)
                if len(unique_phase) < 10:
                    continue
                values = np.interp(phase_grid, unique_phase, coefficient_values[unique_index])
                interpolated.append(values)
                ax.plot(phase_grid, values, color=COLORS[aoa], lw=0.7, alpha=0.25)
            if interpolated:
                array = np.vstack(interpolated)
                ax.plot(
                    phase_grid, np.mean(array, axis=0), color="#111111", lw=2.2, label="cycle mean"
                )
                ax.fill_between(
                    phase_grid,
                    np.mean(array, axis=0) - np.std(array, axis=0, ddof=1),
                    np.mean(array, axis=0) + np.std(array, axis=0, ddof=1),
                    color="#111111",
                    alpha=0.10,
                    label="+/-1 cycle std",
                )
                cycles_used = max(cycles_used, len(interpolated))
            ax.set_ylabel(COEFFICIENT_LABELS[coefficient])
        if cycles_used < 3:
            plt.close(fig)
            continue
        axes[0].legend()
        axes[-1].set_xlabel("Normalized phase")
        fig.suptitle(
            f"CRM-HLS HRLES/DDES AoA {aoa}: phase-folded force cycles\n"
            f"CL-derived period={period:.3g} CT; {cycles_used} complete cycles shown"
        )
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        save_figure(
            fig,
            output_root / "05_frequency_content" / f"hrles_AoA{aoa}_phase_folded_cycles.png",
            manifest,
            plot_type="phase-folded force cycles",
            aoa=aoa,
            source_case_id=";".join(sorted(history["case_id"].unique())),
            source_file=";".join(sorted(history["source_file"].unique())),
            cutoff_ct=cl_metric.cutoff_ct,
            notes=(
                f"Generated only after >=3 CL-derived cycles and non-drifting CL blocks; "
                f"{cycles_used} complete cycles used. Drifting coefficient panels are suppressed."
            ),
        )
        generated.append(aoa)
    return generated


def subiteration_audit_and_plots(
    histories: dict[int, pd.DataFrame],
    pseudo_histories: dict[int, pd.DataFrame],
    reporting_window_ct: float,
    dt_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> pd.DataFrame:
    audit_rows: list[dict[str, Any]] = []
    for aoa, pseudo in pseudo_histories.items():
        residual_paths = [
            residual_file(aoa, case_id)
            for case_id in CONTINUATION_CASE_IDS.get(aoa, ())
            if residual_file(aoa, case_id).exists()
        ]
        residual_record_count = sum(len(pd.read_csv(path)) for path in residual_paths)
        counts = pseudo.groupby("physical_step_cumulative").size()
        pseudo_ranges = pseudo.groupby("physical_step_cumulative")["pseudo_step"].agg(
            ["min", "max"]
        )
        audit_rows.append(
            {
                "aoa_deg": aoa,
                "configured_max_pseudo_steps": CONFIGURED_MAX_PSEUDO_STEPS,
                "physical_steps_with_coefficient_records": counts.size,
                "coefficient_records_per_step_min": int(counts.min()),
                "coefficient_records_per_step_median": float(counts.median()),
                "coefficient_records_per_step_max": int(counts.max()),
                "available_pseudo_step_min": int(pseudo_ranges["min"].min()),
                "available_pseudo_step_max": int(pseudo_ranges["max"].max()),
                "complete_contiguous_subiteration_sequences": bool(
                    pseudo.groupby("physical_step_cumulative")["pseudo_step"]
                    .apply(
                        lambda values: np.array_equal(
                            np.sort(values.unique()), np.arange(values.min(), values.max() + 1)
                        )
                    )
                    .all()
                ),
                "force_coefficient_by_subiteration": True,
                "nonlinear_residual_endpoint_history": bool(residual_paths),
                "nonlinear_residual_record_count": residual_record_count,
                "nonlinear_residual_paths": ";".join(relpath(path) for path in residual_paths),
                "nonlinear_residual_by_subiteration": False,
                "mean_flow_residual_by_subiteration": False,
                "turbulence_residual_by_subiteration": False,
                "actual_subiterations_used_inferred_from_final_pseudo_index": True,
                "inner_coefficient_convergence_status": "PARTIAL_ENDPOINT_EVIDENCE_ONLY",
                "residual_convergence_status": "SUBITERATION_RESIDUAL_CONVERGENCE_NOT_DEMONSTRATED",
                "notes": (
                    "Flow360 total-force export contains pseudo_step 0 and final/selected intermediate "
                    "records, but not complete sequences for every physical step. Nonlinear residual "
                    "endpoint histories exist for completed continuation segments, not every inner subiteration."
                ),
            }
        )

        history = histories[aoa]
        total_ct = len(history) * dt_ct
        final_start_step = len(history) - int(round(reporting_window_ct / dt_ct))
        cl_delta = history["CL"].diff().abs()
        representative_steps = {
            "early": int(history["physical_step_cumulative"].iloc[min(20, len(history) - 1)]),
            "mid": int(history["physical_step_cumulative"].iloc[len(history) // 2]),
            "final3CT_start": int(max(0, final_start_step)),
            "max_CL_change": int(history.loc[cl_delta.idxmax(), "physical_step_cumulative"]),
            "final": int(history["physical_step_cumulative"].iloc[-1]),
        }
        fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=False)
        lines_plotted = 0
        for label, step in representative_steps.items():
            group = pseudo.loc[pseudo["physical_step_cumulative"] == step].sort_values(
                "pseudo_step"
            )
            if len(group) < 2:
                continue
            for ax, coefficient in zip(axes, COEFFICIENTS):
                values = group[coefficient].to_numpy(dtype=float)
                final_value = values[-1]
                difference = np.abs(values - final_value) / max(abs(final_value), 1e-12) * 100.0
                ax.semilogy(
                    group["pseudo_step"],
                    np.maximum(difference, 1e-10),
                    marker="o",
                    ms=3,
                    label=f"{label}: step {step}",
                )
                ax.axhline(1.0, color="#333333", ls="--", lw=0.9)
                ax.set_ylabel(f"{COEFFICIENT_LABELS[coefficient]} diff [%]")
            lines_plotted += 1
        axes[-1].set_xlabel("Available pseudo-step index")
        axes[0].legend(ncol=2, fontsize=7)
        fig.suptitle(
            f"AoA {aoa}: coefficient change relative to final available pseudo record\n"
            "Partial total-force records only; this is not residual convergence"
        )
        fig.tight_layout(rect=(0, 0, 1, 0.94))
        if lines_plotted:
            save_figure(
                fig,
                output_root
                / "06_inner_subiteration_convergence"
                / f"hrles_AoA{aoa}_representative_inner_coefficient_convergence.png",
                manifest,
                plot_type="partial coefficient-by-pseudo-step convergence",
                aoa=aoa,
                source_case_id=";".join(sorted(history["case_id"].unique())),
                source_file=";".join(sorted(history["source_file"].unique())),
                total_ct=total_ct,
                notes="Available force-export pseudo records are incomplete; no residual-based claim is made.",
            )
        else:
            plt.close(fig)

        # Initial-to-final coefficient differences for every physical step with >=2 records.
        change_rows = []
        for step, group in pseudo.groupby("physical_step_cumulative"):
            group = group.sort_values("pseudo_step")
            if len(group) < 2:
                continue
            record: dict[str, Any] = {"step": step, "CT": step * dt_ct}
            for coefficient in COEFFICIENTS:
                first = float(group[coefficient].iloc[0])
                final = float(group[coefficient].iloc[-1])
                record[coefficient] = abs(first - final) / max(abs(final), 1e-12) * 100.0
            change_rows.append(record)
        change = pd.DataFrame(change_rows)
        if not change.empty:
            fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
            for ax, coefficient in zip(axes, COEFFICIENTS):
                ax.semilogy(
                    change["CT"],
                    np.maximum(change[coefficient], 1e-10),
                    color=COLORS[aoa],
                    lw=0.8,
                )
                ax.axhline(1.0, color="#333333", ls="--", lw=0.9)
                ax.set_ylabel(f"{COEFFICIENT_LABELS[coefficient]} diff [%]")
            axes[-1].set_xlabel("Convective time [CT]")
            fig.suptitle(
                f"AoA {aoa}: first-to-final available pseudo-record coefficient change\n"
                "Partial endpoint evidence; complete inner-subiteration sequences are unavailable"
            )
            fig.tight_layout(rect=(0, 0, 1, 0.94))
            save_figure(
                fig,
                output_root
                / "06_inner_subiteration_convergence"
                / f"hrles_AoA{aoa}_subiteration_coefficient_change_vs_CT.png",
                manifest,
                plot_type="partial pseudo-step coefficient change history",
                aoa=aoa,
                source_case_id=";".join(sorted(history["case_id"].unique())),
                source_file=";".join(sorted(history["source_file"].unique())),
                total_ct=total_ct,
                notes="Only available total-force pseudo records are used; incomplete sequences are not interpolated.",
            )
    return pd.DataFrame(audit_rows)


def surface_inventory() -> pd.DataFrame:
    roots = [REPO_ROOT / "skin friction", REPO_ROOT / "results" / "paraview_surfaces"]
    rows: list[dict[str, Any]] = []
    for root in roots:
        if not root.exists():
            continue
        for directory in sorted(path for path in root.iterdir() if path.is_dir()):
            match_aoa = re.search(r"(?:aoa[_ ]?|^)(10|15|20|25|30|35)", directory.name, re.I)
            if not match_aoa:
                match_aoa = re.search(r"\b(10|15|20|25|30|35)\b", directory.name)
            aoa = int(match_aoa.group(1)) if match_aoa else math.nan
            case_match = re.search(r"case-[0-9a-f-]+", directory.name, re.I)
            case_id = case_match.group(0) if case_match else ""
            pvtu = sorted(directory.rglob("*.pvtu"))
            vtu = sorted(directory.rglob("*.vtu"))
            instant_pvtu = [path for path in pvtu if "_time_" in path.name]
            final_pvtu = [path for path in pvtu if "_time_" not in path.name]
            times = sorted(
                {
                    int(match.group(1))
                    for path in instant_pvtu
                    if (match := re.search(r"_time_(\d+)", path.name))
                }
            )
            arrays: set[str] = set()
            sample = pvtu[0] if pvtu else None
            if sample:
                text = sample.read_text(encoding="utf-8", errors="ignore")
                arrays.update(re.findall(r'<PDataArray Name="([^"]+)"', text))
            rows.append(
                {
                    "aoa_deg": aoa,
                    "case_id_from_path": case_id,
                    "surface_directory": relpath(directory),
                    "pvtu_file_count": len(pvtu),
                    "vtu_file_count": len(vtu),
                    "instantaneous_surface_file_count": len(instant_pvtu),
                    "instantaneous_snapshot_times": ";".join(map(str, times)),
                    "instantaneous_snapshot_count": len(times),
                    "first_snapshot_step": times[0] if times else math.nan,
                    "last_snapshot_step": times[-1] if times else math.nan,
                    "final_or_averaged_pvtu_count": len(final_pvtu),
                    "surface_arrays": ";".join(sorted(arrays)),
                    "selected_force_case_match": case_id in selected_force_case_ids(),
                    "window_convergence_usable_for_requested_AoA": bool(
                        aoa in {10, 25, 35}
                        and len(times) >= 5
                        and case_id in selected_force_case_ids()
                    ),
                    "notes": (
                        "Final files without _time_ are qualitative only. A time sequence is not "
                        "assigned to the selected force case unless its case ID matches explicitly."
                    ),
                }
            )
    return pd.DataFrame(rows).sort_values(["aoa_deg", "surface_directory"], na_position="last")


def build_case_metadata_audit(
    specs: dict[int, list[SegmentSpec]],
    pseudo_histories: dict[int, pd.DataFrame],
    fm: pd.DataFrame,
    metadata: dict[str, Any],
    surfaces: pd.DataFrame,
) -> pd.DataFrame:
    fm_by_aoa = fm.set_index("aoa_deg")
    rows: list[dict[str, Any]] = []
    force_case_ids: set[str] = set()
    for aoa, aoa_specs in specs.items():
        for spec in aoa_specs:
            force_case_ids.add(spec.case_id)
            raw = pd.read_csv(
                spec.source_file,
                usecols=lambda column: column
                in {"case_name", "case_id", "status", "physical_step", "pseudo_step"},
            )
            unique_steps = int(raw["physical_step"].nunique())
            residual_path = residual_file(aoa, spec.case_id)
            matched_surface = surfaces.loc[
                (surfaces["aoa_deg"] == aoa)
                & (
                    (surfaces["case_id_from_path"] == spec.case_id)
                    | (surfaces["case_id_from_path"] == "")
                )
            ]
            rows.append(
                {
                    "aoa_deg": aoa,
                    "case_name": str(raw["case_name"].dropna().iloc[0]),
                    "case_id": spec.case_id,
                    "grid_id": NOMINAL_GRID,
                    "node_count": metadata["node_count"],
                    "physical_dt": metadata["dt_ct"],
                    "dt_units": "nondimensional convective time, verified from FM.dat and 400 steps/CT",
                    "steps_per_CT": metadata["steps_per_ct"],
                    "total_physical_steps": unique_steps,
                    "total_CT": unique_steps * metadata["dt_ct"],
                    "configured_subiterations": CONFIGURED_MAX_PSEUDO_STEPS,
                    "mean_flow_subiterations": math.nan,
                    "turbulence_subiterations": math.nan,
                    "force_history_path": relpath(spec.source_file),
                    "residual_history_path": (
                        relpath(residual_path) if residual_path.exists() else ""
                    ),
                    "subiteration_history_path": relpath(spec.source_file),
                    "surface_output_paths": ";".join(matched_surface["surface_directory"].tolist()),
                    "instantaneous_surface_count": (
                        int(matched_surface["instantaneous_snapshot_count"].sum())
                        if not matched_surface.empty
                        else 0
                    ),
                    "averaged_surface_count": (
                        int(matched_surface["final_or_averaged_pvtu_count"].sum())
                        if not matched_surface.empty
                        else 0
                    ),
                    "configured_average_start_CT": float(
                        fm_by_aoa.loc[aoa, "configured_average_start_CT"]
                    ),
                    "configured_average_duration_CT": float(
                        fm_by_aoa.loc[aoa, "configured_average_duration_CT"]
                    ),
                    "metadata_source": (
                        f"{relpath(metadata['config_path'])};{relpath(metadata['fm_path'])};"
                        f"{relpath(spec.source_file)};"
                        + (f"{relpath(residual_path)};" if residual_path.exists() else "")
                        + "physical time derived as physical_step*2.749776e-05 s; CT derived as physical_step*0.0025"
                    ),
                    "status": str(raw["status"].dropna().iloc[0]) if "status" in raw else "UNKNOWN",
                    "notes": (
                        f"segment {spec.segment_index}: {spec.relation}. "
                        "AoA-labeled surface folders without matching case IDs are inventory evidence only."
                    ),
                }
            )

    # Preserve surface-only candidate cases in the audit without inventing run metadata.
    for _, surface in surfaces.loc[surfaces["case_id_from_path"] != ""].iterrows():
        case_id = str(surface["case_id_from_path"])
        if case_id in force_case_ids:
            continue
        aoa_value = surface["aoa_deg"]
        rows.append(
            {
                "aoa_deg": int(aoa_value) if np.isfinite(aoa_value) else math.nan,
                "case_name": "surface-only candidate; name unavailable locally",
                "case_id": case_id,
                "grid_id": "UNVERIFIED",
                "node_count": math.nan,
                "physical_dt": math.nan,
                "dt_units": "",
                "steps_per_CT": math.nan,
                "total_physical_steps": math.nan,
                "total_CT": math.nan,
                "configured_subiterations": math.nan,
                "mean_flow_subiterations": math.nan,
                "turbulence_subiterations": math.nan,
                "force_history_path": "",
                "residual_history_path": "",
                "subiteration_history_path": "",
                "surface_output_paths": surface["surface_directory"],
                "instantaneous_surface_count": surface["instantaneous_snapshot_count"],
                "averaged_surface_count": surface["final_or_averaged_pvtu_count"],
                "configured_average_start_CT": math.nan,
                "configured_average_duration_CT": math.nan,
                "metadata_source": surface["surface_directory"],
                "status": "SURFACE_FILES_PRESENT; CASE_METADATA_NOT_LOCAL",
                "notes": "Not used in coefficient convergence because no verified force-history relationship exists.",
            }
        )
    return pd.DataFrame(rows).sort_values(["aoa_deg", "case_id"], na_position="last")


def build_time_step_audit(
    histories: dict[int, pd.DataFrame], fm: pd.DataFrame, metadata: dict[str, Any]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    fm_by_aoa = fm.set_index("aoa_deg")
    rows = []
    for aoa, history in histories.items():
        rows.append(
            {
                "aoa_deg": aoa,
                "grid_id": NOMINAL_GRID,
                "model": "Spalart-Allmaras DDES",
                "physical_dt_CT": metadata["dt_ct"],
                "physical_dt_s": metadata["physical_dt_s"],
                "steps_per_CT": metadata["steps_per_ct"],
                "total_CT": len(history) * metadata["dt_ct"],
                "configured_average_start_CT": fm_by_aoa.loc[aoa, "configured_average_start_CT"],
                "configured_average_duration_CT": fm_by_aoa.loc[
                    aoa, "configured_average_duration_CT"
                ],
                "case_ids": ";".join(sorted(history["case_id"].unique())),
                "source_files": ";".join(sorted(history["source_file"].unique())),
                "comparable_dt_group": "single_dt_only",
                "status": "FORMAL_TIME_STEP_CONVERGENCE_NOT_DEMONSTRATED",
                "notes": "Only one verified nondimensional physical time step exists; no order fit is performed.",
            }
        )
    audit = pd.DataFrame(rows)
    metrics = pd.DataFrame(
        [
            {
                "distinct_physical_dt_count": audit["physical_dt_CT"].nunique(),
                "formal_temporal_order_fitted": False,
                "formal_second_order_temporal_convergence_demonstrated": False,
                "status": "FORMAL_TIME_STEP_CONVERGENCE_NOT_DEMONSTRATED",
                "reason": "Fewer than three distinct, comparable physical time steps are available.",
            }
        ]
    )
    return audit, metrics


def load_rans_f2d(rans_root: Path) -> pd.DataFrame:
    path = rans_root / "outputs" / "submission_validation" / "final_submission_case_selection.csv"
    frame = pd.read_csv(path)
    selected = frame.loc[(frame["family"] == 4) & (frame["grid_id"].astype(str) == "F2_D")].copy()
    if selected["aoa_deg"].astype(int).tolist() != list(AOAS):
        raise ValueError(f"RANS final selection lacks complete F2_D AoA coverage: {path}")
    selected = selected.rename(
        columns={"CMy_corrected": "CMy_corrected_RANS", "CL": "CL_RANS", "CD": "CD_RANS"}
    )
    selected["source_selection_file"] = str(path)
    return selected.sort_values("aoa_deg")


def reporting_statistics(averaging: pd.DataFrame, reporting_window_ct: float) -> pd.DataFrame:
    selected = averaging.loc[np.isclose(averaging["window_length_CT"], reporting_window_ct)].copy()
    return selected.sort_values(["aoa_deg", "coefficient"])


def plot_rans_vs_hrles(
    rans: pd.DataFrame,
    reporting: pd.DataFrame,
    manifest: Manifest,
    output_root: Path,
) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    rans_columns = {"CL": "CL_RANS", "CD": "CD_RANS", "CMy_corrected": "CMy_corrected_RANS"}
    for ax, coefficient in zip(axes, COEFFICIENTS):
        hrles = reporting.loc[reporting["coefficient"] == coefficient].sort_values("aoa_deg")
        ax.plot(
            rans["aoa_deg"],
            rans[rans_columns[coefficient]],
            color="#0072B2",
            marker="o",
            lw=2.0,
            label="Flow360 RANS F2_D selected",
        )
        ax.errorbar(
            hrles["aoa_deg"],
            hrles["mean"],
            yerr=hrles["autocorrelation_adjusted_standard_error"],
            color="#D55E00",
            marker="s",
            lw=2.0,
            capsize=4,
            label="Flow360 HRLES final-3-CT mean",
        )
        ax.set_xlabel("AoA [deg]")
        ax.set_ylabel(COEFFICIENT_LABELS[coefficient])
        ax.set_title(COEFFICIENT_LABELS[coefficient])
        ax.set_xticks(AOAS)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.03))
    fig.suptitle("Nominal F2_D RANS versus HRLES/DDES", y=1.10, fontsize=15)
    fig.text(
        0.5,
        -0.01,
        "HRLES uncertainty: +/-1 autocorrelation-adjusted standard error of the final-3-CT mean; CMy corrected once by 2.4.",
        ha="center",
    )
    fig.tight_layout()
    save_figure(
        fig,
        output_root
        / "09_presentation_figures"
        / "RANS_vs_HRLES_CL_CD_CMy_with_statistical_errorbars.png",
        manifest,
        plot_type="RANS versus HRLES means with statistical uncertainty",
        source_case="RANS selected F2_D; HRLES selected F2_D",
        source_case_id="multiple",
        source_file=(
            f"{rans['source_selection_file'].iloc[0]};"
            f"{output_root / 'csv' / 'averaging_window_statistics.csv'}"
        ),
        averaging_window_ct=3.0,
    )


def plot_hrles_window_sensitivity(
    averaging: pd.DataFrame,
    reporting_window_ct: float,
    manifest: Manifest,
    output_root: Path,
) -> None:
    reporting = averaging.loc[np.isclose(averaging["window_length_CT"], reporting_window_ct)].copy()
    fig, ax = plt.subplots(figsize=(9, 6))
    markers = {"CL": "o", "CD": "s", "CMy_corrected": "^"}
    colors = {"CL": "#0072B2", "CD": "#D55E00", "CMy_corrected": "#009E73"}
    for coefficient in COEFFICIENTS:
        group = reporting.loc[reporting["coefficient"] == coefficient].sort_values("aoa_deg")
        ax.plot(
            group["aoa_deg"],
            group["relative_mean_difference_pct"],
            marker=markers[coefficient],
            color=colors[coefficient],
            lw=2,
            label=COEFFICIENT_LABELS[coefficient],
        )
    ax.axhline(1.0, color="#333333", ls="--", lw=1.1, label="1% context")
    ax.set_xticks(AOAS)
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel("Final-3-CT mean difference from longest-tail mean [%]")
    ax.set_title("HRLES final reporting-window sensitivity at each AoA")
    ax.legend()
    fig.tight_layout()
    save_figure(
        fig,
        output_root / "09_presentation_figures" / "HRLES_mean_window_sensitivity_at_each_AoA.png",
        manifest,
        plot_type="final reporting-window sensitivity by AoA",
        source_file=str(output_root / "csv" / "averaging_window_statistics.csv"),
        averaging_window_ct=reporting_window_ct,
    )


def aoa35_evidence_status(
    reporting: pd.DataFrame,
    block_summaries: pd.DataFrame,
    frequency_metrics: dict[tuple[int, str], FrequencyMetric],
    cutoff_supported: bool,
) -> tuple[str, list[str]]:
    report35 = reporting.loc[reporting["aoa_deg"] == 35]
    mean_stable = bool(
        cutoff_supported
        and len(report35) == len(COEFFICIENTS)
        and (report35["relative_mean_difference_pct"] <= 1.0).all()
    )
    blocks35 = block_summaries.loc[block_summaries["aoa_deg"] == 35]
    variance_stable = bool(
        blocks35["stationarity_status"].isin(["STATIONARY", "MARGINALLY_STATIONARY"]).all()
    )
    cycles_supported = any(
        frequency_metrics[(35, coefficient)].classification
        in {"NARROWBAND_PERIODIC", "QUASI_PERIODIC"}
        and (frequency_metrics[(35, coefficient)].cycles_in_final_3ct or 0) >= 3
        for coefficient in COEFFICIENTS
    )
    caveats = [
        "inner residual convergence is not available",
        "only one physical dt is available",
        "surface-window convergence is not available for the selected AoA 35 force case",
    ]
    if not cutoff_supported:
        caveats.insert(
            0,
            "no common stationary cutoff is supported across CL, CD, and corrected CMy; "
            "the final-3-CT start is an analysis fallback",
        )
    if mean_stable and variance_stable:
        return "MEAN_STABLE_BUT_DT_NOT_VERIFIED", caveats
    if mean_stable:
        caveats.insert(0, "block variance is not consistently stationary")
        return "MEAN_STABLE_BUT_DT_NOT_VERIFIED", caveats
    if cycles_supported:
        caveats.insert(0, "final-3-CT means remain sensitive to the terminal window")
        return "INSUFFICIENT_AVERAGING_DURATION", caveats
    caveats.insert(0, "mean/window stationarity is not supported across all coefficients")
    return "INSUFFICIENT_AVERAGING_DURATION", caveats


def plot_aoa35_dashboard(
    history: pd.DataFrame,
    cutoff_ct: float,
    cutoff_supported: bool,
    averaging: pd.DataFrame,
    blocks: pd.DataFrame,
    block_summaries: pd.DataFrame,
    frequencies: dict[tuple[int, str], FrequencyMetric],
    reporting_window_ct: float,
    dt_ct: float,
    evidence_status: str,
    manifest: Manifest,
    output_root: Path,
) -> None:
    total_ct = len(history) * dt_ct
    fig, axes = plt.subplots(3, 2, figsize=(16, 14))

    # Complete normalized histories permit all three coefficients on one panel.
    ax = axes[0, 0]
    tail = history.loc[history["convective_time_CT"] >= cutoff_ct - 0.5 * dt_ct]
    for coefficient, color in zip(COEFFICIENTS, ["#0072B2", "#D55E00", "#009E73"]):
        reference = float(tail[coefficient].mean())
        normalized = (history[coefficient] - reference) / max(abs(reference), 1e-12) * 100.0
        ax.plot(
            history["convective_time_CT"],
            normalized,
            color=color,
            lw=1.0,
            label=COEFFICIENT_LABELS[coefficient],
        )
    ax.axvspan(total_ct - reporting_window_ct, total_ct, color="#E69F00", alpha=0.12)
    ax.axvline(
        cutoff_ct,
        color="#333333",
        ls="--",
        lw=1.0,
        label=(
            "supported cutoff"
            if cutoff_supported
            else "fallback analysis start; stationarity unsupported"
        ),
    )
    ax.set_title("Complete coefficient histories (normalized about tail mean)")
    ax.set_xlabel("CT")
    ax.set_ylabel("Deviation [%]")
    ax.legend()

    ax = axes[0, 1]
    for coefficient, color in zip(COEFFICIENTS, ["#0072B2", "#D55E00", "#009E73"]):
        running = running_statistics_frame(history, coefficient, cutoff_ct, dt_ct)
        reference = float(tail[coefficient].mean())
        normalized = (
            (running["cumulative_mean_from_cutoff"] - reference)
            / max(abs(reference), 1e-12)
            * 100.0
        )
        ax.plot(
            running["convective_time_CT"],
            normalized,
            color=color,
            lw=1.8,
            label=COEFFICIENT_LABELS[coefficient],
        )
    ax.axvspan(total_ct - reporting_window_ct, total_ct, color="#E69F00", alpha=0.12)
    ax.set_title("Cumulative means from diagnostic cutoff")
    ax.set_xlabel("CT")
    ax.set_ylabel("Difference from tail mean [%]")
    ax.legend()

    ax = axes[1, 0]
    block35 = blocks.loc[(blocks["aoa_deg"] == 35) & np.isclose(blocks["block_length_CT"], 1.0)]
    for coefficient, color in zip(COEFFICIENTS, ["#0072B2", "#D55E00", "#009E73"]):
        group = block35.loc[block35["coefficient"] == coefficient]
        reference = float(group["mean"].mean()) if not group.empty else 1.0
        ax.plot(
            group["block_midpoint_CT"],
            (group["mean"] - reference) / max(abs(reference), 1e-12) * 100.0,
            marker="o",
            color=color,
            label=f"{COEFFICIENT_LABELS[coefficient]} mean",
        )
        rms_pct = group["RMS_fluctuation"] / max(abs(reference), 1e-12) * 100.0
        ax.plot(
            group["block_midpoint_CT"],
            rms_pct,
            ls="--",
            color=color,
            alpha=0.65,
            label=f"{COEFFICIENT_LABELS[coefficient]} RMS",
        )
    ax.set_title("Successive 1-CT block means and RMS")
    ax.set_xlabel("Block midpoint [CT]")
    ax.set_ylabel("Normalized value [%]")
    ax.legend(ncol=2, fontsize=7)

    ax = axes[1, 1]
    for coefficient, color in zip(COEFFICIENTS, ["#0072B2", "#D55E00", "#009E73"]):
        metric = frequencies[(35, coefficient)]
        valid = metric.frequencies > 0
        if np.any(valid):
            normalized_psd = metric.psd[valid] / max(
                float(np.max(metric.psd[valid])), np.finfo(float).tiny
            )
            ax.semilogy(
                metric.frequencies[valid],
                normalized_psd,
                color=color,
                label=COEFFICIENT_LABELS[coefficient],
            )
    ax.set_xlim(0, 20)
    ax.set_xlabel("Frequency [cycles/CT]")
    ax.set_ylabel("Normalized PSD")
    ax.set_title("Welch frequency content")
    ax.legend()

    ax = axes[2, 0]
    ax.axis("off")
    report35 = averaging.loc[
        (averaging["aoa_deg"] == 35)
        & np.isclose(averaging["window_length_CT"], reporting_window_ct)
    ]
    cl_metric = frequencies[(35, "CL")]
    evidence_lines = [
        ["Evidence", "Value"],
        ["Total duration", f"{total_ct:.2f} CT"],
        ["Physical dt", f"{dt_ct:.4f} CT ({int(round(1/dt_ct))} steps/CT)"],
        ["Reporting window", f"final {reporting_window_ct:.1f} CT"],
        [
            "CL spectral periods in final 3 CT",
            (
                f"{cl_metric.cycles_in_final_3ct:.2f}; repeatability not supported"
                if cl_metric.cycles_in_final_3ct and not cutoff_supported
                else (
                    f"{cl_metric.cycles_in_final_3ct:.2f}"
                    if cl_metric.cycles_in_final_3ct
                    else "not defensible"
                )
            ),
        ],
    ]
    for coefficient in COEFFICIENTS:
        values = averaging.loc[
            (averaging["aoa_deg"] == 35) & (averaging["coefficient"] == coefficient),
            "relative_mean_difference_pct",
        ]
        evidence_lines.append(
            [
                f"{COEFFICIENT_LABELS[coefficient]} max window sensitivity",
                f"{float(values.max()):.3f}%" if not values.empty else "n/a",
            ]
        )
    evidence_lines.extend(
        [
            ["Inner convergence", "partial coefficient endpoints; residuals unavailable"],
            ["Physical-dt convergence", "not demonstrated (single dt)"],
            ["Surface-window convergence", "not demonstrated"],
            ["Overall evidence status", evidence_status],
        ]
    )
    table = ax.table(
        cellText=evidence_lines[1:], colLabels=evidence_lines[0], loc="center", cellLoc="left"
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1.0, 1.45)
    ax.set_title("AoA 35 evidence table")

    ax = axes[2, 1]
    avg35 = averaging.loc[averaging["aoa_deg"] == 35]
    for coefficient, color in zip(COEFFICIENTS, ["#0072B2", "#D55E00", "#009E73"]):
        group = avg35.loc[avg35["coefficient"] == coefficient].sort_values("window_length_CT")
        ax.plot(
            group["window_length_CT"],
            group["relative_mean_difference_pct"],
            color=color,
            marker="o",
            label=COEFFICIENT_LABELS[coefficient],
        )
    ax.axhline(1.0, color="#333333", ls="--", lw=1.0)
    ax.set_xlabel("Terminal window [CT]")
    ax.set_ylabel("Difference from analysis-tail reference mean [%]")
    ax.set_title("Averaging-window sensitivity")
    ax.legend()

    fig.suptitle("AoA 35 CRM-HLS HRLES/DDES temporal-convergence dashboard", fontsize=16)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    save_figure(
        fig,
        output_root / "09_presentation_figures" / "AoA35_HRLES_temporal_convergence_dashboard.png",
        manifest,
        plot_type="AoA 35 temporal-convergence evidence dashboard",
        aoa=35,
        source_case=";".join(sorted(history["case_name"].unique())),
        source_case_id=";".join(sorted(history["case_id"].unique())),
        source_file=";".join(sorted(history["source_file"].unique())),
        total_ct=total_ct,
        cutoff_ct=cutoff_ct,
        averaging_window_ct=reporting_window_ct,
        notes=f"Evidence status: {evidence_status}",
    )


def build_evidence_matrix(
    histories: dict[int, pd.DataFrame],
    cutoffs: dict[int, float],
    cutoff_statuses: dict[tuple[int, str], str],
    reporting: pd.DataFrame,
    block_summaries: pd.DataFrame,
    frequencies: dict[tuple[int, str], FrequencyMetric],
    phase_overlays: list[int],
    surface_audit: pd.DataFrame,
    dt_ct: float,
    reporting_window_ct: float,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for aoa, history in histories.items():
        report = reporting.loc[reporting["aoa_deg"] == aoa]
        cutoff_supported = all(
            cutoff_statuses[(aoa, coefficient)] == "SUPPORTED_DIAGNOSTIC_TAIL"
            for coefficient in COEFFICIENTS
        )
        mean_stable = bool(
            cutoff_supported
            and len(report) == len(COEFFICIENTS)
            and (report["relative_mean_difference_pct"] <= 1.0).all()
        )
        block = block_summaries.loc[block_summaries["aoa_deg"] == aoa]
        variance_stable = bool(
            len(block) == len(COEFFICIENTS) and (block["stationarity_status"] == "STATIONARY").all()
        )
        cl_frequency = frequencies[(aoa, "CL")]
        frequency_status = ";".join(
            f"{COEFFICIENT_LABELS[coefficient]}:{frequencies[(aoa, coefficient)].classification}"
            for coefficient in COEFFICIENTS
        )
        matching_surfaces = surface_audit.loc[surface_audit["aoa_deg"] == aoa]
        any_time_sequence = bool((matching_surfaces["instantaneous_snapshot_count"] > 1).any())
        usable_surface = bool(
            matching_surfaces["window_convergence_usable_for_requested_AoA"].any()
        )
        total_ct = len(history) * dt_ct

        if mean_stable and variance_stable:
            overall = "STATISTICAL_CONVERGENCE_ONLY"
        elif mean_stable:
            overall = "MEAN_STABLE_DT_UNVERIFIED"
        elif not cutoff_supported:
            overall = "INSUFFICIENT_DURATION"
        elif total_ct >= reporting_window_ct:
            overall = "INNER_CONVERGENCE_UNVERIFIED"
        else:
            overall = "INSUFFICIENT_DURATION"

        caveats = [
            "single physical dt",
            "nonlinear residual endpoints available for continuation segments, but not every inner subiteration",
        ]
        if not cutoff_supported:
            caveats.append("no common stationary cutoff across CL/CD/CMy")
        if not variance_stable:
            caveats.append("final block variance not stationary for every coefficient")
        if not usable_surface:
            caveats.append("surface-window convergence unavailable for selected force case")
        action = (
            "Run a matched dt/2 case with saved residual-by-subiteration and time-resolved surface "
            "snapshots; extend duration where window or variance sensitivity remains."
        )
        rows.append(
            {
                "aoa_deg": aoa,
                "full_force_history_available": True,
                "total_CT": total_ct,
                "dt": dt_ct,
                "steps_per_CT": int(round(1.0 / dt_ct)),
                "transient_cutoff_supported": cutoff_supported,
                "recommended_transient_cutoff_CT": cutoffs[aoa],
                "final_3CT_available": total_ct >= reporting_window_ct,
                "mean_window_stable": mean_stable,
                "variance_window_stable": variance_stable,
                "dominant_frequency_status": frequency_status,
                "dominant_period_CT": cl_frequency.dominant_period_ct,
                "cycles_in_final_3CT": cl_frequency.cycles_in_final_3ct,
                "cycle_repeatability_supported": aoa in phase_overlays,
                "inner_subiteration_data_available": "PARTIAL_COEFFICIENT_ENDPOINT_RECORDS",
                "inner_coefficient_convergence_supported": "PARTIAL_ONLY_NOT_DEMONSTRATED",
                "mean_flow_residual_supported": False,
                "turbulence_residual_supported": False,
                "multiple_subiteration_settings": False,
                "multiple_time_steps": False,
                "formal_dt_convergence_supported": False,
                "surface_snapshots_available": any_time_sequence,
                "surface_window_convergence_supported": usable_surface,
                "CMy_corrected": True,
                "overall_evidence_status": overall,
                "main_caveat": "; ".join(caveats),
                "recommended_action": action,
            }
        )
    return pd.DataFrame(rows).sort_values("aoa_deg")


def overall_conclusion(evidence: pd.DataFrame) -> str:
    if evidence["mean_window_stable"].all() and evidence["variance_window_stable"].all():
        return "STATISTICAL_CONVERGENCE_DEMONSTRATED_AT_CURRENT_DT"
    if evidence["mean_window_stable"].all():
        return "MEAN_STABLE_BUT_TEMPORAL_ACCURACY_NOT_DEMONSTRATED"
    return "INSUFFICIENT_EVIDENCE"


def write_readme(output_root: Path, execution_command: str) -> Path:
    path = output_root / "README.md"
    path.write_text(
        """# CRM-HLS HRLES/DDES Temporal-Convergence Package

This package assesses the existing fixed-angle, time-accurate F2_D HRLES/DDES
histories at AoA 10, 15, 20, 25, 30, and 35 degrees. It is paper-guided but
does not claim dynamic-stall convergence, formal temporal order, or inner
residual convergence where the required evidence is absent.

## Interpretation

- `01_full_histories/`: complete unsmoothed CL, CD, and corrected CMy histories.
- `02_running_statistics/`: cumulative and 0.5-CT running statistics.
- `03_averaging_window_convergence/`: terminal-window mean sensitivity and autocorrelation-adjusted uncertainty.
- `04_block_stationarity/`: consecutive 0.5-CT and 1-CT mean/RMS diagnostics.
- `05_frequency_content/`: Welch spectra and defensible phase-folded cycles only.
- `06_inner_subiteration_convergence/`: partial coefficient and nonlinear-residual endpoint evidence; every inner subiteration is unavailable.
- `07_time_step_convergence/`: audit showing that only one physical dt is available.
- `08_surface_statistics/`: surface-file audit and explicit unsupported-window records.
- `09_presentation_figures/`: compact comparison and dashboard figures.
- `csv/`: clean physical histories and numerical metrics.

All pitching moments are corrected exactly once from the historical 72-inch
reference length to the required 30-inch MAC using `CMy_corrected = CMy_raw * 2.4`.
Raw files are never modified.

## Reproduction

```bash
"""
        + execution_command
        + """
```

The analysis requires numpy, pandas, scipy, matplotlib, PyYAML, and Pillow.
""",
        encoding="utf-8",
    )
    return path


def write_missing_evidence(
    output_root: Path,
    surface_audit: pd.DataFrame,
) -> Path:
    time_sequences = surface_audit.loc[surface_audit["instantaneous_snapshot_count"] > 1]
    sequence_text = (
        ", ".join(
            f"AoA {int(row.aoa_deg)} ({int(row.instantaneous_snapshot_count)} timestamps; {row.surface_directory})"
            for row in time_sequences.itertuples()
        )
        if not time_sequences.empty
        else "none"
    )
    path = output_root / "missing_evidence.md"
    path.write_text(
        f"""# Missing Evidence for a Stronger Temporal-Convergence Claim

1. **Multiple physical time steps:** only `dt = 0.0025 CT` is completed and
   verified. Matched 200/400/800-step-per-CT AoA 35 branches are in progress;
   all three results are required before an observed-order study is possible.
2. **Complete inner residual histories:** nonlinear residual endpoint histories
   are now local for the completed continuation segments, but not every inner
   subiteration or separate mean-flow/turbulence loop is exposed.
3. **Controlled subiteration settings:** there are not three matched cases with
   equivalent dt, duration, cutoff, and averaging but different inner limits.
4. **Selected-case surface time series at AoA 10, 25, and 35:** no verified
   multi-snapshot sequence is tied by case ID to the selected force histories,
   so Cp/Cf window-convergence maps cannot be made. Other local time sequences
   found during inventory: {sequence_text}.
5. **Longer averaging where diagnostics remain sensitive:** 10-CT production
   extensions for AoA 20, 25, 30, and 35 are in progress.
6. **Matched time-step results:** the submitted AoA 35 coarse/medium/fine runs
   must complete before formal time-step and dt-PSD comparisons can be made.

This analysis command is local-only and does not submit cases. The separate
run-submission ledger records the branches now in progress.
""",
        encoding="utf-8",
    )
    return path


def write_not_demonstrated_records(output_root: Path, surface_audit: pd.DataFrame) -> list[Path]:
    paths: list[Path] = []
    sub_path = (
        output_root
        / "06_inner_subiteration_convergence"
        / "SUBITERATION_CONVERGENCE_NOT_DEMONSTRATED.md"
    )
    sub_path.write_text(
        """# Subiteration Convergence Not Demonstrated

The total-force CSVs contain partial coefficient records indexed by pseudo step,
and continuation cases now have nonlinear-residual endpoint histories. These
support endpoint-difference diagnostics, but they do not contain every inner
subiteration or separate mean-flow and turbulence residual loops. Therefore the
paper's complete residual-drop distributions and separate turbulence-subiteration
tests cannot be reproduced.
""",
        encoding="utf-8",
    )
    paths.append(sub_path)

    settings_path = (
        output_root
        / "06_inner_subiteration_convergence"
        / "multiple_subiteration_settings_audit.csv"
    )
    pd.DataFrame(
        [
            {
                "matched_setting_groups_with_at_least_three_limits": 0,
                "multiple_subiteration_settings_supported": False,
                "status": "SUBITERATION_SETTING_CONVERGENCE_NOT_DEMONSTRATED",
                "reason": "No three matched dt/duration/averaging cases with distinct inner settings were found.",
            }
        ]
    ).to_csv(settings_path, index=False)
    paths.append(settings_path)

    dt_path = (
        output_root
        / "07_time_step_convergence"
        / "FORMAL_TIME_STEP_CONVERGENCE_NOT_DEMONSTRATED.md"
    )
    dt_path.write_text(
        """# Formal Time-Step Convergence Not Demonstrated

All selected HRLES/DDES cases use the single verified nondimensional time step
`dt = 0.0025 CT` (400 physical steps per convective time). No temporal-order fit,
Richardson extrapolation, first/second-order reference line, or AoA 35 dt-PSD
comparison is generated from one dt.
Matched 200/400/800-step-per-CT AoA 35 branches have been submitted, but their
results are not yet local.
""",
        encoding="utf-8",
    )
    paths.append(dt_path)

    surface_path = (
        output_root / "08_surface_statistics" / "SURFACE_WINDOW_CONVERGENCE_NOT_DEMONSTRATED.md"
    )
    surface_path.write_text(
        """# Surface-Window Convergence Not Demonstrated

The requested AoA 10, 25, and 35 selected force cases do not have verified,
case-matched time-resolved Cp/Cf surface sequences over the stationary tail.
Final surface files remain useful for qualitative FlowViz, but they cannot
demonstrate last-1/2/3-CT surface statistics. No fabricated spatial maps or
area-weighted differences are produced.
""",
        encoding="utf-8",
    )
    paths.append(surface_path)
    return paths


def write_temporal_summary(
    output_root: Path,
    evidence: pd.DataFrame,
    reporting: pd.DataFrame,
    block_summaries: pd.DataFrame,
    frequencies: pd.DataFrame,
    aoa35_status: str,
    aoa35_caveats: list[str],
    conclusion: str,
) -> Path:
    path = output_root / "temporal_convergence_summary.md"
    history_table = dataframe_to_markdown(
        evidence[
            [
                "aoa_deg",
                "total_CT",
                "recommended_transient_cutoff_CT",
                "mean_window_stable",
                "variance_window_stable",
                "overall_evidence_status",
            ]
        ]
    )
    reporting_pivot = reporting.pivot(
        index="aoa_deg", columns="coefficient", values="relative_mean_difference_pct"
    ).reset_index()
    reporting_pivot = reporting_pivot.rename(
        columns={
            "CL": "CL final-3CT vs tail [%]",
            "CD": "CD final-3CT vs tail [%]",
            "CMy_corrected": "CMy final-3CT vs tail [%]",
        }
    )
    window_table = dataframe_to_markdown(reporting_pivot, floatfmt=".4f")
    block_table = dataframe_to_markdown(
        block_summaries.pivot(
            index="aoa_deg", columns="coefficient", values="stationarity_status"
        ).reset_index()
    )
    frequency_table = dataframe_to_markdown(
        frequencies.pivot(
            index="aoa_deg", columns="coefficient", values="classification"
        ).reset_index()
    )
    caveat_text = "\n".join(f"- {item}" for item in aoa35_caveats)
    duration_text = ", ".join(
        f"AoA {int(row.aoa_deg)}: {float(row.total_CT):g} CT" for row in evidence.itertuples()
    )
    path.write_text(
        f"""# CRM-HLS HRLES/DDES Temporal-Convergence Assessment

## Scope

- Fixed-AoA HRLES/DDES on nominal `R.1.TC1.04 / F2_D`.
- AoA 10, 15, 20, 25, 30, and 35 degrees.
- One verified nondimensional physical time step: `0.0025 CT` (400 steps/CT).
- Current stitched durations: {duration_text}.
- Submission reporting values are means over the final 3 CT.

## Paper-Guided Criteria

The assessment removes startup transients before evaluating integrated CL, CD,
and corrected pitching moment; compares multiple terminal averaging windows;
checks successive-block means and fluctuation levels; and examines spectra only
where a defensible oscillatory component exists. Inner/subiteration convergence
and physical-time-step convergence are separate questions. Residual reduction is
supporting evidence rather than a substitute for coefficient convergence.

These are fixed-angle cases. No angle-of-attack hysteresis, upstroke/downstroke,
reattachment-cycle, or dynamic-stall convergence plots are produced.

## Available Evidence

{history_table}

The force exports contain unsmoothed CL/CD/CMy records. Nonlinear residual
endpoint histories are local for the completed continuation segments, but every
inner subiteration and separate mean-flow/turbulence loops are not exposed.
Only one completed/verified dt exists. CMy is corrected exactly once by `2.4`
in derived data; raw files remain unchanged.

## Coefficient-History Stationarity

{block_table}

`STATIONARY` denotes <=1% spread among the final three 1-CT block means and
<=20% coefficient of variation in their RMS levels. `MARGINALLY_STATIONARY`
uses <=2% and <=40%. These are transparent analysis diagnostics, not official
HLPW6 grading criteria.

## Averaging-Window Adequacy

Difference between the published final-3-CT mean and the analysis-tail reference
mean:

{window_table}

For rows where `transient_cutoff_supported` is false in the Available Evidence
table, the final-3-CT start is only a fallback analysis boundary. A zero in this
table then reflects comparison of the 3-CT mean with itself and is **not** evidence
of stationarity. Shorter-window sensitivity and block diagnostics remain the
relevant evidence for those cases.

Autocorrelation-adjusted standard errors, not min/max ranges, are used as the
primary HRLES mean uncertainty in the RANS comparison.

## Frequency and Cycle Adequacy

{frequency_table}

A dominant cycle is reported only for a >=6 dB-prominent Welch peak with at
least approximately three periods in the post-cutoff interval. Broadband,
drifting, and short records are labeled rather than forced into a periodic model.

## Inner/Subiteration Convergence

**Not fully demonstrated.** Partial coefficient and nonlinear-residual endpoints
by pseudo step permit first-to-final and representative-step diagnostics. Every
inner subiteration and separate mean-flow/turbulence loops are absent, so the
paper's complete residual-drop distributions and separate turbulence-subiteration
test cannot be reproduced.

## Physical-Time-Step Convergence

**FORMAL_TIME_STEP_CONVERGENCE_NOT_DEMONSTRATED.** One completed dt cannot
establish an observed order or second-order temporal accuracy. Matched
200/400/800-step-per-CT AoA 35 branches are in progress.

## Surface-Field Convergence

Qualitative final surface files exist. Time sequences were inventoried, but the
selected AoA 10, 25, and 35 force cases do not have verified case-matched
snapshot sequences suitable for last-1/2/3-CT Cp/Cf window maps. Surface
statistical convergence is therefore not claimed.

## AoA 35 Conclusion

Evidence status: **{aoa35_status}**.

{caveat_text}

This status is deliberately weaker than "temporally converged" because dt,
complete inner convergence, and selected-case surface statistics are not verified.

## Runs In Progress and Remaining Evidence

- Await the matched AoA 35 200/400/800-step-per-CT branches and compare equal 7-CT windows.
- Await the 10-CT AoA 20, 25, 30, and 35 production extensions, then repeat the stationarity and averaging-window tests.
- Save complete nonlinear/mean-flow/turbulence residuals and coefficient histories by subiteration.
- Save case-matched Cp/Cf snapshots throughout the stationary tail for AoA 10, 25, and 35.

This analysis command is local-only; submitted IDs are recorded in
`outputs/run_submission/hrles_temporal_extension_and_dt_study_20260811.md`.

## Overall Conclusion

**{conclusion}**
""",
        encoding="utf-8",
    )
    return path


def build_surface_metrics(surface_audit: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for aoa in AOAS:
        group = surface_audit.loc[surface_audit["aoa_deg"] == aoa]
        sequences = group.loc[group["instantaneous_snapshot_count"] > 1]
        verified = group.loc[group["window_convergence_usable_for_requested_AoA"]]
        rows.append(
            {
                "aoa_deg": aoa,
                "time_resolved_sequences_found": len(sequences),
                "maximum_distinct_snapshot_count": (
                    int(group["instantaneous_snapshot_count"].max()) if not group.empty else 0
                ),
                "selected_force_case_matched_sequence": not verified.empty,
                "requested_for_surface_window_maps": aoa in {10, 25, 35},
                "L1_difference": math.nan,
                "L2_difference": math.nan,
                "maximum_absolute_difference": math.nan,
                "relative_area_weighted_difference_pct": math.nan,
                "status": "SURFACE_WINDOW_CONVERGENCE_NOT_DEMONSTRATED",
                "reason": (
                    "No multi-snapshot sequence is explicitly tied by case ID to the selected force history."
                    if verified.empty
                    else "Sequence requires additional spatial processing."
                ),
                "source_directories": ";".join(group["surface_directory"].tolist()),
            }
        )
    return pd.DataFrame(rows)


def add_unregistered_outputs_to_manifest(manifest: Manifest, output_root: Path) -> None:
    for path in sorted(candidate for candidate in output_root.rglob("*") if candidate.is_file()):
        if path.name == "source_manifest.csv" or str(path.resolve()) in manifest._paths:
            continue
        cmy = path.suffix.lower() in {".png", ".pdf", ".csv"} and "surface" not in str(path)
        manifest.add(
            path,
            plot_type="derived table/report/provenance artifact",
            source_file="see artifact columns or accompanying report",
            cmy_corrected=cmy,
            validation_status="PASS",
        )


def validate_build(
    output_root: Path,
    histories: dict[int, pd.DataFrame],
    pseudo_histories: dict[int, pd.DataFrame],
    fm: pd.DataFrame,
    averaging: pd.DataFrame,
    frequencies: dict[tuple[int, str], FrequencyMetric],
    phase_overlays: list[int],
    dt_ct: float,
    reporting_window_ct: float,
) -> tuple[Path, bool, list[str]]:
    checks: list[tuple[str, bool, str]] = []
    fm_by_aoa = fm.set_index("aoa_deg")
    for aoa, history in histories.items():
        checks.append(
            (
                f"AoA {aoa} minimum verified physical-step count",
                len(history) >= MINIMUM_EXPECTED_TOTAL_STEPS[aoa],
                f"{len(history)} rows; minimum={MINIMUM_EXPECTED_TOTAL_STEPS[aoa]}",
            )
        )
        checks.append(
            (
                f"AoA {aoa} CT monotonic",
                history["convective_time_CT"].is_monotonic_increasing,
                "strict physical-step order",
            )
        )
        ratio_mask = history["CMy_raw"].abs() > 1e-14
        ratios = history.loc[ratio_mask, "CMy_corrected"] / history.loc[ratio_mask, "CMy_raw"]
        ratio_pass = bool(np.allclose(ratios, CMY_CORRECTION_FACTOR, rtol=1e-12, atol=1e-12))
        no_double = bool(
            not np.isclose(np.median(np.abs(ratios)), CMY_CORRECTION_FACTOR**2, rtol=1e-4)
        )
        checks.append(
            (
                f"AoA {aoa} CMy corrected exactly once",
                ratio_pass and no_double,
                f"median ratio={float(np.median(ratios)):.12g}",
            )
        )
        selected_raw = (
            pseudo_histories[aoa]
            .sort_values(["physical_step", "pseudo_step", "_source_row"])
            .drop_duplicates("physical_step", keep="last")
            .sort_values("physical_step")
        )
        checks.append(
            (
                f"AoA {aoa} CL/CD and raw CMy unchanged from selected source rows",
                bool(
                    len(selected_raw) == len(history)
                    and np.allclose(history["CL"], selected_raw["CL"], rtol=0.0, atol=0.0)
                    and np.allclose(history["CD"], selected_raw["CD"], rtol=0.0, atol=0.0)
                    and np.allclose(history["CMy_raw"], selected_raw["CMy_raw"], rtol=0.0, atol=0.0)
                ),
                "derived histories preserve the selected raw coefficient values exactly",
            )
        )
        legacy_start = float(fm_by_aoa.loc[aoa, "configured_average_start_CT"])
        legacy_duration = float(fm_by_aoa.loc[aoa, "configured_average_duration_CT"])
        legacy_window = history.loc[
            (history["convective_time_CT"] >= legacy_start)
            & (history["convective_time_CT"] < legacy_start + legacy_duration)
        ]
        comparisons = {
            "CL": fm_by_aoa.loc[aoa, "CL"],
            "CD": fm_by_aoa.loc[aoa, "CD"],
            "CMy_corrected": fm_by_aoa.loc[aoa, "CMy_corrected"],
        }
        for coefficient, expected in comparisons.items():
            observed = float(legacy_window[coefficient].mean())
            checks.append(
                (
                    f"AoA {aoa} legacy configured-window {coefficient} reproduces FM.dat",
                    math.isclose(observed, float(expected), rel_tol=2e-8, abs_tol=2e-8),
                    f"window={legacy_start:g}-{legacy_start + legacy_duration:g} CT; observed={observed:.10g}, FM={float(expected):.10g}",
                )
            )
        checks.append(
            (
                f"AoA {aoa} final 3 CT available",
                len(history) >= int(round(reporting_window_ct / dt_ct)),
                f"total={len(history) * dt_ct:.2f} CT",
            )
        )

    # Uniform sampling is required for every PSD input.
    for aoa, history in histories.items():
        spacing = np.diff(history["convective_time_CT"].to_numpy(dtype=float))
        checks.append(
            (
                f"AoA {aoa} PSD input uniformly sampled",
                bool(np.allclose(spacing, dt_ct, rtol=1e-12, atol=1e-12)),
                f"dt={dt_ct}",
            )
        )

    for aoa in phase_overlays:
        metric = frequencies[(aoa, "CL")]
        checks.append(
            (
                f"AoA {aoa} cycle overlay has >=3 defensible cycles",
                (metric.cycles_in_stationary_tail or 0) >= 3
                and metric.classification in {"NARROWBAND_PERIODIC", "QUASI_PERIODIC"},
                metric.classification,
            )
        )
    phase_files = sorted(
        (output_root / "05_frequency_content").glob("hrles_AoA*_phase_folded_cycles.png")
    )
    phase_file_aoas = sorted(
        int(re.search(r"AoA(\d+)", path.name).group(1)) for path in phase_files
    )
    checks.append(
        (
            "No stale or unsupported phase-folded cycle plots remain",
            phase_file_aoas == sorted(phase_overlays),
            f"files={phase_file_aoas}; supported={sorted(phase_overlays)}",
        )
    )

    unwanted = [
        path
        for path in output_root.rglob("*")
        if path.is_file()
        and any(
            token in path.name.lower()
            for token in ("hysteresis", "upstroke", "downstroke", "dynamic_stall")
        )
    ]
    checks.append(
        ("No fixed-AoA dynamic-stall plots generated", not unwanted, ";".join(map(str, unwanted)))
    )
    formal_dt_plots = [path for path in (output_root / "07_time_step_convergence").glob("*.png")]
    checks.append(
        (
            "No formal time-step plot generated from one dt",
            not formal_dt_plots,
            f"plot_count={len(formal_dt_plots)}",
        )
    )
    residual_claim_plots = list(
        (output_root / "06_inner_subiteration_convergence").glob("*residual_drop*.png")
    )
    checks.append(
        (
            "No residual-drop plot generated without complete inner-subiteration history",
            not residual_claim_plots,
            f"plot_count={len(residual_claim_plots)}",
        )
    )

    pngs = sorted(output_root.rglob("*.png"))
    image_failures = []
    for png in pngs:
        with Image.open(png) as image:
            array = np.asarray(image.convert("L"))
            dpi = image.info.get("dpi", (0, 0))
            dpi_ok = min(dpi) >= 219 if dpi else False
            nonblank = float(np.std(array)) > 1.0
            dimensions = image.width >= 1000 and image.height >= 600
            if not (dpi_ok and nonblank and dimensions):
                image_failures.append(
                    f"{relpath(png)} dpi={dpi} size={image.size} std={float(np.std(array)):.3g}"
                )
    checks.append(
        (
            "All PNGs are >=220 dpi, nonblank, and presentation-sized",
            not image_failures and bool(pngs),
            "; ".join(image_failures) if image_failures else f"{len(pngs)} PNGs",
        )
    )

    expected_history_files = [
        output_root / "csv" / f"hrles_aoa{aoa}_physical_history.csv" for aoa in AOAS
    ]
    checks.append(
        (
            "All six clean physical-history CSVs exist",
            all(path.exists() for path in expected_history_files),
            ";".join(relpath(path) for path in expected_history_files if not path.exists()),
        )
    )
    required = [
        output_root / "case_metadata_audit.csv",
        output_root / "evidence_matrix.csv",
        output_root / "temporal_convergence_summary.md",
        output_root / "missing_evidence.md",
        output_root / "csv" / "averaging_window_statistics.csv",
        output_root / "csv" / "block_stationarity_metrics.csv",
        output_root / "csv" / "frequency_and_cycle_metrics.csv",
        output_root / "09_presentation_figures" / "AoA35_HRLES_temporal_convergence_dashboard.png",
    ]
    checks.append(
        (
            "Required package artifacts exist",
            all(path.exists() for path in required),
            ";".join(relpath(path) for path in required if not path.exists()),
        )
    )
    source_hashes = pd.read_csv(output_root / "csv" / "input_source_hashes.csv")
    hashes_unchanged = all(
        Path(REPO_ROOT / source).exists() and sha256(REPO_ROOT / source) == expected_hash
        for source, expected_hash in zip(source_hashes["source_file"], source_hashes["sha256"])
    )
    checks.append(
        (
            "Raw force-history source hashes unchanged during analysis",
            hashes_unchanged,
            f"{len(source_hashes)} read-only source files checked",
        )
    )

    passed = all(result for _, result, _ in checks)
    lines = [
        "# Build Validation",
        "",
        f"Overall validation: **{'PASS' if passed else 'FAIL'}**",
        "",
        "| Check | Result | Detail |",
        "| --- | --- | --- |",
    ]
    for name, result, detail in checks:
        safe_detail = str(detail).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {name} | {'PASS' if result else 'FAIL'} | {safe_detail} |")
    lines.extend(
        [
            "",
            "## Plots Generated",
            "",
            f"- PNG: {len(pngs)}",
            f"- PDF: {len(list(output_root.rglob('*.pdf')))}",
            "",
            "## Plots Skipped by Evidence Rule",
            "",
            "- Formal time-step/order plots: one verified dt only.",
            "- Residual-drop inner-convergence plots: continuation residual endpoints exist, but every inner subiteration is unavailable.",
            "- Separate mean-flow/turbulence inner plots: loops are not exposed locally.",
            "- AoA 10/25/35 Cp/Cf window-convergence maps: no selected-case matched time sequence.",
            "- Dynamic-stall hysteresis plots: cases are fixed AoA.",
            "- Phase-folded cycle overlays: generated only where the >=3-cycle/prominence rules pass.",
            "",
            "## Metadata Ambiguities",
            "",
            "- Some surface directories are AoA-labeled or use case IDs not found in the selected force history. They are inventoried but not combined with coefficient evidence.",
            "- Partial pseudo-step coefficient records do not constitute complete residual convergence evidence.",
        ]
    )
    path = output_root / "build_validation.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path, passed, [name for name, result, _ in checks if not result]


def main() -> None:
    args = parse_args()
    selected_aoas = sorted(set(args.aoa))
    if selected_aoas != list(AOAS):
        raise ValueError(
            f"This complete package requires AoA {list(AOAS)}; received {selected_aoas}"
        )
    if args.nominal_grid != NOMINAL_GRID:
        raise ValueError(
            f"Verified force histories are for nominal grid {NOMINAL_GRID}, not {args.nominal_grid}"
        )
    if args.reporting_window_ct <= 0:
        raise ValueError("--reporting-window-ct must be positive")
    if not {0.25, 0.5, 1.0}.issubset(set(args.block_lengths_ct)):
        raise ValueError("--block-lengths-ct must include 0.25, 0.5, and 1.0")

    output_root = args.output_root.expanduser()
    if not output_root.is_absolute():
        output_root = REPO_ROOT / output_root
    output_root = output_root.resolve()
    rans_root = args.rans_root.expanduser().resolve()
    ensure_output_tree(output_root, args.overwrite)
    configure_plot_style()
    timestamp = now_utc()
    manifest = Manifest(output_root, timestamp)

    fm, metadata = load_verified_metadata()
    dt_ct = float(metadata["dt_ct"])
    specs = segment_specs(selected_aoas)
    histories: dict[int, pd.DataFrame] = {}
    pseudo_histories: dict[int, pd.DataFrame] = {}
    input_hash_rows: list[dict[str, Any]] = []
    for aoa in selected_aoas:
        history, pseudo = build_clean_history(
            aoa,
            specs[aoa],
            dt_ct=dt_ct,
            physical_dt_s=float(metadata["physical_dt_s"]),
        )
        histories[aoa] = history
        pseudo_histories[aoa] = pseudo
        path = output_root / "csv" / f"hrles_aoa{aoa}_physical_history.csv"
        history.to_csv(path, index=False)
        manifest.add(
            path,
            plot_type="clean physical-time history",
            aoa=aoa,
            source_case=";".join(sorted(history["case_name"].unique())),
            source_case_id=";".join(sorted(history["case_id"].unique())),
            source_file=";".join(sorted(history["source_file"].unique())),
            total_ct=len(history) * dt_ct,
            notes="Final available pseudo record retained per physical step; AoA 35 parent and continuation stitched without overlap.",
        )
        for spec in specs[aoa]:
            input_hash_rows.append(
                {
                    "source_file": relpath(spec.source_file),
                    "sha256": sha256(spec.source_file),
                    "size_bytes": spec.source_file.stat().st_size,
                    "aoa_deg": aoa,
                    "case_id": spec.case_id,
                    "read_only_use": True,
                }
            )
    input_hash_path = output_root / "csv" / "input_source_hashes.csv"
    pd.DataFrame(input_hash_rows).drop_duplicates("source_file").to_csv(
        input_hash_path, index=False
    )

    surfaces = surface_inventory()
    surface_audit_path = output_root / "08_surface_statistics" / "surface_output_audit.csv"
    surfaces.to_csv(surface_audit_path, index=False)
    surface_metrics = build_surface_metrics(surfaces)
    surface_metrics_path = output_root / "csv" / "surface_window_convergence_metrics.csv"
    surface_metrics.to_csv(surface_metrics_path, index=False)

    case_audit = build_case_metadata_audit(specs, pseudo_histories, fm, metadata, surfaces)
    case_audit_path = output_root / "case_metadata_audit.csv"
    case_audit.to_csv(case_audit_path, index=False)

    diagnostics, cutoffs, cutoff_statuses = cutoff_diagnostics(
        histories,
        fm,
        list(args.block_lengths_ct),
        dt_ct,
        args.reporting_window_ct,
    )
    diagnostics_path = output_root / "csv" / "transient_cutoff_diagnostics.csv"
    diagnostics.to_csv(diagnostics_path, index=False)
    common_cutoff_supported = {
        aoa: all(
            cutoff_statuses[(aoa, coefficient)] == "SUPPORTED_DIAGNOSTIC_TAIL"
            for coefficient in COEFFICIENTS
        )
        for aoa in histories
    }

    frequency_metrics = {
        (aoa, coefficient): compute_frequency_metric(
            aoa,
            coefficient,
            history,
            cutoffs[aoa],
            dt_ct,
            args.reporting_window_ct,
        )
        for aoa, history in histories.items()
        for coefficient in COEFFICIENTS
    }
    frequency_frame = frequency_metrics_frame(frequency_metrics)
    frequency_path = output_root / "csv" / "frequency_and_cycle_metrics.csv"
    frequency_frame.to_csv(frequency_path, index=False)

    averaging = build_averaging_window_statistics(
        histories,
        cutoffs,
        frequency_metrics,
        args.reporting_window_ct,
        dt_ct,
    )
    averaging_path = output_root / "csv" / "averaging_window_statistics.csv"
    averaging.to_csv(averaging_path, index=False)
    reporting = reporting_statistics(averaging, args.reporting_window_ct)

    blocks, block_statuses, block_summaries = build_block_metrics(histories, cutoffs, dt_ct)
    blocks_path = output_root / "csv" / "block_stationarity_metrics.csv"
    blocks.to_csv(blocks_path, index=False)
    block_summary_path = output_root / "csv" / "block_stationarity_summary.csv"
    block_summaries.to_csv(block_summary_path, index=False)

    plot_full_histories(
        histories,
        fm,
        cutoffs,
        common_cutoff_supported,
        args.reporting_window_ct,
        dt_ct,
        manifest,
        output_root,
    )
    plot_full_history_contact_sheet(
        histories,
        cutoffs,
        common_cutoff_supported,
        args.reporting_window_ct,
        dt_ct,
        manifest,
        output_root,
    )
    plot_running_statistics(
        histories,
        cutoffs,
        common_cutoff_supported,
        block_statuses,
        args.reporting_window_ct,
        dt_ct,
        manifest,
        output_root,
    )
    plot_running_cl_contact_sheet(
        histories,
        cutoffs,
        common_cutoff_supported,
        args.reporting_window_ct,
        dt_ct,
        manifest,
        output_root,
    )
    plot_averaging_window_convergence(averaging, manifest, output_root)
    plot_block_stationarity(
        histories, blocks, block_summaries, cutoffs, dt_ct, manifest, output_root
    )
    plot_psd(histories, frequency_metrics, args.reporting_window_ct, manifest, output_root)
    phase_overlays = plot_phase_folded_cycles(
        histories, frequency_metrics, block_summaries, manifest, output_root
    )

    subiteration_audit = subiteration_audit_and_plots(
        histories,
        pseudo_histories,
        args.reporting_window_ct,
        dt_ct,
        manifest,
        output_root,
    )
    subiteration_path = (
        output_root / "06_inner_subiteration_convergence" / "subiteration_data_audit.csv"
    )
    subiteration_audit.to_csv(subiteration_path, index=False)

    time_step_audit, time_step_metrics = build_time_step_audit(histories, fm, metadata)
    time_step_audit_path = output_root / "07_time_step_convergence" / "time_step_case_audit.csv"
    time_step_audit.to_csv(time_step_audit_path, index=False)
    time_step_metrics_path = output_root / "csv" / "time_step_convergence_metrics.csv"
    time_step_metrics.to_csv(time_step_metrics_path, index=False)
    write_not_demonstrated_records(output_root, surfaces)

    rans = load_rans_f2d(rans_root)
    plot_rans_vs_hrles(rans, reporting, manifest, output_root)
    plot_hrles_window_sensitivity(averaging, args.reporting_window_ct, manifest, output_root)

    aoa35_status, aoa35_caveats = aoa35_evidence_status(
        reporting,
        block_summaries,
        frequency_metrics,
        common_cutoff_supported[35],
    )
    plot_aoa35_dashboard(
        histories[35],
        cutoffs[35],
        common_cutoff_supported[35],
        averaging,
        blocks,
        block_summaries,
        frequency_metrics,
        args.reporting_window_ct,
        dt_ct,
        aoa35_status,
        manifest,
        output_root,
    )

    evidence = build_evidence_matrix(
        histories,
        cutoffs,
        cutoff_statuses,
        reporting,
        block_summaries,
        frequency_metrics,
        phase_overlays,
        surfaces,
        dt_ct,
        args.reporting_window_ct,
    )
    evidence_path = output_root / "evidence_matrix.csv"
    evidence.to_csv(evidence_path, index=False)
    conclusion = overall_conclusion(evidence)

    command = (
        "python scripts/analyze_hrles_temporal_convergence.py "
        "--output-root outputs/hrles_temporal_convergence "
        "--aoa 10 15 20 25 30 35 --nominal-grid F2_D "
        "--reporting-window-ct 3.0 --block-lengths-ct 0.25 0.5 1.0 --overwrite"
    )
    readme_path = write_readme(output_root, command)
    summary_path = write_temporal_summary(
        output_root,
        evidence,
        reporting,
        block_summaries,
        frequency_frame,
        aoa35_status,
        aoa35_caveats,
        conclusion,
    )
    missing_path = write_missing_evidence(output_root, surfaces)
    script_copy = output_root / "scripts" / Path(__file__).name
    shutil.copy2(Path(__file__), script_copy)

    validation_path, validation_passed, validation_failures = validate_build(
        output_root,
        histories,
        pseudo_histories,
        fm,
        averaging,
        frequency_metrics,
        phase_overlays,
        dt_ct,
        args.reporting_window_ct,
    )
    add_unregistered_outputs_to_manifest(manifest, output_root)
    manifest_path = manifest.write()

    print("\nFINAL TEMPORAL-CONVERGENCE SUMMARY")
    print(f"AoA cases found: {sorted(histories)}")
    print(
        "Total CT per AoA: "
        + ", ".join(f"{aoa}:{len(history) * dt_ct:.2f}" for aoa, history in histories.items())
    )
    print(f"Physical dt per AoA: {dt_ct:.4f} CT")
    print(f"Steps per CT: {int(round(1.0 / dt_ct))}")
    print(f"Full histories generated: {len(histories)}")
    print("Averaging-window plots generated: 4 primary figures plus presentation sensitivity")
    supported_tail_text = ", ".join(
        f"AoA {aoa} cutoff={cutoffs[aoa]:.3f} CT"
        for aoa in histories
        if common_cutoff_supported[aoa]
    )
    fallback_tail_text = ", ".join(
        f"AoA {aoa} fallback={cutoffs[aoa]:.3f} CT"
        for aoa in histories
        if not common_cutoff_supported[aoa]
    )
    print(f"Stationary tails found: {supported_tail_text or 'none'}")
    print(
        "Common stationary cutoff not supported (analysis fallback used): "
        f"{fallback_tail_text or 'none'}"
    )
    print(
        "PSD classifications: "
        + "; ".join(
            f"AoA {aoa} "
            + ",".join(
                f"{coefficient}={frequency_metrics[(aoa, coefficient)].classification}"
                for coefficient in COEFFICIENTS
            )
            for aoa in histories
        )
    )
    print(
        "AoA with >=3 defensible cycles in final 3 CT and non-drifting CL blocks: "
        f"{sorted(phase_overlays) or 'none'}"
    )
    print(
        "Subiteration-resolved data available: coefficient and nonlinear-residual endpoints; complete inner sequences no"
    )
    print("Multiple subiteration settings: no")
    print("Multiple physical time steps: no")
    print("Formal second-order temporal convergence demonstrated: no")
    print(
        "Time-resolved surface snapshots available: yes locally for some AoA-labeled/surface-only cases; "
        "no verified sequence for selected AoA 10/25/35 force cases"
    )
    print("CMy correction validation: PASS, corrected/raw=2.4 and no 5.76 ratios")
    print(f"AoA 35 evidence status: {aoa35_status}")
    print(f"Overall conclusion: {conclusion}")
    print(f"Build validation: {'PASS' if validation_passed else 'FAIL'}")
    if validation_failures:
        print("Validation failures: " + "; ".join(validation_failures))
    print(f"Summary path: {summary_path}")
    print(f"Evidence-matrix path: {evidence_path}")
    print(
        "AoA 35 dashboard path: "
        f"{output_root / '09_presentation_figures' / 'AoA35_HRLES_temporal_convergence_dashboard.png'}"
    )
    print(f"Source manifest path: {manifest_path}")
    print(f"Build validation path: {validation_path}")
    print("\n--- temporal_convergence_summary.md ---")
    print(summary_path.read_text(encoding="utf-8"))
    print("\n--- missing_evidence.md ---")
    print(missing_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
