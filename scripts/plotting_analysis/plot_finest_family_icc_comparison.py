#!/usr/bin/env python3
"""Compare pre-ICC and post-ICC force sweeps for each finest grid family."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

import plot_finest_family_alpha_sweeps as sweep


FAMILY_STEMS = {
    "1": "family1_3f",
    "2": "family2_4f",
    "3": "family3_F1_D",
    "4": "family4_F2_D",
}

COEFFICIENTS = {
    "CL": {
        "file_token": "cl",
        "axis_label": "Lift coefficient, $C_L$",
        "symbol": "C_L",
        "summary_precision": 5,
        "delta_label_precision": 3,
    },
    "CD": {
        "file_token": "cd",
        "axis_label": "Drag coefficient, $C_D$",
        "symbol": "C_D",
        "summary_precision": 6,
        "delta_label_precision": 5,
    },
    "CMy": {
        "file_token": "cmy",
        "axis_label": "Pitching-moment coefficient, $C_{M_y}$",
        "symbol": "C_{M_y}",
        "summary_precision": 6,
        "delta_label_precision": 5,
    },
}

# F1_D/AoA35 has a valid 20k continuation but no completed ICC child. Include
# that converged non-ICC endpoint in the alpha sweep without inventing an ICC delta.
NON_ICC_FALLBACK_POINTS = {("3", 35.0)}

BASE_SELECTION_COLUMNS = [
    "family",
    "family_label",
    "grid_id",
    "node_count",
    "aoa_deg",
    "pre_icc_case_name",
    "pre_icc_source_csv",
    "pre_icc_cumulative_pseudo_step",
    "post_icc_case_name",
    "post_icc_source_csv",
    "post_icc_raw_pseudo_step",
    "post_icc_cumulative_pseudo_step",
    "post_icc_status",
    "post_icc_quality_reason",
]

SELECTION_COLUMNS = (
    BASE_SELECTION_COLUMNS
    + [
        field
        for coefficient in COEFFICIENTS
        for field in (
            f"pre_icc_{coefficient}",
            f"post_icc_{coefficient}",
            f"delta_{coefficient}",
            f"percent_change_{coefficient}",
        )
    ]
    + list(sweep.correction_metadata())
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Make finest-grid CL/CD/CMy alpha sweeps comparing the latest pre-ICC "
            "result with the deepest completed post-ICC result."
        )
    )
    parser.add_argument("--registry", type=Path, default=sweep.DEFAULT_REGISTRY)
    parser.add_argument("--force-dir", type=Path, default=sweep.DEFAULT_FORCE_DIR)
    parser.add_argument("--output-dir", type=Path, default=sweep.DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def candidate_rank(candidate: sweep.Candidate) -> tuple[float, int, float, str]:
    return (
        candidate.cumulative_final_step,
        len(candidate.chain_names),
        candidate.raw_final_step,
        candidate.case_name,
    )


def expected_icc_raw_final_step(case_name: str) -> float:
    # The icc30k children extend completed icc10k parents by another 20k.
    return 19_999.0 if "_icc30k" in case_name else 9_999.0


def select_comparisons(
    grouped: dict[tuple[str, float], list[sweep.Candidate]],
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for family, metadata in sweep.FINEST_GRIDS.items():
        for aoa in sweep.AOA_VALUES:
            candidates = grouped.get((family, aoa), [])
            pre_candidates = [
                candidate
                for candidate in candidates
                if "_icc" not in candidate.case_name and candidate.valid
            ]
            post_candidates = [
                candidate for candidate in candidates if "_icc" in candidate.case_name
            ]
            if not pre_candidates:
                raise ValueError(f"No valid pre-ICC result for family {family} at AoA {aoa:g}")
            use_non_icc_fallback = (family, aoa) in NON_ICC_FALLBACK_POINTS
            if not post_candidates and not use_non_icc_fallback:
                raise ValueError(f"No post-ICC force result for family {family} at AoA {aoa:g}")

            pre = max(pre_candidates, key=candidate_rank)
            if use_non_icc_fallback:
                post = pre
                post_status = "20k non-ICC fallback"
                quality_reason = (
                    f"selected converged non-ICC continuation {pre.case_name}; "
                    "no completed ICC result is available"
                )
                no_usable_icc = False
            else:
                completed_post_candidates = [
                    candidate
                    for candidate in post_candidates
                    if candidate.raw_final_step >= expected_icc_raw_final_step(candidate.case_name)
                ]
            if not use_non_icc_fallback and completed_post_candidates:
                post = max(completed_post_candidates, key=candidate_rank)
                expected_step = expected_icc_raw_final_step(post.case_name)
                post_status = "completed ICC result"
                ignored_partial = [
                    candidate
                    for candidate in post_candidates
                    if candidate not in completed_post_candidates
                    and candidate_rank(candidate) > candidate_rank(post)
                ]
                if ignored_partial:
                    deepest_partial = max(ignored_partial, key=candidate_rank)
                    quality_reason = (
                        f"selected completed {post.case_name} at raw pseudo step "
                        f"{post.raw_final_step:g}; ignored incomplete "
                        f"{deepest_partial.case_name} at raw pseudo step "
                        f"{deepest_partial.raw_final_step:g}"
                    )
                else:
                    quality_reason = (
                        f"latest completed Flow360 pull reached raw pseudo step "
                        f"{post.raw_final_step:g} of {expected_step:g} requested"
                    )
                no_usable_icc = False
            elif not use_non_icc_fallback:
                # Preserve the attempted case metadata in the audit CSV while
                # withholding its incomplete force value from the comparison.
                post = max(post_candidates, key=candidate_rank)
                expected_step = expected_icc_raw_final_step(post.case_name)
                post_status = "unavailable: no completed ICC result"
                quality_reason = (
                    f"incomplete {post.case_name} reached raw pseudo step "
                    f"{post.raw_final_step:g} of {expected_step:g} requested"
                )
                no_usable_icc = True

            has_icc_delta = not no_usable_icc and not use_non_icc_fallback
            record: dict[str, object] = {
                "family": family,
                "family_label": f"{metadata['family_name']} / {metadata['grid_id']}",
                "grid_id": metadata["grid_id"],
                "node_count": metadata["node_count"],
                "aoa_deg": int(aoa),
                "pre_icc_case_name": pre.case_name,
                "pre_icc_source_csv": sweep.relative(pre.source_csv),
                "pre_icc_cumulative_pseudo_step": sweep.format_number(pre.cumulative_final_step),
                "post_icc_case_name": post.case_name,
                "post_icc_source_csv": sweep.relative(post.source_csv),
                "post_icc_raw_pseudo_step": sweep.format_number(post.raw_final_step),
                "post_icc_cumulative_pseudo_step": sweep.format_number(post.cumulative_final_step),
                "post_icc_status": post_status,
                "post_icc_quality_reason": quality_reason,
            }
            for coefficient in COEFFICIENTS:
                pre_value = sweep.final_value(pre, coefficient)
                post_value = float("nan") if no_usable_icc else sweep.final_value(post, coefficient)
                delta = post_value - pre_value
                percent = 100.0 * delta / abs(pre_value)
                record[f"pre_icc_{coefficient}"] = pre_value
                record[f"post_icc_{coefficient}"] = "" if no_usable_icc else post_value
                record[f"delta_{coefficient}"] = "" if not has_icc_delta else delta
                record[f"percent_change_{coefficient}"] = "" if not has_icc_delta else percent
            record.update(sweep.correction_metadata())
            records.append(record)
    return records


def write_selection(rows: list[dict[str, object]], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "force_finest_families_pre_vs_post_icc_selection.csv"
    legacy_cl_path = output_dir / "cl_finest_families_pre_vs_post_icc_selection.csv"
    for output_path in (path, legacy_cl_path):
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=SELECTION_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    return path


def plot_family(
    rows: list[dict[str, object]],
    family: str,
    coefficient: str,
    output_dir: Path,
) -> None:
    metadata = sweep.FINEST_GRIDS[family]
    coefficient_metadata = COEFFICIENTS[coefficient]
    family_rows = sorted(
        (row for row in rows if row["family"] == family),
        key=lambda row: float(row["aoa_deg"]),
    )
    aoa = np.array([float(row["aoa_deg"]) for row in family_rows])
    pre = np.array([float(row[f"pre_icc_{coefficient}"]) for row in family_rows])
    post = np.array(
        [
            (
                float(row[f"post_icc_{coefficient}"])
                if row[f"post_icc_{coefficient}"] != ""
                else np.nan
            )
            for row in family_rows
        ]
    )
    delta = np.array(
        [
            float(row[f"delta_{coefficient}"]) if row[f"delta_{coefficient}"] != "" else np.nan
            for row in family_rows
        ]
    )
    unavailable = np.array(
        [row["post_icc_status"].startswith("unavailable") for row in family_rows]
    )
    non_icc_fallback = np.array(
        [row["post_icc_status"] == "20k non-ICC fallback" for row in family_rows]
    )

    fig = plt.figure(figsize=(10.5, 8.0), constrained_layout=True)
    grid = fig.add_gridspec(2, 1, height_ratios=(2.6, 1.0), hspace=0.08)
    ax = fig.add_subplot(grid[0])
    delta_ax = fig.add_subplot(grid[1], sharex=ax)

    ax.plot(
        aoa,
        pre,
        color="#59636e",
        linestyle="--",
        marker="s",
        markerfacecolor="white",
        markeredgewidth=1.5,
        linewidth=2.0,
        markersize=7,
        label="Pre-ICC best available",
    )
    ax.plot(
        aoa,
        post,
        color=metadata["color"],
        linestyle="-",
        marker="o",
        markerfacecolor="white",
        markeredgewidth=1.7,
        linewidth=2.3,
        markersize=7.5,
        label="Completed ICC / noted fallback",
    )
    if non_icc_fallback.any():
        ax.scatter(
            aoa[non_icc_fallback],
            post[non_icc_fallback],
            color=metadata["color"],
            edgecolor="#1f2933",
            marker="D",
            s=70,
            linewidth=1.2,
            zorder=5,
            label="20k non-ICC fallback",
        )
    if unavailable.any():
        for x_value, y_value in zip(aoa[unavailable], pre[unavailable]):
            ax.annotate(
                "ICC unavailable",
                xy=(x_value, y_value),
                xytext=(0, -34),
                textcoords="offset points",
                ha="center",
                color="#b42318",
                fontsize=9,
                arrowprops={"arrowstyle": "-|>", "color": "#b42318", "lw": 1.0},
            )

    node_count = int(metadata["node_count"])
    ax.set_title(
        f"CRM-HL Test Case 1: {metadata['family_name']} / {metadata['grid_id']}\n"
        f"Finest Grid ({node_count / 1_000_000:.1f}M nodes), Pre-ICC vs Post-ICC"
    )
    ax.set_ylabel(str(coefficient_metadata["axis_label"]))
    ax.grid(True, color="#c8cdd3", linewidth=0.8, alpha=0.65)
    ax.set_axisbelow(True)
    ax.legend(loc="best", fontsize=9)
    ax.tick_params(labelbottom=False)

    bars = delta_ax.bar(aoa, delta, width=2.7, color=metadata["color"], alpha=0.82)
    delta_ax.axhline(0.0, color="#49515a", linewidth=1.0)
    delta_ax.set_ylabel("Post - pre\n" + rf"$\Delta {coefficient_metadata['symbol']}$")
    delta_ax.set_xlabel(r"Angle of attack, $\alpha$ [deg]")
    delta_ax.set_xticks(sweep.AOA_VALUES)
    delta_ax.set_xlim(min(sweep.AOA_VALUES) - 1.0, max(sweep.AOA_VALUES) + 1.0)
    delta_ax.grid(True, axis="y", color="#c8cdd3", linewidth=0.8, alpha=0.65)
    delta_ax.set_axisbelow(True)

    finite_delta = delta[np.isfinite(delta)]
    magnitude = max(float(np.max(np.abs(finite_delta))), 1.0e-4)
    delta_ax.set_ylim(
        min(float(np.min(finite_delta)) - 0.24 * magnitude, -0.12 * magnitude),
        max(float(np.max(finite_delta)) + 0.24 * magnitude, 0.12 * magnitude),
    )
    for bar, value in zip(bars, delta):
        if not np.isfinite(value):
            continue
        offset = 0.035 * magnitude
        y = value + offset if value >= 0 else value - offset
        va = "bottom" if value >= 0 else "top"
        delta_ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            y,
            f"{value:+.{int(coefficient_metadata['delta_label_precision'])}f}",
            ha="center",
            va=va,
            fontsize=8.5,
        )
    no_delta = ~np.isfinite(delta)
    for x_value, is_fallback in zip(aoa[no_delta], non_icc_fallback[no_delta]):
        delta_ax.text(
            x_value,
            0.0,
            "N/A",
            ha="center",
            va="bottom",
            color=metadata["color"] if is_fallback else "#b42318",
            fontsize=9,
            fontweight="bold",
        )

    for axis in (ax, delta_ax):
        for spine in axis.spines.values():
            spine.set_color("#5f6770")

    stem = f"{coefficient_metadata['file_token']}_vs_aoa_{FAMILY_STEMS[family]}" "_pre_vs_post_icc"
    png = output_dir / f"{stem}.png"
    pdf = output_dir / f"{stem}.pdf"
    fig.savefig(png, dpi=300)
    fig.savefig(pdf)
    plt.close(fig)
    print(f"Wrote {sweep.relative(png)}")
    print(f"Wrote {sweep.relative(pdf)}")


def print_summary(rows: list[dict[str, object]], coefficient: str) -> None:
    precision = int(COEFFICIENTS[coefficient]["summary_precision"])
    print()
    print(f"Pre-ICC to post-ICC {coefficient} changes")
    print(
        f"{'family/grid':<22} {'AoA':>4} "
        f"{f'pre {coefficient}':>11} {f'post {coefficient}':>11} "
        f"{'delta':>11} {'change %':>10}  post status"
    )
    for row in rows:
        print(
            f"{row['family_label']:<22} {int(row['aoa_deg']):4d} "
            f"{float(row[f'pre_icc_{coefficient}']):11.{precision}f} "
            f"{display_value(row[f'post_icc_{coefficient}'], width=11, precision=precision)} "
            f"{display_value(row[f'delta_{coefficient}'], width=11, precision=precision, signed=True)} "
            f"{display_percent(row[f'percent_change_{coefficient}'])}  "
            f"{row['post_icc_status']}"
        )
    unavailable = [row for row in rows if row["post_icc_status"].startswith("unavailable")]
    fallbacks = [row for row in rows if row["post_icc_status"] == "20k non-ICC fallback"]
    print()
    print(
        f"Compared {len(rows) - len(unavailable) - len(fallbacks)} completed ICC "
        f"point(s); included {len(fallbacks)} non-ICC 20k fallback; "
        f"{len(unavailable)} point(s) remain unavailable."
    )


def display_value(
    value: object,
    width: int,
    precision: int,
    signed: bool = False,
) -> str:
    if value == "":
        return f"{'N/A':>{width}}"
    sign = "+" if signed else ""
    return f"{float(value):{sign}{width}.{precision}f}"


def display_percent(value: object) -> str:
    return f"{'N/A':>10}" if value == "" else f"{float(value):+9.3f}%"


def main() -> int:
    args = parse_args()
    registry_path = sweep.resolve(args.registry)
    force_dir = sweep.resolve(args.force_dir)
    output_dir = sweep.resolve(args.output_dir)
    registry = sweep.load_registry(registry_path)
    grouped = sweep.build_candidates(registry, force_dir, quality={})
    rows = select_comparisons(grouped)
    selection_path = write_selection(rows, output_dir)
    for coefficient in COEFFICIENTS:
        for family in sweep.FINEST_GRIDS:
            plot_family(rows, family, coefficient, output_dir)

    print(f"Wrote {sweep.relative(selection_path)}")
    for coefficient in COEFFICIENTS:
        print_summary(rows, coefficient)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
