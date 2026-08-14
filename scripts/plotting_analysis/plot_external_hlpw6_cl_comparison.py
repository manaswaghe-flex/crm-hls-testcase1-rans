#!/usr/bin/env python3
"""Create external HLPW6 CL-vs-AoA comparison plots from parsed FM rows."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR, REPO_ROOT


EXTERNAL_DIR = OUTPUTS_DIR / "external_comparison"
PARSED_ROWS_CSV = EXTERNAL_DIR / "all_repo_fm_rows.csv"
FLOW360_FINEST_CSV = (
    OUTPUTS_DIR / "lift_coefficients" / "force_vs_aoa_finest_meshes_best_available_selection.csv"
)
OUT_PNG = EXTERNAL_DIR / "cl_vs_aoa_all_repo_results_colored_alpha10plus.png"
COLOR_MAP_CSV = EXTERNAL_DIR / "participant_color_mapping.csv"

CURVE_COLUMNS = ["participant", "dataset", "title", "zone", "path"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot colored external HLPW6 CL-vs-AoA curves with Flow360 highlighted."
    )
    parser.add_argument("--parsed-rows", type=Path, default=PARSED_ROWS_CSV)
    parser.add_argument("--flow360-finest", type=Path, default=FLOW360_FINEST_CSV)
    parser.add_argument("--output", type=Path, default=OUT_PNG)
    parser.add_argument("--color-map", type=Path, default=COLOR_MAP_CSV)
    return parser.parse_args()


def relative_path(path: Path | str) -> str:
    path = Path(path)
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def load_flow360_best_available(path: Path):
    import pandas as pd

    if not path.exists():
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    rows = []
    for _, row in df.iterrows():
        family_label = str(row["family_label"])
        if "/ 3f" in family_label:
            plot_label = "Flow360 Family 1 / 3f"
        elif "/ 4f" in family_label:
            plot_label = "Flow360 Family 2 / 4f"
        elif "F1_D" in family_label:
            plot_label = "Flow360 Family 3 / F1_D"
        elif "F2_D" in family_label:
            plot_label = "Flow360 Family 4 / F2_D"
        else:
            plot_label = f"Flow360 {family_label}"
        rows.append(
            {
                "plot_label": plot_label,
                "alpha": float(row["aoa_deg"]),
                "cl": float(row["CL_final"]),
            }
        )
    return pd.DataFrame(rows)


def participant_color_map(participants: list[str]) -> dict[str, str]:
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_hex

    cmap = plt.get_cmap("tab20")
    return {
        participant: to_hex(cmap(index % cmap.N)) for index, participant in enumerate(participants)
    }


def write_color_mapping(path: Path, colors: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["participant", "color_hex"])
        writer.writeheader()
        for participant, color in colors.items():
            writer.writerow({"participant": participant, "color_hex": color})


def main() -> None:
    args = parse_args()

    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    import pandas as pd

    if not args.parsed_rows.exists():
        raise FileNotFoundError(args.parsed_rows)

    rows = pd.read_csv(args.parsed_rows)
    rows_removed_alpha = int((rows["alpha"] < 10).sum())

    flow = load_flow360_best_available(args.flow360_finest)
    flow = flow[flow["alpha"] >= 10].copy()

    external = rows[~rows["is_flow360"].astype(bool)].copy()
    external = external[
        external["alpha"].notna()
        & external["cl"].notna()
        & (external["alpha"] >= 10)
        & (external["alpha"] <= 35)
        & (external["cl"] > -50)
        & (external["cl"] < 10)
    ].copy()

    participants = sorted(external["participant"].dropna().unique())
    colors = participant_color_map(participants)
    write_color_mapping(args.color_map, colors)

    fig, ax = plt.subplots(figsize=(11, 7))

    external_curves_plotted = 0
    external_nominal_curves_plotted = 0
    for key, group in external.groupby(CURVE_COLUMNS, dropna=False):
        group = group.sort_values("alpha")
        if len(group) < 2:
            continue
        participant = str(key[0])
        is_nominal = bool(group["is_nominal"].iloc[0])
        ax.plot(
            group["alpha"],
            group["cl"],
            color=colors.get(participant, "0.6"),
            linewidth=1.8 if is_nominal else 1.0,
            alpha=0.65 if is_nominal else 0.35,
            zorder=1,
        )
        external_curves_plotted += 1
        external_nominal_curves_plotted += int(is_nominal)

    flow_colors = {
        "Flow360 Family 1 / 3f": "#1f77b4",
        "Flow360 Family 2 / 4f": "#ff7f0e",
        "Flow360 Family 3 / F1_D": "#2ca02c",
        "Flow360 Family 4 / F2_D": "#d62728",
    }
    flow_curves_plotted = 0
    for label, group in flow.groupby("plot_label"):
        group = group.sort_values("alpha")
        if len(group) < 2:
            continue
        ax.plot(
            group["alpha"],
            group["cl"],
            color=flow_colors.get(label),
            marker="o",
            markersize=5.5,
            linewidth=2.8,
            alpha=1.0,
            label=label,
            zorder=5,
        )
        flow_curves_plotted += 1

    external_handle = Line2D(
        [0],
        [0],
        color="0.35",
        linewidth=1.0,
        alpha=0.35,
        label="External HLPW6 participant curves, colored by participant",
    )
    nominal_handle = Line2D(
        [0],
        [0],
        color="0.35",
        linewidth=1.8,
        alpha=0.65,
        label="External nominal zones",
    )
    flow_handles, flow_labels = ax.get_legend_handles_labels()
    ax.legend(
        [external_handle, nominal_handle, *flow_handles],
        [
            "External HLPW6 participant curves, colored by participant",
            "External nominal zones",
            *flow_labels,
        ],
        loc="best",
        fontsize=9,
        frameon=True,
    )

    ax.set_title("CL vs AoA: All HLPW6-TC1 Repository Results")
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel("CL")
    ax.set_xlim(10, 35)
    ax.set_ylim(0.8, 2.7)
    ax.grid(True, alpha=0.3)
    ax.text(
        0.02,
        0.03,
        "External curves are colored by participant; Flow360 best-available curves highlighted.",
        transform=ax.transAxes,
        fontsize=9,
        color="0.25",
    )
    fig.tight_layout()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=240)
    plt.close(fig)

    print(f"number of curves plotted: {external_curves_plotted + flow_curves_plotted}")
    print(f"external curves plotted: {external_curves_plotted}")
    print(f"external nominal curves plotted: {external_nominal_curves_plotted}")
    print(f"Flow360 curves plotted: {flow_curves_plotted}")
    print(f"number of rows removed because alpha < 10: {rows_removed_alpha}")
    print(f"output plot path: {relative_path(args.output)}")
    print(f"color mapping path: {relative_path(args.color_map)}")


if __name__ == "__main__":
    main()
