#!/usr/bin/env python3
"""Plot a clean selected-solver HLPW6 CL-vs-AoA comparison."""

from __future__ import annotations

import argparse
import re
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
OUT_PNG = EXTERNAL_DIR / "cl_vs_aoa_flow360_vs_established_solvers_selected.png"
METADATA_CSV = EXTERNAL_DIR / "selected_established_solver_curves_clean.csv"

CURVE_COLUMNS = ["participant", "dataset", "title", "zone", "path"]
REQUIRED_AOAS = {10.0, 15.0, 20.0, 25.0, 30.0, 35.0}


SOLVER_GROUPS = [
    {
        "group": "NASA FUN3D",
        "label": "NASA FUN3D nominal/fine grid",
        "participant_contains": "NASA_FUN3D",
        "max_curves": 1,
        "priority": 1,
    },
    {
        "group": "NASA LAVA",
        "label": "NASA LAVA nominal/fine grid",
        "participant_contains": "NASA_LAVA",
        "max_curves": 1,
        "priority": 2,
    },
    {
        "group": "DLR/ONERA CODA",
        "label": "DLR/ONERA CODA nominal/fine grid",
        "participant_contains": "DLRONERA_CODA",
        "max_curves": 1,
        "priority": 3,
    },
    {
        "group": "ONERA elsA",
        "label": "ONERA elsA nominal/fine grid",
        "participant_contains": "ONERA_elsA",
        "max_curves": 1,
        "priority": 4,
    },
    {
        "group": "NASA USM3D",
        "label": "NASA USM3D nominal/fine grid",
        "participant_contains": "NASA_USM3D",
        "max_curves": 1,
        "priority": 5,
        "optional": True,
    },
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a clean selected-solver HLPW6 CL-vs-AoA comparison plot."
    )
    parser.add_argument("--parsed-rows", type=Path, default=PARSED_ROWS_CSV)
    parser.add_argument("--flow360-finest", type=Path, default=FLOW360_FINEST_CSV)
    parser.add_argument("--output", type=Path, default=OUT_PNG)
    parser.add_argument("--metadata", type=Path, default=METADATA_CSV)
    parser.add_argument(
        "--exclude-optional-usm3d",
        action="store_true",
        help="Drop the optional NASA USM3D curve and keep seven total plotted curves.",
    )
    parser.add_argument(
        "--include-family2",
        action="store_true",
        help="Include Flow360 Family 2 / 4f as an additional highlighted Flow360 curve.",
    )
    return parser.parse_args()


def relative_path(path: Path | str) -> str:
    path = Path(path)
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def load_flow360_best_available(path: Path, include_family2: bool = False):
    import pandas as pd

    if not path.exists():
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    rows = []
    for _, row in df.iterrows():
        family_label = str(row["family_label"])
        if "/ 3f" in family_label:
            plot_label = "Flow360 Family 1 / 3f fixed HeldenMesh branch"
        elif "/ 4f" in family_label:
            if not include_family2:
                continue
            plot_label = "Flow360 Family 2 / 4f"
        elif "F1_D" in family_label:
            plot_label = "Flow360 Family 3 / F1_D"
        elif "F2_D" in family_label:
            plot_label = "Flow360 Family 4 / F2_D"
        else:
            continue
        rows.append(
            {
                "plot_label": plot_label,
                "alpha": float(row["aoa_deg"]),
                "cl": float(row["CL_final"]),
                "case_name": row.get("selected_case_name", ""),
                "source_csv": row.get("source_csv", ""),
            }
        )
    return pd.DataFrame(rows)


def clean_rows(rows):
    return rows[
        rows["alpha"].notna()
        & rows["cl"].notna()
        & (rows["alpha"] >= 10)
        & (rows["alpha"] <= 35)
        & (rows["cl"] > -50)
        & (rows["cl"] < 10)
    ].copy()


def metadata_tokens(text: str) -> dict[str, bool]:
    upper = text.upper()
    return {
        "nominal": "NOMINAL" in upper,
        "pointwise_equivalent": any(
            token in upper for token in ["POINTWISE", "R.1.TC1.03", "R.1.TC1.04", "F1_D", "F2_D"]
        ),
        "fine": any(token in upper for token in ["FINEST", "FINE", "MESH D", "GRID D", "LEVEL F"]),
        "d_grid": any(token in upper for token in ["MESH D", "GRID D", "LEVEL D", "HELDENMESH D"]),
    }


def level_score(text: str) -> int:
    upper = text.upper()
    score = 0
    for letter, value in {"F": 6, "E": 5, "D": 4, "C": 3, "B": 2, "A": 1}.items():
        if re.search(rf"\\bLEVEL\\s+{letter}\\b", upper):
            score = max(score, value)
        if re.search(rf"\\bGRID\\s+{letter}\\b", upper):
            score = max(score, value)
        if re.search(rf"\\bMESH\\s+{letter}\\b", upper):
            score = max(score, value)
        if re.search(rf"HELDENMESH\\s+{letter}\\b", upper):
            score = max(score, value)
    return score


def score_curve(group, key: tuple) -> tuple[int, str, list[float], str]:
    participant, dataset, title, zone, path = key
    text = " ".join(str(part) for part in key)
    tokens = metadata_tokens(text)
    alphas = sorted(set(float(a) for a in group["alpha"].round(6)))
    complete = REQUIRED_AOAS.issubset(set(alphas))
    score = 0
    score += 100 if bool(group["is_rans_dataset"].iloc[0]) else 0
    score += 75 if bool(group["is_srs_dataset"].iloc[0]) else 0
    score += 40 if tokens["nominal"] else 0
    score += 24 if tokens["pointwise_equivalent"] else 0
    score += 20 if tokens["fine"] else 0
    score += 16 if tokens["d_grid"] else 0
    score += 25 if complete else 0
    score += min(len(alphas), 6)
    score += level_score(text) * 5
    n_values = group["n"]
    max_n = n_values[n_values > 0].max() if (n_values > 0).any() else 0
    if max_n:
        score += min(int(max_n // 20_000_000), 12)

    reasons = []
    if bool(group["is_rans_dataset"].iloc[0]):
        reasons.append("RANS dataset")
    elif bool(group["is_srs_dataset"].iloc[0]):
        reasons.append("SRS dataset")
    if tokens["nominal"]:
        reasons.append("NOMINAL zone")
    if tokens["pointwise_equivalent"]:
        reasons.append("explicit Pointwise/F1/F2/R.1 metadata")
    if tokens["fine"]:
        reasons.append("fine/finest/D-grid metadata")
    if complete:
        reasons.append("complete AoA 10-35 coverage")
    if max_n:
        reasons.append(f"max N={int(max_n)}")
    reason = f"score={score}; " + "; ".join(reasons)
    notes = ""
    if "UPPER" in text.upper() or "LOWER" in text.upper():
        notes = "branch label detected in metadata"
    return score, reason, alphas, notes


def build_candidate_table(rows, exclude_optional_usm3d: bool):
    import pandas as pd

    candidates = []
    for key, group in rows.groupby(CURVE_COLUMNS, dropna=False):
        participant = str(key[0])
        matching_specs = [
            spec
            for spec in SOLVER_GROUPS
            if spec["participant_contains"].lower() in participant.lower()
        ]
        if not matching_specs:
            continue
        spec = matching_specs[0]
        if exclude_optional_usm3d and spec.get("optional"):
            continue
        if len(group) < 2:
            continue
        score, reason, alphas, notes = score_curve(group, key)
        cl35 = ""
        at35 = group[group["alpha"].round(6) == 35.0]
        if not at35.empty:
            cl35 = float(at35.iloc[0]["cl"])
        candidates.append(
            {
                "label_used_in_plot": spec["label"],
                "solver_group": spec["group"],
                "priority": spec["priority"],
                "participant": key[0],
                "dataset": key[1],
                "title": key[2],
                "zone": key[3],
                "path": key[4],
                "score": score,
                "reason_selected": reason,
                "alpha_values_available": ";".join(f"{alpha:g}" for alpha in alphas),
                "cl_at_35_if_available": cl35,
                "included_in_plot": False,
                "notes": notes,
            }
        )

    candidates_df = pd.DataFrame(candidates)
    if candidates_df.empty:
        return candidates_df

    selected_indices = []
    for spec in SOLVER_GROUPS:
        if exclude_optional_usm3d and spec.get("optional"):
            continue
        group = candidates_df[candidates_df["solver_group"] == spec["group"]]
        if group.empty:
            continue
        group = group.sort_values(
            ["score", "dataset", "zone"],
            ascending=[False, True, True],
        )
        selected_indices.extend(group.head(spec["max_curves"]).index.tolist())

    candidates_df.loc[selected_indices, "included_in_plot"] = True
    for index, row in candidates_df.iterrows():
        if row["included_in_plot"]:
            continue
        if row["solver_group"] not in set(candidates_df.loc[selected_indices, "solver_group"]):
            candidates_df.at[index, "notes"] = "skipped: solver group not in preferred list"
        else:
            candidates_df.at[index, "notes"] = (
                str(row["notes"]) + "; " if row["notes"] else ""
            ) + "skipped: lower metadata score than selected representative for solver/code"
    return candidates_df


def plot_selected(rows, flow, candidates, output: Path) -> None:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10.8, 6.6))

    external_colors = {
        "NASA FUN3D": "#6b7280",
        "NASA LAVA": "#8b5cf6",
        "DLR/ONERA CODA": "#8c564b",
        "ONERA elsA": "#17becf",
        "NASA USM3D": "#9ca3af",
    }
    external_markers = {
        "NASA FUN3D": "s",
        "NASA LAVA": "D",
        "DLR/ONERA CODA": "^",
        "ONERA elsA": "v",
        "NASA USM3D": "P",
    }
    for _, candidate in (
        candidates[candidates["included_in_plot"]].sort_values("priority").iterrows()
    ):
        group = rows[
            (rows["participant"] == candidate["participant"])
            & (rows["dataset"] == candidate["dataset"])
            & (rows["title"] == candidate["title"])
            & (rows["zone"] == candidate["zone"])
            & (rows["path"] == candidate["path"])
        ].sort_values("alpha")
        ax.plot(
            group["alpha"],
            group["cl"],
            color=external_colors.get(candidate["solver_group"], "0.45"),
            marker=external_markers.get(candidate["solver_group"], "s"),
            markersize=4.4,
            linewidth=1.65,
            alpha=0.88,
            label=candidate["label_used_in_plot"],
            zorder=2,
        )

    flow_colors = {
        "Flow360 Family 4 / F2_D": "#d62728",
        "Flow360 Family 3 / F1_D": "#2ca02c",
        "Flow360 Family 2 / 4f": "#ff7f0e",
        "Flow360 Family 1 / 3f fixed HeldenMesh branch": "#1f77b4",
    }
    flow_order = [
        "Flow360 Family 4 / F2_D",
        "Flow360 Family 3 / F1_D",
        "Flow360 Family 2 / 4f",
        "Flow360 Family 1 / 3f fixed HeldenMesh branch",
    ]
    for label in flow_order:
        group = flow[flow["plot_label"] == label].sort_values("alpha")
        if group.empty:
            continue
        ax.plot(
            group["alpha"],
            group["cl"],
            color=flow_colors[label],
            marker="o",
            markersize=5.8,
            linewidth=3.0,
            linestyle="--" if "3f" in label else "-",
            alpha=1.0,
            label=label,
            zorder=5,
        )

    ax.set_title("CL vs AoA: Flow360 vs NASA/DLR/ONERA")
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel("CL")
    ax.set_xlim(10, 35)
    ax.set_ylim(0.8, 2.7)
    ax.grid(True, alpha=0.3)
    ax.text(
        0.02,
        0.035,
        "Representative nominal/fine-grid zones\nselected from parsed FM.dat files.",
        transform=ax.transAxes,
        fontsize=9,
        color="0.25",
    )

    ax.legend(
        loc="upper left",
        fontsize=8.7,
        frameon=True,
    )
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=260)
    plt.close(fig)


def main() -> None:
    args = parse_args()

    import pandas as pd

    if not args.parsed_rows.exists():
        raise FileNotFoundError(
            f"{args.parsed_rows} is missing. Re-run the FM parser before this selected plot."
        )

    raw_rows = pd.read_csv(args.parsed_rows)
    rows = clean_rows(raw_rows[~raw_rows["is_flow360"].astype(bool)].copy())
    flow = load_flow360_best_available(args.flow360_finest, include_family2=args.include_family2)
    flow = flow[flow["alpha"].between(10, 35)].copy()

    candidates = build_candidate_table(rows, args.exclude_optional_usm3d)
    if candidates.empty:
        raise RuntimeError("No selected established solver candidates were found.")

    metadata = candidates[
        [
            "label_used_in_plot",
            "participant",
            "dataset",
            "zone",
            "path",
            "reason_selected",
            "alpha_values_available",
            "cl_at_35_if_available",
            "included_in_plot",
            "notes",
        ]
    ].copy()
    args.metadata.parent.mkdir(parents=True, exist_ok=True)
    metadata.to_csv(args.metadata, index=False)

    plot_selected(rows, flow, candidates, args.output)

    selected = candidates[candidates["included_in_plot"]].sort_values("priority")
    skipped = candidates[~candidates["included_in_plot"]].sort_values(
        ["solver_group", "score"], ascending=[True, False]
    )

    print("curves selected:")
    for _, row in selected.iterrows():
        print(
            f"  {row['label_used_in_plot']} | {row['participant']} | "
            f"{row['dataset']} | {row['zone']} | {row['reason_selected']}"
        )

    print("curves skipped and why:")
    for _, row in skipped.iterrows():
        print(f"  {row['participant']} | {row['dataset']} | {row['zone']} | {row['notes']}")

    print(f"output plot path: {relative_path(args.output)}")
    print(f"metadata CSV path: {relative_path(args.metadata)}")


if __name__ == "__main__":
    main()
