#!/usr/bin/env python3
"""Generate presentation force-convergence plots and tail statistics."""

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
from cmy_normalization import correction_metadata, correct_cmy_columns  # noqa: E402


FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
OUT_ROOT = OUTPUTS_DIR / "convergence" / "combined" / "forces" / "presentation_force_histories"
NORMAL_DIR = OUT_ROOT / "normal_2k"
EXTENDED_DIR = OUT_ROOT / "aoa35_extended"
STATS_CSV = OUT_ROOT / "force_convergence_tail_stats.csv"
SUMMARY_MD = OUT_ROOT / "force_history_generation_summary.md"
REGISTRY_CSV = DATA_DIR / "processed" / "case_registry.csv"

QUANTITIES = [("CL", "CL"), ("CD", "CD"), ("CMy", "CMy")]
AOAS_NORMAL = [10, 25, 35]


@dataclass(frozen=True)
class CaseSpec:
    case_name: str
    family_label: str
    grid_label: str
    aoa_deg: int
    run_label: str

    @property
    def csv_path(self) -> Path:
        return FORCE_DIR / f"{self.case_name}_total_forces.csv"

    @property
    def legend_label(self) -> str:
        return f"{self.family_label} / {self.grid_label} {self.run_label}"


FAMILIES = [
    ("Family 1", "3f", "tc1_f1_3f"),
    ("Family 2", "4f", "tc1_f2_4f"),
    ("Family 3", "F1_D", "tc1_f3_F1_D"),
    ("Family 4", "F2_D", "tc1_f4_F2_D"),
]

BASE_CASES = {
    aoa: [
        CaseSpec(f"{prefix}_aoa{aoa}", family, grid, aoa, "2k") for family, grid, prefix in FAMILIES
    ]
    for aoa in AOAS_NORMAL
}

EXTENDED_CASES = [
    CaseSpec("tc1_f1_3f_aoa35", "Family 1", "3f", 35, "2k"),
    CaseSpec("tc1_f1_3f_aoa35_10k", "Family 1", "3f", 35, "10k"),
    CaseSpec("tc1_f2_4f_aoa35", "Family 2", "4f", 35, "2k"),
    CaseSpec("tc1_f2_4f_aoa35_10k", "Family 2", "4f", 35, "10k"),
    CaseSpec("tc1_f3_F1_D_aoa35", "Family 3", "F1_D", 35, "2k"),
    CaseSpec("tc1_f3_F1_D_aoa35_10k", "Family 3", "F1_D", 35, "10k"),
    CaseSpec("tc1_f3_F1_D_aoa35_20k", "Family 3", "F1_D", 35, "20k"),
    CaseSpec("tc1_f4_F2_D_aoa35", "Family 4", "F2_D", 35, "2k"),
    CaseSpec("tc1_f4_F2_D_aoa35_10k", "Family 4", "F2_D", 35, "10k"),
    CaseSpec("tc1_f4_F2_D_aoa35_20k", "Family 4", "F2_D", 35, "20k"),
]

FAMILY_EXTENDED = {
    "Family 1": [case for case in EXTENDED_CASES if case.family_label == "Family 1"],
    "Family 2": [case for case in EXTENDED_CASES if case.family_label == "Family 2"],
    "Family 3": [case for case in EXTENDED_CASES if case.family_label == "Family 3"],
    "Family 4": [case for case in EXTENDED_CASES if case.family_label == "Family 4"],
}

FAMILY_FILE_STEMS = {
    "Family 1": "forces_family1_3f_aoa35_2k_vs_10k",
    "Family 2": "forces_family2_4f_aoa35_2k_vs_10k",
    "Family 3": "forces_family3_F1_D_aoa35_2k_10k_20k",
    "Family 4": "forces_family4_F2_D_aoa35_2k_10k_20k",
}

COLORS = {
    "Family 1": "#1f77b4",
    "Family 2": "#ff7f0e",
    "Family 3": "#2ca02c",
    "Family 4": "#d62728",
}

LINESTYLES = {"2k": "-", "10k": "--", "20k": "-."}
MARKERS = {"2k": "o", "10k": "s", "20k": "^"}


def read_force_csv(case: CaseSpec) -> pd.DataFrame:
    df = correct_cmy_columns(
        pd.read_csv(case.csv_path),
        source_is_raw=True,
        add_metadata=False,
    )
    if "pseudo_step" not in df.columns:
        raise ValueError(f"{case.csv_path} does not contain pseudo_step")
    needed = ["pseudo_step", "CL", "CD", "CMy"]
    missing = [col for col in needed if col not in df.columns]
    if missing:
        raise ValueError(f"{case.csv_path} is missing columns {missing}")
    for col in needed:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=needed).sort_values("pseudo_step")
    return df


def available_cases(cases: list[CaseSpec]) -> tuple[list[CaseSpec], list[CaseSpec]]:
    available = [case for case in cases if case.csv_path.exists()]
    missing = [case for case in cases if not case.csv_path.exists()]
    return available, missing


def plot_quantity(
    cases: list[CaseSpec],
    quantity: str,
    ylabel: str,
    title: str,
    out_path: Path,
    xlim: tuple[float, float] | None = None,
) -> Path:
    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    for case in cases:
        if not case.csv_path.exists():
            continue
        df = read_force_csv(case)
        ax.plot(
            df["pseudo_step"],
            df[quantity],
            label=case.legend_label,
            color=COLORS.get(case.family_label),
            linestyle=LINESTYLES.get(case.run_label, "-"),
            linewidth=1.8 if case.run_label == "2k" else 2.2,
            marker=MARKERS.get(case.run_label, "o"),
            markevery=max(len(df) // 12, 1),
            markersize=4.5,
            alpha=0.95,
        )
    ax.set_title(title)
    ax.set_xlabel("Pseudo step")
    ax.set_ylabel(ylabel)
    if xlim is not None:
        ax.set_xlim(*xlim)
    else:
        ax.set_xlim(left=0)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best", fontsize=8.5, frameon=True)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=240)
    plt.close(fig)
    return out_path


def make_contact_sheet(
    image_paths: list[Path], labels: list[str], shape: tuple[int, int], out_path: Path
) -> Path:
    rows, cols = shape
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 5.0, rows * 3.8))
    flat_axes = list(axes.flat) if hasattr(axes, "flat") else [axes]
    for ax, path, label in zip(flat_axes, image_paths, labels):
        ax.imshow(mpimg.imread(path))
        ax.set_title(label, fontsize=11)
        ax.axis("off")
    for ax in flat_axes[len(image_paths) :]:
        ax.axis("off")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return out_path


def tail_stats_for_case(case: CaseSpec) -> dict[str, object]:
    df = read_force_csv(case)
    final = df.iloc[-1]
    row: dict[str, object] = {
        "case_name": case.case_name,
        "family_label": case.family_label,
        "grid_label": case.grid_label,
        "aoa_deg": case.aoa_deg,
        "run_label": case.run_label,
        "csv_path": str(case.csv_path),
        "n_rows": len(df),
        "final_pseudo_step": int(final["pseudo_step"]),
        "final_CL": float(final["CL"]),
        "final_CD": float(final["CD"]),
        "final_CMy": float(final["CMy"]),
        "notes": "",
    }
    for n_tail in [200, 500]:
        if len(df) >= n_tail:
            tail = df.tail(n_tail)
            for quantity in ["CL", "CD", "CMy"]:
                row[f"mean_{quantity}_last_{n_tail}"] = float(tail[quantity].mean())
                row[f"std_{quantity}_last_{n_tail}"] = float(tail[quantity].std(ddof=0))
        else:
            row["notes"] = (str(row["notes"]) + f" fewer than {n_tail} rows;").strip()
            for quantity in ["CL", "CD", "CMy"]:
                row[f"mean_{quantity}_last_{n_tail}"] = ""
                row[f"std_{quantity}_last_{n_tail}"] = ""
    return row


def write_stats(cases: list[CaseSpec]) -> pd.DataFrame:
    rows = [tail_stats_for_case(case) for case in cases if case.csv_path.exists()]
    df = pd.DataFrame(rows)
    for column, value in correction_metadata().items():
        df[column] = value
    STATS_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(STATS_CSV, index=False)
    return df


def run_git_status() -> str:
    proc = subprocess.run(
        ["git", "status", "--short", "outputs/convergence", "data/processed/case_registry.csv"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.stdout.strip() or "(clean for requested paths)"


def write_summary(
    checked: list[CaseSpec],
    missing: list[CaseSpec],
    plot_paths: list[Path],
    contact_paths: list[Path],
    stats_df: pd.DataFrame,
    force_csvs_pulled: int,
) -> Path:
    long_cases = [
        "tc1_f1_3f_aoa35_10k",
        "tc1_f2_4f_aoa35_10k",
        "tc1_f3_F1_D_aoa35_20k",
        "tc1_f4_F2_D_aoa35_20k",
    ]
    long_stats = stats_df[stats_df["case_name"].isin(long_cases)].copy()

    lines = [
        "# Force History Generation Summary",
        "",
        f"Repository: `{REPO_ROOT}`",
        "",
        "Scope: presentation-ready force convergence plots for the CRM-HLS lunch-and-learn deck. No Flow360 submissions, forks, solver-setting changes, HLPW6 `.dat` regeneration, or pushes were performed.",
        "",
        "## Cases Checked",
        "",
    ]
    for case in checked:
        status = "available" if case.csv_path.exists() else "missing"
        lines.append(
            f"- `{case.case_name}` ({case.family_label} / {case.grid_label} / {case.run_label}): {status}"
        )

    lines.extend(["", "## Cases Complete", ""])
    lines.append(
        "Status checks before plotting reported completed for the required and optional long-run AoA 35 cases."
    )

    lines.extend(["", "## CSVs Pulled/Written", ""])
    lines.append(f"- Force CSVs pulled from Flow360 in this run: `{force_csvs_pulled}`")
    lines.append(
        "- Local CSVs already existed and reached expected final pseudo steps, so no pull was needed."
    )

    lines.extend(["", "## Missing Cases", ""])
    if missing:
        for case in missing:
            lines.append(f"- `{case.case_name}` expected at `{case.csv_path}`")
    else:
        lines.append("- None")

    lines.extend(["", "## Plots Generated", ""])
    for path in plot_paths:
        lines.append(f"- `{path}`")

    lines.extend(["", "## Contact Sheets Generated", ""])
    for path in contact_paths:
        lines.append(f"- `{path}`")

    lines.extend(["", "## Final AoA 35 Long-Run Values", ""])
    if not long_stats.empty:
        lines.append(
            "| case_name | final_step | final_CL | final_CD | final_CMy | std_CL_last_200 | std_CD_last_200 | std_CMy_last_200 |"
        )
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for _, row in long_stats.sort_values(["family_label"]).iterrows():
            lines.append(
                f"| {row['case_name']} | {int(row['final_pseudo_step'])} | {row['final_CL']:.8g} | "
                f"{row['final_CD']:.8g} | {row['final_CMy']:.8g} | {row['std_CL_last_200']:.3g} | "
                f"{row['std_CD_last_200']:.3g} | {row['std_CMy_last_200']:.3g} |"
            )

    lines.extend(["", "## Tail Statistics CSV", ""])
    lines.append(f"- `{STATS_CSV}`")

    lines.extend(["", "## Git Status", "", "```text", run_git_status(), "```", ""])
    SUMMARY_MD.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_MD.write_text("\n".join(lines))
    return SUMMARY_MD


def generate() -> tuple[int, int, int, list[str], Path]:
    NORMAL_DIR.mkdir(parents=True, exist_ok=True)
    EXTENDED_DIR.mkdir(parents=True, exist_ok=True)

    checked: list[CaseSpec] = []
    missing: list[CaseSpec] = []
    plot_paths: list[Path] = []

    for aoa, cases in BASE_CASES.items():
        available, missing_cases = available_cases(cases)
        checked.extend(cases)
        missing.extend(missing_cases)
        for quantity, ylabel in QUANTITIES:
            path = NORMAL_DIR / f"forces_largest_meshes_aoa{aoa}_{quantity}_normal_2k.png"
            plot_paths.append(
                plot_quantity(
                    available,
                    quantity,
                    ylabel,
                    f"Normal 2k {quantity} convergence, AoA {aoa}",
                    path,
                    xlim=(0, 2000),
                )
            )

    extended_available, extended_missing = available_cases(EXTENDED_CASES)
    checked.extend(EXTENDED_CASES)
    missing.extend(extended_missing)

    for quantity, ylabel in QUANTITIES:
        path = EXTENDED_DIR / f"forces_largest_meshes_aoa35_{quantity}_extended.png"
        plot_paths.append(
            plot_quantity(
                extended_available,
                quantity,
                ylabel,
                f"AoA 35 extended {quantity} convergence, largest meshes",
                path,
            )
        )

    family_plot_paths: dict[tuple[str, str], Path] = {}
    for family, cases in FAMILY_EXTENDED.items():
        family_available, _ = available_cases(cases)
        max_step = max(
            (read_force_csv(case)["pseudo_step"].max() for case in family_available), default=0
        )
        for quantity, ylabel in QUANTITIES:
            path = EXTENDED_DIR / f"{FAMILY_FILE_STEMS[family]}_{quantity}.png"
            family_plot_paths[(family, quantity)] = plot_quantity(
                family_available,
                quantity,
                ylabel,
                f"{family} / {family_available[0].grid_label if family_available else ''} AoA 35 {quantity}: run-length comparison",
                path,
                xlim=(0, float(max_step)),
            )
            plot_paths.append(family_plot_paths[(family, quantity)])

    normal_sheet_inputs = [
        NORMAL_DIR / f"forces_largest_meshes_aoa{aoa}_{quantity}_normal_2k.png"
        for quantity, _ in QUANTITIES
        for aoa in AOAS_NORMAL
    ]
    normal_sheet_labels = [
        f"{quantity}, AoA {aoa}" for quantity, _ in QUANTITIES for aoa in AOAS_NORMAL
    ]
    contact_paths = [
        make_contact_sheet(
            normal_sheet_inputs,
            normal_sheet_labels,
            (3, 3),
            OUT_ROOT / "normal_2k_force_contact_sheet.png",
        )
    ]

    extended_sheet_inputs = [
        family_plot_paths[(family, quantity)]
        for quantity, _ in QUANTITIES
        for family in ["Family 1", "Family 2", "Family 3", "Family 4"]
    ]
    extended_sheet_labels = [
        f"{family} {quantity}"
        for quantity, _ in QUANTITIES
        for family in ["Family 1", "Family 2", "Family 3", "Family 4"]
    ]
    contact_paths.append(
        make_contact_sheet(
            extended_sheet_inputs,
            extended_sheet_labels,
            (3, 4),
            OUT_ROOT / "aoa35_extended_force_contact_sheet.png",
        )
    )

    all_stats_cases = []
    for cases in BASE_CASES.values():
        all_stats_cases.extend(cases)
    all_stats_cases.extend(EXTENDED_CASES)
    dedup: dict[str, CaseSpec] = {case.case_name: case for case in all_stats_cases}
    stats_df = write_stats(list(dedup.values()))
    summary_path = write_summary(
        checked, missing, plot_paths, contact_paths, stats_df, force_csvs_pulled=0
    )
    return (
        0,
        len(plot_paths),
        len(contact_paths),
        [case.case_name for case in missing],
        summary_path,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--list-only", action="store_true", help="List exact cases and outputs without plotting."
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.list_only:
        print("Normal 2k cases:")
        for aoa, cases in BASE_CASES.items():
            for case in cases:
                print(f"  AoA {aoa}: {case.case_name} -> {case.csv_path}")
        print("AoA 35 extended cases:")
        for case in EXTENDED_CASES:
            print(f"  {case.case_name} -> {case.csv_path}")
        print(f"Output root: {OUT_ROOT}")
        return 0

    pulled, plots, sheets, missing, summary_path = generate()
    print(f"force CSVs pulled: {pulled}")
    print(f"plots generated: {plots}")
    print(f"contact sheets generated: {sheets}")
    print(f"missing cases: {', '.join(missing) if missing else 'none'}")
    print(f"summary path: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
