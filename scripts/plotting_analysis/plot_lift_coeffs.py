from __future__ import annotations

from pathlib import Path
import argparse
import csv
import re
import sys
from typing import Any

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
REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
FORCE_CSV_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
OUTPUT_DIR = OUTPUTS_DIR / "lift_coefficients"
OUTPUT_PATH = OUTPUT_DIR / "cl_vs_aoa_all_meshes.png"

BEST_SELECTION_PATH = OUTPUT_DIR / "cl_vs_aoa_best_available_selection.csv"
BEST_FAMILY_OUTPUT_PATHS = {
    "3": OUTPUT_DIR / "cl_vs_aoa_family3_best_available.png",
    "4": OUTPUT_DIR / "cl_vs_aoa_family4_best_available.png",
}
BEST_COMBINED_OUTPUT_PATH = OUTPUT_DIR / "cl_vs_aoa_families3_4_best_available.png"
BEST_AVAILABLE_FAMILIES = {"3", "4"}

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

EXPLICIT_BEST_AVAILABLE_PREFERENCES = {
    ("3", "F1_B", 30.0): [
        "tc1_f3_F1_B_aoa30_clf05_10k",
        "tc1_f3_F1_B_aoa30_clf05",
        "tc1_f3_F1_B_aoa30",
    ],
    ("3", "F1_B", 35.0): [
        "tc1_f3_F1_B_aoa35_clf05_15k_from10k",
        "tc1_f3_F1_B_aoa35_clf05_10k",
        "tc1_f3_F1_B_aoa35_clf05",
        "tc1_f3_F1_B_aoa35",
    ],
    ("3", "F1_D", 35.0): [
        "tc1_f3_F1_D_aoa35_20k",
        "tc1_f3_F1_D_aoa35_10k",
        "tc1_f3_F1_D_aoa35",
    ],
    ("4", "F2_B", 30.0): [
        "tc1_f4_F2_B_aoa30_clf05_10k",
        "tc1_f4_F2_B_aoa30_clf05",
        "tc1_f4_F2_B_aoa30",
    ],
    ("4", "F2_B", 35.0): [
        "tc1_f4_F2_B_aoa35_clf05_10k",
        "tc1_f4_F2_B_aoa35_clf05",
        "tc1_f4_F2_B_aoa35",
    ],
    ("4", "F2_D", 35.0): [
        "tc1_f4_F2_D_aoa35_20k",
        "tc1_f4_F2_D_aoa35_10k",
        "tc1_f4_F2_D_aoa35",
    ],
}

MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]
SELECTION_FIELDNAMES = [
    "family",
    "grid_id",
    "aoa_deg",
    "selected_case_name",
    "selected_case_id",
    "reason",
    "CL_final",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plot CL vs AoA for CRM-HLS TC1 cases.")
    parser.add_argument(
        "--best-available",
        action="store_true",
        help="Use local force CSVs to select the best available Family 3/4 case per plotted point.",
    )
    return parser.parse_args()


def format_number(value: float) -> int | float:
    return int(value) if value.is_integer() else value


def format_aoa_label(value: float) -> str:
    value = float(value)
    if value.is_integer():
        return str(int(value))
    return f"{value:g}"


def family_sort_key(family: str) -> tuple[int, str]:
    try:
        return int(family), family
    except ValueError:
        return 999, family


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

    # Preserve the legacy behavior for the default plot.
    return (
        df.groupby(["family", "grid_id", "aoa_deg"], as_index=False)
        .agg(CL=("CL", "mean"))
        .sort_values(["family", "grid_id", "aoa_deg"])
    )


def plot_all_meshes(plot_df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(14, 8))

    for family, family_group in plot_df.groupby("family"):
        family_group = family_group.sort_values(["grid_id", "aoa_deg"])
        style = FAMILY_STYLES.get(
            family,
            {
                "label": f"Family {family}",
                "linestyle": "-",
                "color": "black",
            },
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
    fig.savefig(OUTPUT_PATH, dpi=250)
    plt.close(fig)

    print(f"Wrote plot to: {OUTPUT_PATH}")


def load_registry_rows() -> list[dict[str, str]]:
    if not REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Case registry not found at {REGISTRY_PATH}")

    with REGISTRY_PATH.open("r", newline="") as f:
        rows = list(csv.DictReader(f))

    required_cols = ["case_name", "family", "grid_id", "aoa_deg", "case_id"]
    missing_cols = [col for col in required_cols if rows and col not in rows[0]]
    if missing_cols:
        raise ValueError(f"Missing required registry columns: {missing_cols}")

    return rows


def force_csv_path(case_name: str) -> Path:
    return FORCE_CSV_DIR / f"{case_name}_total_forces.csv"


def read_cl_final(case_name: str) -> float | None:
    path = force_csv_path(case_name)
    if not path.exists():
        return None

    try:
        df = pd.read_csv(path)
    except Exception as exc:
        print(f"WARNING: Could not read force CSV for {case_name}: {type(exc).__name__}: {exc}")
        return None

    if "CL" not in df.columns:
        print(f"WARNING: Force CSV for {case_name} has no CL column: {path}")
        return None

    cl_values = pd.to_numeric(df["CL"], errors="coerce").dropna()
    if cl_values.empty:
        print(f"WARNING: Force CSV for {case_name} has no finite CL values: {path}")
        return None

    return float(cl_values.iloc[-1])


def max_step_count(case_name: str) -> int:
    step_counts = [
        int(match) * 1000 for match in re.findall(r"(?<![A-Za-z0-9])(\d+)k\b", case_name)
    ]
    return max(step_counts) if step_counts else 0


def generic_case_rank(row: dict[str, Any]) -> tuple[int, int, int, str]:
    case_name = str(row["case_name"])
    step_count = max_step_count(case_name)
    has_step_count = 1 if step_count else 0
    has_cfl_limiter = 1 if "_clf" in case_name else 0
    return has_step_count, step_count, has_cfl_limiter, case_name


def select_explicit_candidate(
    candidates: list[dict[str, Any]],
    preference_names: list[str],
) -> tuple[dict[str, Any] | None, str]:
    by_name = {str(row["case_name"]): row for row in candidates}
    unavailable = []

    for index, case_name in enumerate(preference_names):
        row = by_name.get(case_name)
        if row is None:
            unavailable.append(f"{case_name} not registered")
            continue
        if row["CL_final"] is None:
            unavailable.append(f"{case_name} force data unavailable")
            continue

        if index == 0:
            return row, "explicit best-available preference"

        return row, "fallback after unavailable preferred case(s): " + "; ".join(unavailable)

    return None, "no explicit preference case had force data"


def select_generic_candidate(candidates: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, str]:
    available = [row for row in candidates if row["CL_final"] is not None]
    if not available:
        return None, "no force data available"

    selected = max(available, key=generic_case_rank)
    case_name = str(selected["case_name"])

    if max_step_count(case_name) or "_clf" in case_name:
        return selected, "generic best available longer/CFL variant"

    return selected, "baseline force data"


def select_best_available_cases() -> list[dict[str, Any]]:
    rows = load_registry_rows()
    groups: dict[tuple[str, str, float], list[dict[str, Any]]] = {}

    for row in rows:
        family = str(row.get("family", ""))
        if family not in BEST_AVAILABLE_FAMILIES:
            continue

        try:
            aoa_deg = float(row.get("aoa_deg", "nan"))
        except ValueError:
            continue

        case_name = str(row.get("case_name", ""))
        candidate = {
            "family": family,
            "grid_id": str(row.get("grid_id", "")),
            "aoa_deg": aoa_deg,
            "case_name": case_name,
            "case_id": str(row.get("case_id", "")),
            "CL_final": read_cl_final(case_name),
        }
        key = (candidate["family"], candidate["grid_id"], candidate["aoa_deg"])
        groups.setdefault(key, []).append(candidate)

    selected_rows = []
    for key in sorted(groups, key=lambda item: (family_sort_key(item[0]), item[1], item[2])):
        candidates = groups[key]
        preference_names = EXPLICIT_BEST_AVAILABLE_PREFERENCES.get(key)

        if preference_names:
            selected, reason = select_explicit_candidate(candidates, preference_names)
            if selected is None:
                selected, fallback_reason = select_generic_candidate(candidates)
                reason = f"{reason}; {fallback_reason}"
        else:
            selected, reason = select_generic_candidate(candidates)

        if selected is None:
            continue

        selected_rows.append(
            {
                "family": selected["family"],
                "grid_id": selected["grid_id"],
                "aoa_deg": format_number(float(selected["aoa_deg"])),
                "selected_case_name": selected["case_name"],
                "selected_case_id": selected["case_id"],
                "reason": reason,
                "CL_final": selected["CL_final"],
            }
        )

    if not selected_rows:
        raise ValueError(f"No best-available force data found under {FORCE_CSV_DIR}")

    return selected_rows


def write_best_available_selection(rows: list[dict[str, Any]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with BEST_SELECTION_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SELECTION_FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote selection CSV to: {BEST_SELECTION_PATH}")


def selection_rows_to_plot_df(rows: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["family"] = df["family"].astype(str)
    df["grid_id"] = df["grid_id"].astype(str)
    df["aoa_deg"] = df["aoa_deg"].astype(float)
    df["CL_final"] = df["CL_final"].astype(float)
    return df.sort_values(["family", "grid_id", "aoa_deg"])


def plot_best_available_family(plot_df: pd.DataFrame, family: str) -> None:
    family_df = plot_df[plot_df["family"] == family].copy()
    if family_df.empty:
        print(f"Skipping family {family}: no best-available force data.")
        return

    style = FAMILY_STYLES.get(
        family,
        {"label": f"Family {family}", "linestyle": "-", "color": "black"},
    )
    output_path = BEST_FAMILY_OUTPUT_PATHS[family]

    fig, ax = plt.subplots(figsize=(10, 6))

    grid_ids = sorted(family_df["grid_id"].unique())
    for marker_index, grid_id in enumerate(grid_ids):
        group = family_df[family_df["grid_id"] == grid_id].sort_values("aoa_deg")

        ax.plot(
            group["aoa_deg"],
            group["CL_final"],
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
    ax.set_title(f"CRM-HLS Test Case 1: Best Available CL vs AoA - {style['label']}")
    ax.grid(True, alpha=0.3)

    ax.legend(title="Grid", fontsize=9, title_fontsize=10, loc="best")

    fig.tight_layout()
    fig.savefig(output_path, dpi=250)
    plt.close(fig)

    print(f"Wrote plot to: {output_path}")


def plot_best_available_combined(plot_df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(12, 7))

    line_index = 0
    for family in sorted(plot_df["family"].unique(), key=family_sort_key):
        family_df = plot_df[plot_df["family"] == family]
        style = FAMILY_STYLES.get(
            family,
            {"label": f"Family {family}", "linestyle": "-", "color": "black"},
        )

        for grid_id in sorted(family_df["grid_id"].unique()):
            group = family_df[family_df["grid_id"] == grid_id].sort_values("aoa_deg")

            ax.plot(
                group["aoa_deg"],
                group["CL_final"],
                label=f"{FAMILY_NAMES.get(family, f'Family {family}')}.{grid_id}",
                color=style["color"],
                linestyle=style["linestyle"],
                marker=MARKERS[line_index % len(MARKERS)],
                linewidth=2.1,
                markersize=6.5,
                alpha=0.9,
            )
            line_index += 1

    ax.set_xlabel("Angle of Attack, AoA [deg]")
    ax.set_ylabel("Lift Coefficient, CL")
    ax.set_title("CRM-HLS Test Case 1: Best Available CL vs AoA - Families 3 and 4")
    ax.grid(True, alpha=0.3)

    ax.legend(
        title="Grid",
        fontsize=9,
        title_fontsize=10,
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        borderaxespad=0.0,
    )

    fig.tight_layout(rect=[0.0, 0.0, 0.78, 1.0])
    fig.savefig(BEST_COMBINED_OUTPUT_PATH, dpi=250)
    plt.close(fig)

    print(f"Wrote plot to: {BEST_COMBINED_OUTPUT_PATH}")


def plot_best_available() -> None:
    rows = select_best_available_cases()
    write_best_available_selection(rows)

    plot_df = selection_rows_to_plot_df(rows)

    for family in sorted(BEST_AVAILABLE_FAMILIES, key=family_sort_key):
        plot_best_available_family(plot_df, family)

    plot_best_available_combined(plot_df)

    print()
    print(f"Best-available plotted points: {len(plot_df)}")
    print(
        "Number of plotted mesh lines:",
        plot_df[["family", "grid_id"]].drop_duplicates().shape[0],
    )


def main() -> None:
    args = parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.best_available:
        plot_best_available()
        return

    plot_df = load_plot_data()
    plot_all_meshes(plot_df)

    print(f"Input mesh/AoA points after averaging duplicates: {len(plot_df)}")
    print(
        "Number of plotted mesh lines:",
        plot_df[["family", "grid_id"]].drop_duplicates().shape[0],
    )


if __name__ == "__main__":
    main()
