#!/usr/bin/env python3
"""Plot best-available HRLES force histories with time-accurate annotations."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HISTORY_DIR = REPO_ROOT / "outputs" / "hrles_temporal_convergence" / "csv"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "outputs" / "hrles_force_histories_best_available"
AOAS = (10, 15, 20, 25, 30, 35)
STEPS_PER_CT = 400
FINAL_WINDOW_CT = 3.0
TRAILING_WINDOW_CT = 0.5
STARTUP_MARK_CT = 1.0
CMY_FACTOR = 2.4

COEFFICIENTS = (
    ("CL", "Lift coefficient, $C_L$", "#0072B2"),
    ("CD", "Drag coefficient, $C_D$", "#D55E00"),
    ("CMy_corrected", "Pitching-moment coefficient, $C_{My}$ (corrected)", "#009E73"),
)

STATS_BOX_WIDTH = 0.31
STATS_BOX_HEIGHT = 0.18


def choose_stats_box_location(
    steps: np.ndarray,
    traces: tuple[np.ndarray, ...],
    y_limits: tuple[float, float],
    protected_rectangles: tuple[tuple[float, float, float, float], ...] = (),
) -> tuple[float, float, str, str]:
    """Choose an in-axes annotation position away from plotted traces."""
    x_min, x_max = float(steps[0]), float(steps[-1])
    x_scale = max(x_max - x_min, 1.0)
    y_min, y_max = y_limits
    y_scale = max(y_max - y_min, 1e-12)

    normalized_x = (steps - x_min) / x_scale
    points: list[np.ndarray] = []
    for trace in traces:
        normalized_y = (trace - y_min) / y_scale
        finite = np.isfinite(normalized_x) & np.isfinite(normalized_y)
        points.append(np.column_stack((normalized_x[finite], normalized_y[finite])))
    trace_points = np.vstack(points)

    x_left = 0.018
    x_center = 0.5
    x_right = 0.982
    y_bottom = 0.035
    y_center = 0.5
    y_top = 0.965
    candidates = (
        (
            x_left,
            y_top,
            "left",
            "top",
            (x_left, x_left + STATS_BOX_WIDTH, y_top - STATS_BOX_HEIGHT, y_top),
        ),
        (
            x_center,
            y_top,
            "center",
            "top",
            (
                x_center - STATS_BOX_WIDTH / 2,
                x_center + STATS_BOX_WIDTH / 2,
                y_top - STATS_BOX_HEIGHT,
                y_top,
            ),
        ),
        (
            x_right,
            y_top,
            "right",
            "top",
            (x_right - STATS_BOX_WIDTH, x_right, y_top - STATS_BOX_HEIGHT, y_top),
        ),
        (
            x_left,
            y_center,
            "left",
            "center",
            (
                x_left,
                x_left + STATS_BOX_WIDTH,
                y_center - STATS_BOX_HEIGHT / 2,
                y_center + STATS_BOX_HEIGHT / 2,
            ),
        ),
        (
            x_right,
            y_center,
            "right",
            "center",
            (
                x_right - STATS_BOX_WIDTH,
                x_right,
                y_center - STATS_BOX_HEIGHT / 2,
                y_center + STATS_BOX_HEIGHT / 2,
            ),
        ),
        (
            x_left,
            y_bottom,
            "left",
            "bottom",
            (x_left, x_left + STATS_BOX_WIDTH, y_bottom, y_bottom + STATS_BOX_HEIGHT),
        ),
        (
            x_center,
            y_bottom,
            "center",
            "bottom",
            (
                x_center - STATS_BOX_WIDTH / 2,
                x_center + STATS_BOX_WIDTH / 2,
                y_bottom,
                y_bottom + STATS_BOX_HEIGHT,
            ),
        ),
        (
            x_right,
            y_bottom,
            "right",
            "bottom",
            (x_right - STATS_BOX_WIDTH, x_right, y_bottom, y_bottom + STATS_BOX_HEIGHT),
        ),
    )

    def overlap_area(
        first: tuple[float, float, float, float],
        second: tuple[float, float, float, float],
    ) -> float:
        x0 = max(first[0], second[0])
        x1 = min(first[1], second[1])
        y0 = max(first[2], second[2])
        y1 = min(first[3], second[3])
        return max(0.0, x1 - x0) * max(0.0, y1 - y0)

    scored: list[tuple[float, tuple[float, float, str, str]]] = []
    for text_x, text_y, horizontal_alignment, vertical_alignment, rect in candidates:
        x0, x1, y0, y1 = rect
        dx = np.maximum.reduce(
            (x0 - trace_points[:, 0], np.zeros(len(trace_points)), trace_points[:, 0] - x1)
        )
        dy = np.maximum.reduce(
            (y0 - trace_points[:, 1], np.zeros(len(trace_points)), trace_points[:, 1] - y1)
        )
        distance = np.hypot(dx, dy)
        intersections = int(np.count_nonzero(distance == 0.0))
        proximity = float(np.exp(-distance / 0.035).sum())
        protected_overlap = sum(overlap_area(rect, protected) for protected in protected_rectangles)
        score = intersections * 1_000_000.0 + proximity + protected_overlap * 1_000_000_000.0
        scored.append((score, (text_x, text_y, horizontal_alignment, vertical_alignment)))
    return min(scored, key=lambda item: item[0])[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history-dir", type=Path, default=DEFAULT_HISTORY_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def read_history(path: Path, aoa: int) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Missing stitched history for AoA {aoa}: {path}")
    frame = pd.read_csv(path)
    required = {
        "physical_step_cumulative",
        "convective_time_CT",
        "segment_index",
        "case_id",
        "case_name",
        "CL",
        "CD",
    }
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")

    if "CMy_corrected" not in frame:
        if "CMy_raw" not in frame:
            raise ValueError(f"{path} has neither CMy_corrected nor CMy_raw")
        frame["CMy_corrected"] = pd.to_numeric(frame["CMy_raw"], errors="coerce") * CMY_FACTOR

    numeric = [
        "physical_step_cumulative",
        "convective_time_CT",
        "segment_index",
        "CL",
        "CD",
        "CMy_corrected",
    ]
    for column in numeric:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=numeric).sort_values("physical_step_cumulative")
    frame = frame.drop_duplicates("physical_step_cumulative", keep="last").reset_index(drop=True)
    if frame.empty:
        raise ValueError(f"No finite history rows in {path}")
    if not frame["physical_step_cumulative"].is_monotonic_increasing:
        raise ValueError(f"Physical steps are not monotonic in {path}")
    return frame


def trailing_mean(values: pd.Series) -> pd.Series:
    window = max(2, int(round(TRAILING_WINDOW_CT * STEPS_PER_CT)))
    return values.rolling(window=window, min_periods=max(2, window // 4)).mean()


def robust_limits(values: np.ndarray) -> tuple[float, float]:
    """Keep startup visible without letting a few initialization points flatten the tail."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return -1.0, 1.0
    tail = finite[min(STEPS_PER_CT, max(0, finite.size // 20)) :]
    if tail.size < 20:
        tail = finite
    lo, hi = np.quantile(tail, [0.002, 0.998])
    spread = max(float(hi - lo), abs(float(np.median(tail))) * 0.01, 1e-5)
    return float(lo - 0.12 * spread), float(hi + 0.12 * spread)


def add_ct_axis(ax: plt.Axes) -> None:
    secondary = ax.secondary_xaxis(
        "top",
        functions=(lambda steps: steps / STEPS_PER_CT, lambda ct: ct * STEPS_PER_CT),
    )
    secondary.set_xlabel("Convective time [CT]")


def plot_case(history: pd.DataFrame, aoa: int, output_path: Path, dpi: int) -> dict[str, object]:
    steps = history["physical_step_cumulative"].to_numpy(dtype=float)
    final_step = int(steps[-1])
    total_steps = final_step + 1
    total_ct = total_steps / STEPS_PER_CT
    final_window_steps = int(round(FINAL_WINDOW_CT * STEPS_PER_CT))
    final_window_start = max(int(steps[0]), total_steps - final_window_steps)
    startup_end_step = min(total_steps - 1, int(round(STARTUP_MARK_CT * STEPS_PER_CT)))
    segment_starts = (
        history.groupby("segment_index", sort=True)["physical_step_cumulative"]
        .min()
        .iloc[1:]
        .astype(int)
        .tolist()
    )
    segment_rows = history[["segment_index", "case_id", "case_name"]].drop_duplicates(
        "segment_index"
    )
    selected_ids = segment_rows["case_id"].astype(str).tolist()

    fig, axes = plt.subplots(3, 1, figsize=(13.0, 10.2), sharex=True)
    final_stats: dict[str, tuple[float, float]] = {}
    for index, (column, ylabel, color) in enumerate(COEFFICIENTS):
        ax = axes[index]
        values = history[column].to_numpy(dtype=float)
        mean_series = trailing_mean(history[column])
        final_values = history.loc[
            history["physical_step_cumulative"] >= final_window_start, column
        ]
        final_mean = float(final_values.mean())
        final_std = float(final_values.std(ddof=1))
        final_stats[column] = (final_mean, final_std)

        ax.axvspan(int(steps[0]), startup_end_step, color="#B8B8B8", alpha=0.16, zorder=0)
        ax.axvspan(final_window_start, total_steps - 1, color="#F0C96A", alpha=0.22, zorder=0)
        ax.plot(steps, values, color=color, lw=0.55, alpha=0.52, rasterized=True)
        ax.plot(steps, mean_series, color=color, lw=1.8)
        ax.hlines(
            final_mean, final_window_start, total_steps - 1, color="#202020", lw=1.25, ls="--"
        )
        for boundary in segment_starts:
            ax.axvline(boundary, color="#555555", lw=1.0, ls=":")

        ylo, yhi = robust_limits(values)
        ax.set_ylim(ylo, yhi)
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.25)
        protected_rectangles: tuple[tuple[float, float, float, float], ...] = ()
        if index == 0:
            protected_rectangles = (
                (0.35, 0.995, 0.69, 0.995) if aoa == 35 else (0.35, 0.995, 0.31, 0.69),
            )
        final_mean_trace = np.full_like(values, np.nan)
        final_mean_trace[steps >= final_window_start] = final_mean
        text_x, text_y, horizontal_alignment, vertical_alignment = choose_stats_box_location(
            steps,
            (values, mean_series.to_numpy(dtype=float), final_mean_trace),
            (ylo, yhi),
            protected_rectangles,
        )
        ax.text(
            text_x,
            text_y,
            f"final 3 CT mean = {final_mean:.6f}\nstd = {final_std:.6f}",
            transform=ax.transAxes,
            ha=horizontal_alignment,
            va=vertical_alignment,
            fontsize=9,
            bbox={"facecolor": "white", "edgecolor": "#B0B0B0", "alpha": 0.88, "pad": 4},
            zorder=6,
        )
        if index == 0:
            add_ct_axis(ax)

    axes[-1].set_xlabel("Cumulative physical time step")
    axes[-1].set_xlim(int(steps[0]), total_steps - 1)
    handles = [
        Line2D([0], [0], color="#555555", lw=0.7, alpha=0.65, label="instantaneous coefficient"),
        Line2D([0], [0], color="#202020", lw=1.8, label="trailing 0.5 CT mean"),
        Line2D([0], [0], color="#202020", lw=1.25, ls="--", label="final-3-CT mean"),
        Patch(facecolor="#B8B8B8", alpha=0.3, label="initialization (first 1 CT)"),
        Patch(facecolor="#F0C96A", alpha=0.35, label="final 3 CT reporting window"),
    ]
    if segment_starts:
        handles.append(
            Line2D([0], [0], color="#555555", lw=1.0, ls=":", label="continuation boundary")
        )
    legend_location = "upper right" if aoa == 35 else "center right"
    axes[0].legend(handles=handles, loc=legend_location, ncol=2, fontsize=9)

    pending_note = "Pending extensions excluded; longest completed history shown."
    fig.suptitle(
        f"CRM-HLS HRLES/DDES AoA {aoa}: time-accurate force history\n"
        f"{total_steps:,} physical steps ({total_ct:.2f} CT), 400 steps/CT",
        fontsize=16,
        y=0.985,
    )
    fig.text(
        0.5,
        0.01,
        "Raw fluctuations are physical unsteadiness, not steady-solver nonconvergence. "
        + pending_note
        + "\nDisplay limits emphasize post-startup behavior; CMy is corrected by 2.4.",
        ha="center",
        fontsize=9.5,
        color="#333333",
    )
    fig.tight_layout(rect=(0.035, 0.055, 0.985, 0.93))
    fig.savefig(output_path, dpi=dpi, facecolor="white")
    fig.savefig(output_path.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)

    return {
        "aoa_deg": aoa,
        "selected_case_ids": ";".join(selected_ids),
        "segment_count": len(selected_ids),
        "total_physical_steps": total_steps,
        "total_CT": f"{total_ct:.5f}",
        "steps_per_CT": STEPS_PER_CT,
        "final_window_CT": FINAL_WINDOW_CT,
        "final_window_start_step": final_window_start,
        "continuation_boundaries": ";".join(str(value) for value in segment_starts),
        "CL_final3CT_mean": f"{final_stats['CL'][0]:.9g}",
        "CL_final3CT_std": f"{final_stats['CL'][1]:.9g}",
        "CD_final3CT_mean": f"{final_stats['CD'][0]:.9g}",
        "CD_final3CT_std": f"{final_stats['CD'][1]:.9g}",
        "CMy_corrected_final3CT_mean": f"{final_stats['CMy_corrected'][0]:.9g}",
        "CMy_corrected_final3CT_std": f"{final_stats['CMy_corrected'][1]:.9g}",
        "source_history_csv": str(
            (DEFAULT_HISTORY_DIR / f"hrles_aoa{aoa}_physical_history.csv").relative_to(REPO_ROOT)
        ),
        "output_png": str(output_path.relative_to(REPO_ROOT)),
        "selection_status": "best_completed_local_history; pending extensions excluded",
    }


def write_readme(output_dir: Path, rows: list[dict[str, object]]) -> None:
    lines = [
        "# Best-Available HRLES Force Histories",
        "",
        "These plots show the longest completed, locally available stitched HRLES/DDES history for each AoA.",
        "Pending production extensions and matched time-step-study cases are intentionally excluded.",
        "",
        "Because these are time-accurate simulations, the thin traces represent instantaneous physical unsteadiness.",
        "The thick trace is a trailing 0.5 CT mean, the shaded region is the final 3 CT reporting window,",
        "and dotted vertical lines mark continuation boundaries. The first 1 CT is marked as initialization;",
        "display limits emphasize post-startup fluctuations, so larger initialization excursions can be clipped.",
        "CMy uses the documented 2.4 normalization correction.",
        "",
        "| AoA | Physical steps | Total CT | Completed case chain |",
        "| ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        ids = str(row["selected_case_ids"]).replace(";", "<br>")
        lines.append(
            f"| {row['aoa_deg']} | {row['total_physical_steps']} | {row['total_CT']} | `{ids}` |"
        )
    lines.extend(
        ["", "See `selection.csv` for final-window statistics and exact file provenance.", ""]
    )
    (output_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    args = parse_args()
    history_dir = args.history_dir.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    for aoa in AOAS:
        history_path = history_dir / f"hrles_aoa{aoa}_physical_history.csv"
        output_path = output_dir / f"tc1_hrles_aoa{aoa}_CL_CD_CMy_vs_physical_step.png"
        if output_path.exists() and not args.overwrite:
            raise FileExistsError(f"Output exists; pass --overwrite: {output_path}")
        history = read_history(history_path, aoa)
        row = plot_case(history, aoa, output_path, args.dpi)
        row["source_history_csv"] = str(history_path.relative_to(REPO_ROOT))
        rows.append(row)
        print(
            f"AoA {aoa}: {row['total_physical_steps']} steps, {row['total_CT']} CT, "
            f"cases={row['selected_case_ids']} -> {output_path}"
        )

    selection_path = output_dir / "selection.csv"
    with selection_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_readme(output_dir, rows)
    print(f"Selection manifest: {selection_path}")
    print(f"README: {output_dir / 'README.md'}")


if __name__ == "__main__":
    main()
