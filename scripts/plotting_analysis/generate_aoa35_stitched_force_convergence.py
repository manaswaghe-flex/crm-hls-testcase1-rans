#!/usr/bin/env python3
"""Generate stitched AoA 35 force-convergence plots with last-1000 metrics."""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = SCRIPT_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT  # noqa: E402
from cmy_normalization import (  # noqa: E402
    correction_metadata,
    correct_cmy_columns,
)


FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
REGISTRY_CSV = DATA_DIR / "processed" / "case_registry.csv"
OUT_ROOT = (
    OUTPUTS_DIR
    / "convergence"
    / "combined"
    / "forces"
    / "presentation_force_histories"
    / "aoa35_stitched"
)
STITCHED_CSV_DIR = OUT_ROOT / "csv"
FAMILY_PLOT_DIR = OUT_ROOT / "family_specific"
ZOOM_DIR = OUT_ROOT / "final1000_zoom"
ALL_FAMILY_DIR = OUT_ROOT / "all_families"
STATS_CSV = OUT_ROOT / "aoa35_force_last1000_stats.csv"
SUMMARY_MD = OUT_ROOT / "aoa35_stitched_force_convergence_summary.md"
SHARED_SUMMARY_MD = OUT_ROOT / "shared_ylim_plot_summary.md"

QUANTITIES = [("CL", "CL"), ("CD", "CD"), ("CMy", "CMy")]


@dataclass(frozen=True)
class FamilySpec:
    family_key: str
    family_label: str
    grid_label: str
    file_stem: str
    cases: tuple[tuple[str, str], ...]


FAMILIES = [
    FamilySpec(
        "family1",
        "Family 1",
        "3f",
        "family1_3f",
        (("2k", "tc1_f1_3f_aoa35"), ("10k", "tc1_f1_3f_aoa35_10k")),
    ),
    FamilySpec(
        "family2",
        "Family 2",
        "4f",
        "family2_4f",
        (("2k", "tc1_f2_4f_aoa35"), ("10k", "tc1_f2_4f_aoa35_10k")),
    ),
    FamilySpec(
        "family3",
        "Family 3",
        "F1_D",
        "family3_F1_D",
        (
            ("2k", "tc1_f3_F1_D_aoa35"),
            ("10k", "tc1_f3_F1_D_aoa35_10k"),
            ("20k", "tc1_f3_F1_D_aoa35_20k"),
        ),
    ),
    FamilySpec(
        "family4",
        "Family 4",
        "F2_D",
        "family4_F2_D",
        (
            ("2k", "tc1_f4_F2_D_aoa35"),
            ("10k", "tc1_f4_F2_D_aoa35_10k"),
            ("20k", "tc1_f4_F2_D_aoa35_20k"),
        ),
    ),
]

COLORS = {
    "Family 1": "#1f77b4",
    "Family 2": "#ff7f0e",
    "Family 3": "#2ca02c",
    "Family 4": "#d62728",
}


def padded_limits(values: pd.Series, pad_fraction: float) -> tuple[float, float]:
    clean = pd.to_numeric(values, errors="coerce").dropna()
    if clean.empty:
        return (0.0, 1.0)
    ymin = float(clean.min())
    ymax = float(clean.max())
    span = ymax - ymin
    if span <= 0:
        pad = abs(ymax) * pad_fraction if ymax else pad_fraction
    else:
        pad = span * pad_fraction
    return ymin - pad, ymax + pad


def final_region_df(stitched: pd.DataFrame, step_window: float = 3000.0) -> pd.DataFrame:
    if stitched.empty:
        return stitched.copy()
    final_step = float(stitched["stitched_pseudo_step"].max())
    region = stitched[stitched["stitched_pseudo_step"].ge(final_step - step_window + 1.0)].copy()
    return region if not region.empty else stitched.tail(min(3000, len(stitched))).copy()


def force_csv(case_name: str) -> Path:
    return FORCE_DIR / f"{case_name}_total_forces.csv"


def read_force_csv(case_name: str) -> pd.DataFrame:
    path = force_csv(case_name)
    df = correct_cmy_columns(
        pd.read_csv(path),
        source_is_raw=True,
        add_metadata=False,
    )
    if "pseudo_step" not in df.columns:
        df["pseudo_step"] = range(len(df))
    for col in ["pseudo_step", "CL", "CD", "CMy"]:
        if col not in df.columns:
            raise ValueError(f"{path} is missing required column {col}")
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["pseudo_step", "CL", "CD", "CMy"]).sort_values("pseudo_step")
    return df


def load_registry() -> pd.DataFrame:
    if not REGISTRY_CSV.exists():
        return pd.DataFrame()
    return pd.read_csv(REGISTRY_CSV)


def registry_name_for_id(registry: pd.DataFrame, case_id: object) -> str:
    if registry.empty or pd.isna(case_id):
        return ""
    matches = registry[registry["case_id"].astype(str).eq(str(case_id))]
    if matches.empty:
        return ""
    return str(matches.iloc[0]["case_name"])


def parent_name(registry: pd.DataFrame, case_name: str) -> str:
    if registry.empty or "parent_case_id" not in registry.columns:
        return ""
    matches = registry[registry["case_name"].astype(str).eq(case_name)]
    if matches.empty:
        return ""
    return registry_name_for_id(registry, matches.iloc[0].get("parent_case_id", ""))


def available_family_cases(spec: FamilySpec) -> list[tuple[str, str]]:
    return [
        (run_label, case_name)
        for run_label, case_name in spec.cases
        if force_csv(case_name).exists()
    ]


def stitch_family(
    spec: FamilySpec, registry: pd.DataFrame
) -> tuple[pd.DataFrame, list[dict[str, object]], list[str]]:
    segments = []
    offset_notes: list[str] = []
    segment_records: list[dict[str, object]] = []
    previous_final_stitched: float | None = None

    for run_label, case_name in available_family_cases(spec):
        df = read_force_csv(case_name)
        original_first = float(df["pseudo_step"].iloc[0])
        original_final = float(df["pseudo_step"].iloc[-1])
        if previous_final_stitched is None:
            offset = 0.0
            reason = "baseline/no suffix starts at offset 0"
        elif original_first >= previous_final_stitched:
            offset = 0.0
            reason = (
                f"raw pseudo_step starts at {original_first:g}, already beyond previous stitched final "
                f"{previous_final_stitched:g}; no offset applied"
            )
        else:
            offset = previous_final_stitched + 1.0 - original_first
            parent = parent_name(registry, case_name)
            if parent:
                reason = (
                    f"parent registry maps {case_name} to {parent}; raw pseudo_step restarts at "
                    f"{original_first:g}, so offset {offset:g} continues after previous final "
                    f"{previous_final_stitched:g}"
                )
            else:
                reason = (
                    f"parent metadata incomplete; suffix/run-order inference used; raw pseudo_step restarts at "
                    f"{original_first:g}, so offset {offset:g} continues after previous final "
                    f"{previous_final_stitched:g}"
                )

        out = pd.DataFrame(
            {
                "family_label": spec.family_label,
                "grid_label": spec.grid_label,
                "case_name": case_name,
                "run_label": run_label,
                "original_pseudo_step": df["pseudo_step"],
                "stitched_pseudo_step": df["pseudo_step"] + offset,
                "CL": df["CL"],
                "CD": df["CD"],
                "CMy": df["CMy"],
            }
        )
        segments.append(out)
        stitched_final = float(out["stitched_pseudo_step"].iloc[-1])
        segment_records.append(
            {
                "case_name": case_name,
                "run_label": run_label,
                "offset": offset,
                "original_first": original_first,
                "original_final": original_final,
                "stitched_first": float(out["stitched_pseudo_step"].iloc[0]),
                "stitched_final": stitched_final,
                "reason": reason,
            }
        )
        offset_notes.append(f"{spec.family_label} / {spec.grid_label} {run_label}: {reason}.")
        previous_final_stitched = stitched_final

    if not segments:
        return (
            pd.DataFrame(),
            segment_records,
            [f"No force CSVs found for {spec.family_label} / {spec.grid_label}."],
        )
    stitched = pd.concat(segments, ignore_index=True)
    for column, value in correction_metadata().items():
        stitched[column] = value
    STITCHED_CSV_DIR.mkdir(parents=True, exist_ok=True)
    stitched.to_csv(STITCHED_CSV_DIR / f"stitched_{spec.file_stem}_aoa35_forces.csv", index=False)
    return stitched, segment_records, offset_notes


def last1000_stats(
    spec: FamilySpec, stitched: pd.DataFrame, segments: list[dict[str, object]]
) -> list[dict[str, object]]:
    if stitched.empty:
        return []
    final_segment = segments[-1]
    final_run = str(final_segment["run_label"])
    final_case = str(final_segment["case_name"])
    final_run_df = stitched[stitched["case_name"].eq(final_case)].copy()
    final_step = float(final_run_df["stitched_pseudo_step"].max())
    window = final_run_df[final_run_df["stitched_pseudo_step"].ge(final_step - 999.0)].copy()

    rows = []
    for quantity, _ in QUANTITIES:
        final_value = float(final_run_df.iloc[-1][quantity])
        mean = float(window[quantity].mean())
        std = float(window[quantity].std(ddof=0))
        max_abs_dev = float((window[quantity] - final_value).abs().max())
        denom = abs(final_value)
        pct_max_dev = max_abs_dev / denom * 100.0 if denom > 0 else float("inf")
        pct_range = (
            (float(window[quantity].max()) - float(window[quantity].min())) / denom * 100.0
            if denom > 0
            else float("inf")
        )
        note = ""
        if quantity == "CMy" and denom < 0.01:
            note = "CMy final value is near zero; percent metrics are sensitive."
        rows.append(
            {
                "family_label": spec.family_label,
                "grid_label": spec.grid_label,
                "force_field": quantity,
                "final_case_name": final_case,
                "final_run_label": final_run,
                "final_stitched_pseudo_step": final_step,
                "last1000_first_step": float(window["stitched_pseudo_step"].min()),
                "last1000_last_step": float(window["stitched_pseudo_step"].max()),
                "n_samples_last1000": len(window),
                "final_value": final_value,
                "mean_last1000": mean,
                "std_last1000": std,
                "max_abs_deviation_last1000": max_abs_dev,
                "percent_max_deviation_last1000": pct_max_dev,
                "percent_range_last1000": pct_range,
                "pass_1pct": pct_max_dev <= 1.0,
                "notes": note,
                **correction_metadata(),
            }
        )
    return rows


def family_plot_path(spec: FamilySpec, quantity: str) -> Path:
    return FAMILY_PLOT_DIR / f"{spec.file_stem}_aoa35_stitched_{quantity}_1pct.png"


def zoom_plot_path(spec: FamilySpec, quantity: str) -> Path:
    return ZOOM_DIR / f"{spec.file_stem}_aoa35_final1000_{quantity}_1pct.png"


def plot_stitched_family(
    spec: FamilySpec,
    stitched: pd.DataFrame,
    segments: list[dict[str, object]],
    stats_by_quantity: dict[str, dict[str, object]],
) -> list[Path]:
    paths = []
    FAMILY_PLOT_DIR.mkdir(parents=True, exist_ok=True)
    for quantity, ylabel in QUANTITIES:
        final_value = float(stats_by_quantity[quantity]["final_value"])
        band = 0.01 * abs(final_value)
        fig, ax = plt.subplots(figsize=(8.7, 5.2))
        ax.axhspan(
            final_value - band,
            final_value + band,
            color="0.82",
            alpha=0.55,
            label="±1% final value",
        )
        ax.plot(
            stitched["stitched_pseudo_step"],
            stitched[quantity],
            color=COLORS[spec.family_label],
            linewidth=2.0,
            marker="o",
            markevery=max(len(stitched) // 18, 1),
            markersize=3.8,
            label=f"{spec.family_label} / {spec.grid_label}",
        )
        for segment in segments[1:]:
            boundary = float(segment["stitched_first"])
            ax.axvline(boundary, color="0.35", linestyle="--", linewidth=1.0)
            ax.text(
                boundary,
                ax.get_ylim()[1],
                str(segment["run_label"]),
                ha="left",
                va="top",
                fontsize=8,
            )
        for segment in segments:
            mid = (float(segment["stitched_first"]) + float(segment["stitched_final"])) / 2.0
            ax.text(
                mid,
                ax.get_ylim()[0],
                str(segment["run_label"]),
                ha="center",
                va="bottom",
                fontsize=8,
            )
        pct = float(stats_by_quantity[quantity]["percent_max_deviation_last1000"])
        passed = bool(stats_by_quantity[quantity]["pass_1pct"])
        ax.annotate(
            f"Final {ylabel}: {final_value:.6g}    Last-1000 max dev: {pct:.3g}%    "
            f"1% criterion: {'PASS' if passed else 'FAIL'}",
            xy=(0.5, -0.18),
            xycoords="axes fraction",
            ha="center",
            va="top",
            fontsize=9,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="0.7", alpha=0.9),
            annotation_clip=False,
        )
        ax.set_title(
            f"AoA 35 stitched {ylabel} convergence: {spec.family_label} / {spec.grid_label}"
        )
        ax.set_xlabel("Stitched pseudo step")
        ax.set_ylabel(ylabel)
        ax.set_xlim(left=0)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best", fontsize=8.5)
        fig.tight_layout(rect=(0.0, 0.08, 1.0, 1.0))
        path = family_plot_path(spec, quantity)
        fig.savefig(path, dpi=240)
        plt.close(fig)
        paths.append(path)
    return paths


def plot_zoom_family(
    spec: FamilySpec,
    stitched: pd.DataFrame,
    segments: list[dict[str, object]],
    stats_by_quantity: dict[str, dict[str, object]],
) -> list[Path]:
    paths = []
    ZOOM_DIR.mkdir(parents=True, exist_ok=True)
    final_case = str(segments[-1]["case_name"])
    final_df = stitched[stitched["case_name"].eq(final_case)].copy()
    final_step = float(final_df["stitched_pseudo_step"].max())
    zoom_df = final_df[final_df["stitched_pseudo_step"].ge(final_step - 999.0)].copy()
    for quantity, ylabel in QUANTITIES:
        final_value = float(stats_by_quantity[quantity]["final_value"])
        band = 0.01 * abs(final_value)
        fig, ax = plt.subplots(figsize=(8.0, 5.0))
        ax.axhspan(
            final_value - band,
            final_value + band,
            color="0.82",
            alpha=0.55,
            label="±1% final value",
        )
        ax.plot(
            zoom_df["stitched_pseudo_step"],
            zoom_df[quantity],
            color=COLORS[spec.family_label],
            linewidth=2.2,
            marker="o",
            markersize=3.8,
            label=f"{spec.family_label} / {spec.grid_label} {segments[-1]['run_label']}",
        )
        pct = float(stats_by_quantity[quantity]["percent_max_deviation_last1000"])
        final_value_text = f"Final {ylabel}: {final_value:.6g}"
        ax.annotate(
            f"{final_value_text}    Max dev: {pct:.3g}%",
            xy=(0.5, -0.18),
            xycoords="axes fraction",
            ha="center",
            va="top",
            fontsize=9,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="0.7", alpha=0.9),
            annotation_clip=False,
        )
        ax.set_title(
            f"AoA 35 {ylabel}, last 1000 iterations: {spec.family_label} / {spec.grid_label}"
        )
        ax.set_xlabel("Stitched pseudo step")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best", fontsize=8.5)
        fig.tight_layout(rect=(0.0, 0.08, 1.0, 1.0))
        path = zoom_plot_path(spec, quantity)
        fig.savefig(path, dpi=240)
        plt.close(fig)
        paths.append(path)
    return paths


def make_contact_sheet(
    image_paths: list[Path], labels: list[str], shape: tuple[int, int], out_path: Path
) -> Path:
    rows, cols = shape
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 4.8, rows * 3.5))
    flat_axes = list(axes.flat) if hasattr(axes, "flat") else [axes]
    for ax, path, label in zip(flat_axes, image_paths, labels):
        ax.imshow(mpimg.imread(path))
        ax.set_title(label, fontsize=10)
        ax.axis("off")
    for ax in flat_axes[len(image_paths) :]:
        ax.axis("off")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return out_path


def plot_all_families(
    stitched_by_family: dict[str, pd.DataFrame], stats_df: pd.DataFrame
) -> list[Path]:
    paths = []
    ALL_FAMILY_DIR.mkdir(parents=True, exist_ok=True)
    for quantity, ylabel in QUANTITIES:
        fig, ax = plt.subplots(figsize=(9.0, 5.5))
        table_rows = []
        for spec in FAMILIES:
            stitched = stitched_by_family.get(spec.family_label)
            if stitched is None or stitched.empty:
                continue
            ax.plot(
                stitched["stitched_pseudo_step"],
                stitched[quantity],
                color=COLORS[spec.family_label],
                linewidth=2.0,
                label=f"{spec.family_label} / {spec.grid_label}",
            )
            final = stitched.iloc[-1]
            ax.plot(
                final["stitched_pseudo_step"],
                final[quantity],
                marker="o",
                color=COLORS[spec.family_label],
                markersize=6,
            )
            stats_row = stats_df[
                stats_df["family_label"].eq(spec.family_label)
                & stats_df["force_field"].eq(quantity)
            ].iloc[0]
            table_rows.append(
                [
                    spec.family_label.replace("Family ", "F"),
                    f"{float(stats_row['final_value']):.4g}",
                    f"{float(stats_row['percent_max_deviation_last1000']):.3g}%",
                ]
            )
        ax.set_title(f"AoA 35 stitched {ylabel} convergence: finest meshes")
        ax.set_xlabel("Stitched pseudo step")
        ax.set_ylabel(ylabel)
        ax.set_xlim(left=0)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best", fontsize=8.5)
        table = ax.table(
            cellText=table_rows,
            colLabels=["Family", "Final", "Max dev"],
            loc="lower right",
            cellLoc="center",
            colLoc="center",
            bbox=[0.60, 0.08, 0.38, 0.25],
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        fig.tight_layout()
        path = ALL_FAMILY_DIR / f"aoa35_stitched_all_families_{quantity}.png"
        fig.savefig(path, dpi=240)
        plt.close(fig)
        paths.append(path)
    return paths


def plot_shared_ylim_contact_sheets(
    stitched_by_family: dict[str, pd.DataFrame],
    stats_df: pd.DataFrame,
    segments_by_family: dict[str, list[dict[str, object]]],
) -> tuple[list[Path], dict[str, tuple[float, float]], dict[str, tuple[float, float]]]:
    paths: list[Path] = []
    full_limits: dict[str, tuple[float, float]] = {}
    final_limits: dict[str, tuple[float, float]] = {}

    for quantity, ylabel in QUANTITIES:
        full_values = []
        final_values = []
        for spec in FAMILIES:
            stitched = stitched_by_family.get(spec.family_label, pd.DataFrame())
            if stitched.empty:
                continue
            full_values.append(stitched[quantity])
            final_values.append(final_region_df(stitched)[quantity])
        full_limits[quantity] = padded_limits(pd.concat(full_values, ignore_index=True), 0.05)
        final_limits[quantity] = padded_limits(pd.concat(final_values, ignore_index=True), 0.10)

        for region_name, ylimits, out_suffix in [
            ("full", full_limits[quantity], "shared_ylim"),
            ("final", final_limits[quantity], "shared_ylim_final_region"),
        ]:
            fig, axes = plt.subplots(2, 2, figsize=(15.8, 10.8), sharey=True)
            fig.patch.set_facecolor("white")
            flat_axes = list(axes.flat)

            for ax, spec in zip(flat_axes, FAMILIES):
                stitched = stitched_by_family.get(spec.family_label, pd.DataFrame())
                segments = segments_by_family.get(spec.family_label, [])
                if stitched.empty:
                    ax.set_title(f"{spec.family_label} / {spec.grid_label}: missing")
                    ax.axis("off")
                    continue

                plot_df = final_region_df(stitched) if region_name == "final" else stitched
                stats_row = stats_df[
                    stats_df["family_label"].eq(spec.family_label)
                    & stats_df["force_field"].eq(quantity)
                ].iloc[0]
                final_value = float(stats_row["final_value"])
                band = 0.01 * abs(final_value)

                ax.axhspan(
                    final_value - band,
                    final_value + band,
                    color="0.82",
                    alpha=0.55,
                    label="±1% final value",
                    zorder=0,
                )
                ax.plot(
                    plot_df["stitched_pseudo_step"],
                    plot_df[quantity],
                    color=COLORS[spec.family_label],
                    linewidth=2.0,
                    marker="o",
                    markevery=max(len(plot_df) // 14, 1),
                    markersize=3.2,
                    label=f"{spec.family_label} / {spec.grid_label}",
                    zorder=2,
                )

                xmin = float(plot_df["stitched_pseudo_step"].min())
                xmax = float(plot_df["stitched_pseudo_step"].max())
                for segment in segments[1:]:
                    boundary = float(segment["stitched_first"])
                    if xmin <= boundary <= xmax:
                        ax.axvline(boundary, color="0.35", linestyle="--", linewidth=1.0)
                        ax.text(
                            boundary,
                            ylimits[1],
                            str(segment["run_label"]),
                            ha="left",
                            va="top",
                            fontsize=8,
                            color="0.25",
                        )
                if region_name == "full":
                    for segment in segments:
                        first = float(segment["stitched_first"])
                        final = float(segment["stitched_final"])
                        if final < xmin or first > xmax:
                            continue
                        mid = (max(first, xmin) + min(final, xmax)) / 2.0
                        ax.text(
                            mid,
                            ylimits[0],
                            str(segment["run_label"]),
                            ha="center",
                            va="bottom",
                            fontsize=8,
                        )

                pct = float(stats_row["percent_max_deviation_last1000"])
                passed = bool(stats_row["pass_1pct"])
                annotation = (
                    f"Final {ylabel}: {final_value:.6g}\n"
                    f"Last-1000 max dev: {pct:.3g}%\n"
                    f"1% criterion: {'PASS' if passed else 'FAIL'}"
                )
                ax.text(
                    0.98,
                    -0.23,
                    annotation,
                    transform=ax.transAxes,
                    ha="right",
                    va="top",
                    fontsize=8.5,
                    bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="0.72", alpha=0.92),
                    clip_on=False,
                )

                title_prefix = "Final-region" if region_name == "final" else "Full-history"
                ax.set_title(
                    f"{title_prefix} AoA 35 {ylabel}: {spec.family_label} / {spec.grid_label}",
                    fontsize=11,
                )
                ax.set_xlabel("Stitched pseudo step")
                ax.set_ylabel(ylabel)
                ax.set_ylim(*ylimits)
                ax.set_xlim(
                    float(plot_df["stitched_pseudo_step"].min()),
                    float(plot_df["stitched_pseudo_step"].max()),
                )
                ax.grid(True, alpha=0.3)
                ax.legend(loc="upper right", fontsize=8)

            fig.suptitle(
                f"AoA 35 stitched {ylabel} convergence, shared y-axis"
                + (" (final region)" if region_name == "final" else ""),
                fontsize=15,
                y=0.995,
            )
            fig.tight_layout(rect=(0.02, 0.04, 1.0, 0.97), h_pad=4.1, w_pad=2.0)
            path = OUT_ROOT / f"aoa35_stitched_{quantity}_contact_sheet_{out_suffix}.png"
            fig.savefig(path, dpi=240, facecolor="white")
            plt.close(fig)
            paths.append(path)

    return paths, full_limits, final_limits


def write_shared_ylim_summary(
    shared_paths: list[Path],
    full_limits: dict[str, tuple[float, float]],
    final_limits: dict[str, tuple[float, float]],
    stats_df: pd.DataFrame,
) -> Path:
    lines = [
        "# AoA 35 Shared-Y Force Contact Sheet Summary",
        "",
        f"Repository: `{REPO_ROOT}`",
        "",
        "Scope: regenerated stitched AoA 35 contact sheets with shared y-axis limits across all four family panels for each force quantity. No Flow360 submissions, solver-setting changes, HLPW6 `.dat` regeneration, or pushes were performed.",
        "",
        "## Shared Y-Limits",
        "",
        "| field | full-history y-limits | final-region y-limits |",
        "| --- | ---: | ---: |",
    ]
    for quantity, _ in QUANTITIES:
        lines.append(
            f"| {quantity} | {full_limits[quantity][0]:.8g} to {full_limits[quantity][1]:.8g} | "
            f"{final_limits[quantity][0]:.8g} to {final_limits[quantity][1]:.8g} |"
        )

    lines.extend(
        [
            "",
            "## Final Values and Last-1000 Max Deviation",
            "",
            "| family | final CL | final CD | final CMy | CL max dev % | CD max dev % | CMy max dev % |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for spec in FAMILIES:
        subset = stats_df[stats_df["family_label"].eq(spec.family_label)].set_index("force_field")
        lines.append(
            f"| {spec.family_label} / {spec.grid_label} | "
            f"{float(subset.loc['CL', 'final_value']):.8g} | "
            f"{float(subset.loc['CD', 'final_value']):.8g} | "
            f"{float(subset.loc['CMy', 'final_value']):.8g} | "
            f"{float(subset.loc['CL', 'percent_max_deviation_last1000']):.4g} | "
            f"{float(subset.loc['CD', 'percent_max_deviation_last1000']):.4g} | "
            f"{float(subset.loc['CMy', 'percent_max_deviation_last1000']):.4g} |"
        )

    lines.extend(["", "## Output Plots", ""])
    for path in shared_paths:
        lines.append(f"- `{path}`")

    lines.extend(
        [
            "",
            "## Slide Deck Recommendation",
            "",
            "- Use `aoa35_stitched_CL_contact_sheet_shared_ylim_final_region.png` when the message is the high-lift Family 1 / 3f branch versus Families 2-4.",
            "- Use `aoa35_stitched_CD_contact_sheet_shared_ylim_final_region.png` to show Family 1 / 3f settling to lower drag than Families 2-4.",
            "- Use `aoa35_stitched_CMy_contact_sheet_shared_ylim_final_region.png` to show the pitching-moment branch separation near final convergence.",
            "- Keep the full-history shared-y plots as backup/context slides because they preserve the entire stitched continuation history.",
            "",
        ]
    )
    SHARED_SUMMARY_MD.write_text("\n".join(lines))
    return SHARED_SUMMARY_MD


def git_status() -> str:
    proc = subprocess.run(
        ["git", "status", "--short", str(OUT_ROOT.relative_to(REPO_ROOT))],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.stdout.strip() or "(clean for requested output path)"


def write_summary(
    found: list[str],
    missing: list[str],
    offset_notes: list[str],
    stats_df: pd.DataFrame,
    plot_paths: list[Path],
    contact_paths: list[Path],
    all_family_paths: list[Path],
) -> Path:
    lines = [
        "# AoA 35 Stitched Force Convergence Summary",
        "",
        f"Repository: `{REPO_ROOT}`",
        "",
        "Scope: stitched AoA 35 finest-mesh force histories and last-1000 ±1% checks. No Flow360 submissions, forks, solver-setting changes, HLPW6 `.dat` regeneration, or pushes were performed.",
        "",
        "## Files Found",
        "",
    ]
    lines.extend(f"- `{name}`" for name in found)
    lines.extend(["", "## Missing Files", ""])
    lines.extend(
        (f"- `{name}`" for name in missing),
    )
    if not missing:
        lines.append("- None")

    lines.extend(["", "## Offset Logic", ""])
    lines.extend(f"- {note}" for note in offset_notes)

    lines.extend(["", "## Last-1000 Statistics", ""])
    lines.append(
        "| family | grid | field | final run | final value | max dev % | range % | pass 1% |"
    )
    lines.append("| --- | --- | --- | --- | ---: | ---: | ---: | --- |")
    for _, row in stats_df.sort_values(["family_label", "force_field"]).iterrows():
        lines.append(
            f"| {row['family_label']} | {row['grid_label']} | {row['force_field']} | {row['final_run_label']} | "
            f"{float(row['final_value']):.8g} | {float(row['percent_max_deviation_last1000']):.3g} | "
            f"{float(row['percent_range_last1000']):.3g} | {'PASS' if bool(row['pass_1pct']) else 'FAIL'} |"
        )

    f1_cl = stats_df[stats_df["family_label"].eq("Family 1") & stats_df["force_field"].eq("CL")]
    if not f1_cl.empty and bool(f1_cl.iloc[0]["pass_1pct"]):
        lines.extend(
            [
                "",
                "## Interpretation",
                "",
                "Family 1 / 3f remains on the higher-lift AoA 35 branch after the 10k continuation, with low last-window variation; this suggests a stable mesh-dependent separated-flow branch rather than an unfinished convergence transient.",
            ]
        )

    lines.extend(["", "## Plots Generated", ""])
    for path in plot_paths:
        lines.append(f"- `{path}`")

    lines.extend(["", "## Contact Sheets", ""])
    for path in contact_paths:
        lines.append(f"- `{path}`")

    lines.extend(["", "## Recommended Deck Plots", ""])
    for path in [
        OUT_ROOT / "aoa35_stitched_family_specific_contact_sheet.png",
        OUT_ROOT / "aoa35_final1000_zoom_contact_sheet.png",
        ALL_FAMILY_DIR / "aoa35_stitched_all_families_CL.png",
    ]:
        lines.append(f"- `{path}`")

    lines.extend(["", "## Git Status", "", "```text", git_status(), "```", ""])
    SUMMARY_MD.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_MD.write_text("\n".join(lines))
    return SUMMARY_MD


def generate() -> (
    tuple[pd.DataFrame, list[Path], list[Path], list[Path], list[str], list[str], Path]
):
    registry = load_registry()
    found: list[str] = []
    missing: list[str] = []
    offset_notes: list[str] = []
    plot_paths: list[Path] = []
    stitched_by_family: dict[str, pd.DataFrame] = {}
    segments_by_family: dict[str, list[dict[str, object]]] = {}
    stats_rows: list[dict[str, object]] = []

    for spec in FAMILIES:
        for _, case_name in spec.cases:
            if force_csv(case_name).exists():
                found.append(str(force_csv(case_name)))
            else:
                missing.append(str(force_csv(case_name)))
        stitched, segments, notes = stitch_family(spec, registry)
        offset_notes.extend(notes)
        stitched_by_family[spec.family_label] = stitched
        segments_by_family[spec.family_label] = segments
        family_stats = last1000_stats(spec, stitched, segments)
        stats_rows.extend(family_stats)
        stats_by_quantity = {str(row["force_field"]): row for row in family_stats}
        plot_paths.extend(plot_stitched_family(spec, stitched, segments, stats_by_quantity))
        plot_paths.extend(plot_zoom_family(spec, stitched, segments, stats_by_quantity))

    stats_df = pd.DataFrame(stats_rows)
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    stats_df.to_csv(STATS_CSV, index=False)

    family_sheet_inputs = [
        family_plot_path(spec, quantity) for spec in FAMILIES for quantity, _ in QUANTITIES
    ]
    family_sheet_labels = [
        f"{spec.family_label} {quantity}" for spec in FAMILIES for quantity, _ in QUANTITIES
    ]
    zoom_sheet_inputs = [
        zoom_plot_path(spec, quantity) for spec in FAMILIES for quantity, _ in QUANTITIES
    ]
    zoom_sheet_labels = [
        f"{spec.family_label} {quantity}" for spec in FAMILIES for quantity, _ in QUANTITIES
    ]
    contact_paths = [
        make_contact_sheet(
            family_sheet_inputs,
            family_sheet_labels,
            (4, 3),
            OUT_ROOT / "aoa35_stitched_family_specific_contact_sheet.png",
        ),
        make_contact_sheet(
            zoom_sheet_inputs,
            zoom_sheet_labels,
            (4, 3),
            OUT_ROOT / "aoa35_final1000_zoom_contact_sheet.png",
        ),
    ]

    for quantity, _ in QUANTITIES:
        inputs = [family_plot_path(spec, quantity) for spec in FAMILIES]
        labels = [f"{spec.family_label} {quantity}" for spec in FAMILIES]
        contact_paths.append(
            make_contact_sheet(
                inputs,
                labels,
                (2, 2),
                OUT_ROOT / f"aoa35_stitched_{quantity}_contact_sheet.png",
            )
        )

    all_family_paths = plot_all_families(stitched_by_family, stats_df)
    plot_paths.extend(all_family_paths)
    shared_paths, full_limits, final_limits = plot_shared_ylim_contact_sheets(
        stitched_by_family,
        stats_df,
        segments_by_family,
    )
    contact_paths.extend(shared_paths)
    shared_summary_path = write_shared_ylim_summary(
        shared_paths, full_limits, final_limits, stats_df
    )
    summary_path = write_summary(
        found, missing, offset_notes, stats_df, plot_paths, contact_paths, all_family_paths
    )
    print(f"shared-y summary path: {shared_summary_path}")
    return stats_df, plot_paths, contact_paths, all_family_paths, found, missing, summary_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--list-only", action="store_true", help="List exact inputs and outputs without plotting."
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.list_only:
        for spec in FAMILIES:
            print(f"{spec.family_label} / {spec.grid_label}")
            for run_label, case_name in spec.cases:
                print(f"  {run_label}: {force_csv(case_name)}")
        print(f"Output root: {OUT_ROOT}")
        return 0

    stats_df, plot_paths, contact_paths, all_family_paths, _, missing, summary_path = generate()
    print(f"stats CSV path: {STATS_CSV}")
    print("main contact sheet paths:")
    for path in contact_paths[:2]:
        print(f"  {path}")
    print("recommended 3 plots for deck:")
    print(f"  {OUT_ROOT / 'aoa35_stitched_family_specific_contact_sheet.png'}")
    print(f"  {OUT_ROOT / 'aoa35_final1000_zoom_contact_sheet.png'}")
    print(f"  {ALL_FAMILY_DIR / 'aoa35_stitched_all_families_CL.png'}")
    print(f"missing files: {', '.join(missing) if missing else 'none'}")
    print(f"plots generated: {len(plot_paths)}")
    print(f"contact sheets generated: {len(contact_paths)}")
    print(f"summary path: {summary_path}")
    print(f"shared-y summary path: {SHARED_SUMMARY_MD}")
    passing = stats_df["pass_1pct"].sum()
    print(f"1pct checks passed: {passing}/{len(stats_df)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
