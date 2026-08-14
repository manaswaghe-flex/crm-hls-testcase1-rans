from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")


import matplotlib.pyplot as plt
import pandas as pd


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT

ROOT = REPO_ROOT
INPUT_PATH = DATA_DIR / "processed" / "lift_coefficients.csv"
OUTPUT_DIR = OUTPUTS_DIR / "lift_coefficients"

ALL_MESHES_OUTPUT_PATH = OUTPUT_DIR / "cl_vs_aoa_all_meshes.png"

FAMILY_NAMES = {
    "1": "R.1.TC1.01",
    "2": "R.2.TC1.02",
    "3": "R.1.TC1.03",
    "4": "R.1.TC1.04",
}

FAMILY_STYLES = {
    "1": {"label": FAMILY_NAMES["1"], "linestyle": "-", "color": "#1f77b4"},
    "2": {"label": FAMILY_NAMES["2"], "linestyle": "--", "color": "#ff7f0e"},
    "3": {"label": FAMILY_NAMES["3"], "linestyle": "-.", "color": "#2ca02c"},
    "4": {"label": FAMILY_NAMES["4"], "linestyle": ":", "color": "#d62728"},
}


MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]


def load_plot_data() -> pd.DataFrame:
    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Missing input file: {INPUT_PATH}\n"
            "Run: python scripts/plotting_analysis/collect_lift_coeffs.py"
        )

    df = pd.read_csv(INPUT_PATH)

    required_cols = ["family", "grid_id", "aoa_deg", "CL"]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    df = df.dropna(subset=["CL"])

    df["family"] = df["family"].astype(str)
    df["grid_id"] = df["grid_id"].astype(str)
    df["aoa_deg"] = df["aoa_deg"].astype(float)
    df["CL"] = df["CL"].astype(float)

    # Average duplicate rows for the same mesh/AoA.
    return (
        df.groupby(["family", "grid_id", "aoa_deg"], as_index=False)
        .agg(CL=("CL", "mean"))
        .sort_values(["family", "grid_id", "aoa_deg"])
    )


def plot_all_meshes(plot_df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(14, 8))

    for family, family_group in plot_df.groupby("family"):
        style = FAMILY_STYLES.get(
            family,
            {"label": f"Family {family}", "linestyle": "-", "color": "black"},
        )

        grid_ids = sorted(family_group["grid_id"].unique())

        for marker_index, grid_id in enumerate(grid_ids):
            group = family_group[family_group["grid_id"] == grid_id].sort_values("aoa_deg")

            ax.plot(
                group["aoa_deg"],
                group["CL"],
                label=f"{FAMILY_NAMES.get(family, f'Family {family}')}.{grid_id}",
                color=style["color"],
                linestyle=style["linestyle"],
                marker=MARKERS[marker_index % len(MARKERS)],
                linewidth=2.0,
                markersize=6,
                alpha=0.9,
            )

    ax.set_xlabel("Angle of Attack, AoA [deg]")
    ax.set_ylabel("Lift Coefficient, CL")
    ax.set_title("CRM-HLS Test Case 1: CL vs AoA for All Meshes")
    ax.grid(True, alpha=0.25)

    ax.legend(
        title="Mesh",
        fontsize=8,
        title_fontsize=9,
        ncol=2,
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        borderaxespad=0.0,
    )

    fig.tight_layout(rect=[0.0, 0.0, 0.78, 1.0])
    fig.savefig(ALL_MESHES_OUTPUT_PATH, dpi=250)
    plt.close(fig)

    print(f"Wrote plot to: {ALL_MESHES_OUTPUT_PATH}")


def plot_one_family(plot_df: pd.DataFrame, family: str) -> None:
    family_df = plot_df[plot_df["family"] == family].copy()

    if family_df.empty:
        print(f"Skipping family {family}: no data.")
        return

    style = FAMILY_STYLES.get(
        family,
        {"label": f"Family {family}", "linestyle": "-", "color": "black"},
    )

    output_path = OUTPUT_DIR / f"cl_vs_aoa_family{family}.png"

    fig, ax = plt.subplots(figsize=(10, 6))

    grid_ids = sorted(family_df["grid_id"].unique())

    for marker_index, grid_id in enumerate(grid_ids):
        group = family_df[family_df["grid_id"] == grid_id].sort_values("aoa_deg")

        ax.plot(
            group["aoa_deg"],
            group["CL"],
            label=f"{FAMILY_NAMES.get(family, f'Family {family}')}.{grid_id}",
            color=style["color"],
            linestyle="-",
            marker=MARKERS[marker_index % len(MARKERS)],
            linewidth=2.2,
            markersize=7,
            alpha=0.9,
        )

    ax.set_xlabel("Angle of Attack, AoA [deg]")
    ax.set_ylabel("Lift Coefficient, CL")
    ax.set_title(f"CRM-HLS Test Case 1: CL vs AoA — {style['label']}")
    ax.grid(True, alpha=0.3)

    ax.legend(
        title="Grid",
        fontsize=9,
        title_fontsize=10,
        loc="best",
    )

    fig.tight_layout()
    fig.savefig(output_path, dpi=250)
    plt.close(fig)

    print(f"Wrote plot to: {output_path}")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    plot_df = load_plot_data()

    plot_all_meshes(plot_df)

    for family in sorted(plot_df["family"].unique()):
        plot_one_family(plot_df, family)

    print()
    print(f"Plotted mesh/AoA points after averaging duplicates: {len(plot_df)}")
    print(
        "Number of mesh lines:",
        plot_df[["family", "grid_id"]].drop_duplicates().shape[0],
    )


if __name__ == "__main__":
    main()
