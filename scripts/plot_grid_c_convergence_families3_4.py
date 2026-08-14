from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Iterable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT
from cmy_normalization import correction_metadata, correct_cmy_columns


ROOT = REPO_ROOT
REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
RESIDUAL_DIR = OUTPUTS_DIR / "convergence" / "csv" / "residuals"
OUTPUT_ROOT = OUTPUTS_DIR / "convergence" / "grid_c" / "families3_4"

AOAS = [10, 15, 20, 25, 30, 35]
RESIDUAL_COLUMNS = ["0_cont", "1_momx", "2_momy", "3_momz", "4_energ", "5_nuHat"]
FORCE_COLUMNS = ["CL", "CD", "CMy"]

FAMILIES = {
    "3": {
        "family": "3",
        "grid_id": "F1_C",
        "label": "family3_F1_C",
        "case_prefix": "tc1_f3_F1_C",
        "title": "Family 3 Grid C (F1_C)",
        "color": "#238b45",
    },
    "4": {
        "family": "4",
        "grid_id": "F2_C",
        "label": "family4_F2_C",
        "case_prefix": "tc1_f4_F2_C",
        "title": "Family 4 Grid C (F2_C)",
        "color": "#cb181d",
    },
}


@dataclass
class SelectedCase:
    family: str
    grid_id: str
    family_label: str
    aoa_deg: int
    case_name: str
    case_id: str
    reason: str
    force_csv: Path
    residual_csv: Path
    force_df: pd.DataFrame | None = None
    residual_df: pd.DataFrame | None = None
    force_status: str = "missing"
    residual_status: str = "missing"
    fallback_used: bool = False
    warning: str = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot Grid C convergence histories for HLPW6 TC1 Families 3 and 4."
    )
    parser.add_argument(
        "--family", action="append", choices=sorted(FAMILIES), help="Family to plot."
    )
    parser.add_argument("--aoa", action="append", type=int, help="AoA to plot.")
    parser.add_argument(
        "--download-missing",
        action="store_true",
        help="Download missing force/residual CSVs from Flow360 using case_registry.csv.",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Overwrite existing plots and CSVs."
    )
    parser.add_argument(
        "--list-only", action="store_true", help="Print selected cases without writing plots."
    )
    return parser.parse_args()


def format_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def safe_float(value: object) -> float | None:
    try:
        if pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def find_column(df: pd.DataFrame, name: str) -> str | None:
    lower = {str(col).lower(): str(col) for col in df.columns}
    return lower.get(name.lower())


def iteration_column(df: pd.DataFrame) -> str | None:
    for name in ["pseudo_step", "pseudoStep", "iteration", "iter", "step", "physical_step"]:
        column = find_column(df, name)
        if column:
            return column
    return None


def numeric_series(df: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(df[column], errors="coerce")


def final_pseudo_step_from_df(df: pd.DataFrame | None) -> int | None:
    if df is None or df.empty:
        return None
    step_col = iteration_column(df)
    if not step_col:
        return None
    steps = pd.to_numeric(df[step_col], errors="coerce").dropna()
    if steps.empty:
        return None
    return int(steps.iloc[-1])


def final_pseudo_step_from_csv(path: Path) -> int | None:
    if not path.exists():
        return None
    try:
        return final_pseudo_step_from_df(pd.read_csv(path).dropna(how="all"))
    except Exception:
        return None


def is_valid_10k_case(case_name: str, force_csv: Path, residual_csv: Path) -> tuple[bool, str]:
    if "_10k" not in case_name:
        return True, ""
    force_step = final_pseudo_step_from_csv(force_csv)
    residual_step = final_pseudo_step_from_csv(residual_csv)
    problems = []
    if force_step is None:
        problems.append("10k force CSV missing/unreadable")
    elif force_step < 9999:
        problems.append(f"10k force final pseudo_step {force_step} < 9999")
    if residual_step is None:
        problems.append("10k residual CSV missing/unreadable")
    elif residual_step < 9999:
        problems.append(f"10k residual final pseudo_step {residual_step} < 9999")
    return not problems, "; ".join(problems)


def plot_label(case: SelectedCase) -> str:
    label = f"AoA {case.aoa_deg}"
    if "_10k" in case.case_name:
        label += " (10k)"
    return label


def read_registry() -> dict[str, str]:
    if not REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Missing case registry: {REGISTRY_PATH}")
    registry = pd.read_csv(REGISTRY_PATH)
    if "case_name" not in registry.columns or "case_id" not in registry.columns:
        raise ValueError(f"{REGISTRY_PATH} must contain case_name and case_id columns")
    return {
        str(row.case_name): str(row.case_id)
        for row in registry[["case_name", "case_id"]].itertuples(index=False)
        if pd.notna(row.case_name) and pd.notna(row.case_id)
    }


def candidate_case_names(family: str, aoa: int) -> list[tuple[str, str]]:
    spec = FAMILIES[family]
    if family == "3" and aoa == 25:
        return [
            ("tc1_f3_F1_C_aoa25_clf05_10k", "preferred CFL=0.5 10k continuation"),
            ("tc1_f3_F1_C_aoa25", "fallback original"),
        ]
    if family == "3" and aoa == 30:
        return [
            ("tc1_f3_F1_C_aoa30_clf05_10k", "preferred CFL=0.5 10k continuation"),
            ("tc1_f3_F1_C_aoa30", "fallback original"),
        ]
    if family == "3" and aoa == 35:
        return [
            ("tc1_f3_F1_C_aoa35_10k", "preferred 10k continuation"),
            ("tc1_f3_F1_C_aoa35", "fallback original"),
        ]
    if family == "4" and aoa == 25:
        return [
            ("tc1_f4_F2_C_aoa25_clf05_10k", "preferred CFL=0.5 10k continuation"),
            ("tc1_f4_F2_C_aoa25", "fallback original"),
        ]
    if family == "4" and aoa == 30:
        return [
            ("tc1_f4_F2_C_aoa30_clf05_10k", "preferred CFL=0.5 10k continuation"),
            ("tc1_f4_F2_C_aoa30", "fallback original"),
        ]
    if family == "4" and aoa == 35:
        return [
            ("tc1_f4_F2_C_aoa35_10k", "preferred 10k continuation"),
            ("tc1_f4_F2_C_aoa35", "fallback original"),
        ]
    return [(f"{spec['case_prefix']}_aoa{aoa}", "standard original")]


def select_cases(
    families: Iterable[str], aoas: Iterable[int], registry: dict[str, str]
) -> list[SelectedCase]:
    selected: list[SelectedCase] = []
    for family in families:
        spec = FAMILIES[family]
        for aoa in aoas:
            chosen: SelectedCase | None = None
            missing_registry: list[str] = []
            for case_name, reason in candidate_case_names(family, aoa):
                case_id = registry.get(case_name, "")
                if not case_id:
                    missing_registry.append(case_name)
                    continue
                force_csv = FORCE_DIR / f"{case_name}_total_forces.csv"
                residual_csv = RESIDUAL_DIR / f"{case_name}_nonlinear_residuals.csv"
                valid, warning = is_valid_10k_case(case_name, force_csv, residual_csv)
                if not valid:
                    print(
                        f"WARNING: not selecting {case_name} for family {family} AoA {aoa}: {warning}; "
                        "falling back if possible."
                    )
                    missing_registry.append(f"{case_name} ({warning})")
                    continue
                chosen = SelectedCase(
                    family=family,
                    grid_id=str(spec["grid_id"]),
                    family_label=str(spec["label"]),
                    aoa_deg=aoa,
                    case_name=case_name,
                    case_id=case_id,
                    reason=reason,
                    force_csv=force_csv,
                    residual_csv=residual_csv,
                    fallback_used="fallback" in reason,
                    warning="; ".join(missing_registry),
                )
                break
            if chosen is None:
                fallback_name = candidate_case_names(family, aoa)[0][0]
                chosen = SelectedCase(
                    family=family,
                    grid_id=str(spec["grid_id"]),
                    family_label=str(spec["label"]),
                    aoa_deg=aoa,
                    case_name=fallback_name,
                    case_id="",
                    reason=f"missing registry entries: {';'.join(missing_registry)}",
                    force_csv=FORCE_DIR / f"{fallback_name}_total_forces.csv",
                    residual_csv=RESIDUAL_DIR / f"{fallback_name}_nonlinear_residuals.csv",
                    fallback_used=True,
                    warning=f"missing registry entries or invalid 10k files: {';'.join(missing_registry)}",
                )
            selected.append(chosen)
    return selected


def read_csv_if_present(path: Path, *, is_force_history: bool = False) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if is_force_history:
        df = correct_cmy_columns(df, source_is_raw=True, add_metadata=False)
    return df.dropna(how="all")


def fetch_flow360_dataframe(
    case_id: str, accessor_name: str, case_name: str
) -> pd.DataFrame | None:
    try:
        import flow360 as fl
    except Exception as exc:
        print(f"WARNING: could not import flow360; run inside the Flow360 environment: {exc}")
        return None

    try:
        case = fl.Case.from_cloud(case_id)
        accessor = getattr(case.results, accessor_name)
        df = accessor.as_dataframe()
    except Exception as exc:
        print(f"WARNING: could not download {accessor_name} for {case_name} ({case_id}): {exc}")
        return None

    if df is None:
        print(f"WARNING: Flow360 returned no {accessor_name} dataframe for {case_name}")
        return None
    return df


def ensure_histories(
    selected: list[SelectedCase],
    download_missing: bool,
) -> tuple[int, int, int, int, int]:
    force_found = 0
    force_downloaded = 0
    residual_found = 0
    residual_downloaded = 0
    missing = 0

    FORCE_DIR.mkdir(parents=True, exist_ok=True)
    RESIDUAL_DIR.mkdir(parents=True, exist_ok=True)

    for case in selected:
        case.force_df = read_csv_if_present(case.force_csv, is_force_history=True)
        if case.force_df is not None:
            case.force_status = "found"
            force_found += 1
        elif download_missing and case.case_id:
            df = fetch_flow360_dataframe(case.case_id, "total_forces", case.case_name)
            if df is not None:
                case.force_csv.parent.mkdir(parents=True, exist_ok=True)
                df.to_csv(case.force_csv, index=False)
                case.force_df = correct_cmy_columns(
                    df,
                    source_is_raw=True,
                    add_metadata=False,
                ).dropna(how="all")
                case.force_status = "downloaded"
                force_downloaded += 1
            else:
                missing += 1
        else:
            missing += 1

        case.residual_df = read_csv_if_present(case.residual_csv)
        if case.residual_df is not None:
            case.residual_status = "found"
            residual_found += 1
        elif download_missing and case.case_id:
            df = fetch_flow360_dataframe(case.case_id, "nonlinear_residuals", case.case_name)
            if df is not None:
                case.residual_csv.parent.mkdir(parents=True, exist_ok=True)
                df.to_csv(case.residual_csv, index=False)
                case.residual_df = df.dropna(how="all")
                case.residual_status = "downloaded"
                residual_downloaded += 1
            else:
                missing += 1
        else:
            missing += 1

    return force_found, force_downloaded, residual_found, residual_downloaded, missing


def final_values(case: SelectedCase) -> tuple[int | None, float | None, float | None, float | None]:
    if case.force_df is None or case.force_df.empty:
        return None, None, None, None
    df = case.force_df.dropna(how="all")
    last = df.iloc[-1]
    step_col = iteration_column(df)
    step = safe_float(last[step_col]) if step_col else None
    return (
        int(step) if step is not None else None,
        safe_float(last.get(find_column(df, "CL") or "CL")),
        safe_float(last.get(find_column(df, "CD") or "CD")),
        safe_float(last.get(find_column(df, "CMy") or "CMy")),
    )


def family_dir(case: SelectedCase) -> Path:
    return OUTPUT_ROOT / case.family_label


def maybe_savefig(fig: plt.Figure, path: Path, overwrite: bool) -> tuple[str, str]:
    if path.exists() and not overwrite:
        plt.close(fig)
        return "skipped", "exists; use --overwrite to replace"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)
    return "written", ""


def plot_combined_force_field(
    cases: list[SelectedCase],
    field: str,
    overwrite: bool,
) -> tuple[Path, str, str]:
    first = cases[0]
    spec = FAMILIES[first.family]
    path = family_dir(first) / "combined" / f"{first.family_label}_all_aoa_{field}_convergence.png"
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    colors = plt.cm.viridis([i / max(len(cases) - 1, 1) for i in range(len(cases))])

    plotted = 0
    for color, case in zip(colors, sorted(cases, key=lambda item: item.aoa_deg)):
        if case.force_df is None or case.force_df.empty:
            continue
        step_col = iteration_column(case.force_df)
        field_col = find_column(case.force_df, field)
        if not step_col or not field_col:
            continue
        ax.plot(
            numeric_series(case.force_df, step_col),
            numeric_series(case.force_df, field_col),
            label=plot_label(case),
            color=color,
        )
        plotted += 1

    ax.set_title(f"{spec['title']} {field} Convergence")
    ax.set_xlabel("Pseudo step")
    ax.set_ylabel(field)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    status, message = maybe_savefig(fig, path, overwrite)
    if plotted == 0 and status == "written":
        message = "warning: no force histories plotted"
    return path, status, message


def plot_combined_cl_cd(cases: list[SelectedCase], overwrite: bool) -> tuple[Path, str, str]:
    first = cases[0]
    spec = FAMILIES[first.family]
    path = family_dir(first) / "combined" / f"{first.family_label}_all_aoa_CL_CD_convergence.png"
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    colors = plt.cm.viridis([i / max(len(cases) - 1, 1) for i in range(len(cases))])

    plotted = 0
    for color, case in zip(colors, sorted(cases, key=lambda item: item.aoa_deg)):
        if case.force_df is None or case.force_df.empty:
            continue
        step_col = iteration_column(case.force_df)
        cl_col = find_column(case.force_df, "CL")
        cd_col = find_column(case.force_df, "CD")
        if not step_col or not cl_col or not cd_col:
            continue
        x = numeric_series(case.force_df, step_col)
        label = plot_label(case)
        ax.plot(x, numeric_series(case.force_df, cl_col), label=f"{label} CL", color=color, lw=1.6)
        ax.plot(
            x,
            numeric_series(case.force_df, cd_col),
            label=f"{label} CD",
            color=color,
            lw=1.2,
            ls="--",
        )
        plotted += 2

    ax.set_title(f"{spec['title']} CL/CD Convergence")
    ax.set_xlabel("Pseudo step")
    ax.set_ylabel("Coefficient value")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best", fontsize=8, ncol=2)
    fig.tight_layout()
    status, message = maybe_savefig(fig, path, overwrite)
    if plotted == 0 and status == "written":
        message = "warning: no force histories plotted"
    return path, status, message


def plot_combined_residual_field(
    cases: list[SelectedCase],
    field: str,
    filename_suffix: str,
    title_suffix: str,
    overwrite: bool,
) -> tuple[Path, str, str]:
    first = cases[0]
    spec = FAMILIES[first.family]
    path = (
        family_dir(first)
        / "combined"
        / f"{first.family_label}_all_aoa_residual_{filename_suffix}_convergence.png"
    )
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    colors = plt.cm.plasma([i / max(len(cases) - 1, 1) for i in range(len(cases))])

    plotted = 0
    for color, case in zip(colors, sorted(cases, key=lambda item: item.aoa_deg)):
        if case.residual_df is None or case.residual_df.empty:
            continue
        step_col = iteration_column(case.residual_df)
        residual_col = find_column(case.residual_df, field)
        if not step_col or not residual_col:
            continue
        ax.semilogy(
            numeric_series(case.residual_df, step_col),
            numeric_series(case.residual_df, residual_col),
            label=plot_label(case),
            color=color,
            lw=1.8,
        )
        plotted += 1

    ax.set_title(f"{spec['title']} {title_suffix} Residual Convergence")
    ax.set_xlabel("Pseudo step")
    ax.set_ylabel("Nonlinear residual")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    status, message = maybe_savefig(fig, path, overwrite)
    if plotted == 0 and status == "written":
        message = f"warning: no {field} residual histories plotted"
    return path, status, message


def plot_combined_residual_all(cases: list[SelectedCase], overwrite: bool) -> tuple[Path, str, str]:
    first = cases[0]
    spec = FAMILIES[first.family]
    path = family_dir(first) / "combined" / f"{first.family_label}_all_aoa_residual_convergence.png"
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    colors = plt.cm.plasma([i / max(len(cases) - 1, 1) for i in range(len(cases))])

    plotted = 0
    for color, case in zip(colors, sorted(cases, key=lambda item: item.aoa_deg)):
        if case.residual_df is None or case.residual_df.empty:
            continue
        step_col = iteration_column(case.residual_df)
        cont_col = find_column(case.residual_df, "0_cont")
        nuhat_col = find_column(case.residual_df, "5_nuHat")
        if not step_col:
            continue
        x = numeric_series(case.residual_df, step_col)
        label = plot_label(case)
        if cont_col:
            ax.semilogy(
                x,
                numeric_series(case.residual_df, cont_col),
                label=f"{label} 0_cont",
                color=color,
                lw=1.8,
            )
            plotted += 1
        if nuhat_col:
            ax.semilogy(
                x,
                numeric_series(case.residual_df, nuhat_col),
                label=f"{label} 5_nuHat",
                color=color,
                lw=1.0,
                ls="--",
                alpha=0.55,
            )
            plotted += 1

    ax.set_title(f"{spec['title']} Residual Convergence")
    ax.set_xlabel("Pseudo step")
    ax.set_ylabel("Nonlinear residual")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(loc="best", fontsize=8, ncol=2)
    fig.tight_layout()
    status, message = maybe_savefig(fig, path, overwrite)
    if plotted == 0 and status == "written":
        message = "warning: no residual histories plotted"
    return path, status, message


def plot_individual_force_field(
    case: SelectedCase, field: str, overwrite: bool
) -> tuple[Path, str, str]:
    path = family_dir(case) / "individual" / f"{case.case_name}_{field}_convergence.png"
    if case.force_df is None or case.force_df.empty:
        return path, "missing", "missing force CSV"
    step_col = iteration_column(case.force_df)
    if not step_col:
        return path, "skipped", "missing pseudo_step/iteration column"

    field_col = find_column(case.force_df, field)
    if not field_col:
        return path, "skipped", f"missing {field} column"

    fig, ax = plt.subplots(figsize=(10, 5.8))
    final_step, final_cl, final_cd, final_cmy = final_values(case)
    ax.plot(
        numeric_series(case.force_df, step_col), numeric_series(case.force_df, field_col), lw=1.5
    )
    ax.set_title(f"{case.family_label} AoA {case.aoa_deg} {field}: {case.case_name}")
    ax.set_xlabel("Pseudo step")
    ax.set_ylabel(field)
    ax.grid(True, alpha=0.3)
    if final_cl is not None and final_cd is not None and final_cmy is not None:
        text = (
            f"final step: {final_step if final_step is not None else 'n/a'}\n"
            f"CL={final_cl:.8f}\nCD={final_cd:.8f}\nCMy={final_cmy:.8f}"
        )
        ax.text(0.985, 0.95, text, transform=ax.transAxes, ha="right", va="top", fontsize=9)
    fig.tight_layout()
    status, message = maybe_savefig(fig, path, overwrite)
    return path, status, message


def plot_individual_force(case: SelectedCase, overwrite: bool) -> tuple[Path, str, str]:
    path = family_dir(case) / "individual" / f"{case.case_name}_force_convergence_CL_CD_CMy.png"
    if case.force_df is None or case.force_df.empty:
        return path, "missing", "missing force CSV"
    step_col = iteration_column(case.force_df)
    if not step_col:
        return path, "skipped", "missing pseudo_step/iteration column"

    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    final_step, final_cl, final_cd, final_cmy = final_values(case)
    colors = ["#1f77b4", "#d62728", "#2ca02c"]
    missing_cols: list[str] = []
    for ax, field, color in zip(axes, FORCE_COLUMNS, colors):
        col = find_column(case.force_df, field)
        if not col:
            missing_cols.append(field)
            ax.text(0.5, 0.5, f"missing {field}", transform=ax.transAxes, ha="center", va="center")
        else:
            ax.plot(
                numeric_series(case.force_df, step_col),
                numeric_series(case.force_df, col),
                color=color,
                lw=1.4,
            )
        ax.set_ylabel(field)
        ax.grid(True, alpha=0.3)

    axes[-1].set_xlabel("Pseudo step")
    fig.suptitle(f"{case.family_label} AoA {case.aoa_deg}: {case.case_name}", y=0.995)
    if final_cl is not None and final_cd is not None and final_cmy is not None:
        text = (
            f"final step: {final_step if final_step is not None else 'n/a'}\n"
            f"CL={final_cl:.8f}\nCD={final_cd:.8f}\nCMy={final_cmy:.8f}"
        )
        axes[0].text(
            0.985, 0.95, text, transform=axes[0].transAxes, ha="right", va="top", fontsize=9
        )
    fig.tight_layout()
    status, message = maybe_savefig(fig, path, overwrite)
    if missing_cols:
        message = f"missing columns: {';'.join(missing_cols)}"
    return path, status, message


def plot_individual_residual(case: SelectedCase, overwrite: bool) -> tuple[Path, str, str]:
    path = family_dir(case) / "individual" / f"{case.case_name}_residual_convergence.png"
    if case.residual_df is None or case.residual_df.empty:
        return path, "missing", "missing residual CSV"
    step_col = iteration_column(case.residual_df)
    if not step_col:
        return path, "skipped", "missing pseudo_step/iteration column"

    fig, ax = plt.subplots(figsize=(10, 6.3))
    missing_cols: list[str] = []
    for field in RESIDUAL_COLUMNS:
        col = find_column(case.residual_df, field)
        if not col:
            missing_cols.append(field)
            continue
        ax.semilogy(
            numeric_series(case.residual_df, step_col),
            numeric_series(case.residual_df, col),
            label=field,
            lw=1.3,
        )

    ax.set_title(f"{case.family_label} AoA {case.aoa_deg} Residuals: {case.case_name}")
    ax.set_xlabel("Pseudo step")
    ax.set_ylabel("Residual")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    status, message = maybe_savefig(fig, path, overwrite)
    if missing_cols:
        message = f"missing columns: {';'.join(missing_cols)}"
    return path, status, message


def write_selection_csv(cases: list[SelectedCase]) -> Path:
    path = OUTPUT_ROOT / "selection.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in cases:
        final_step, final_cl, final_cd, final_cmy = final_values(case)
        force_final_step = final_pseudo_step_from_df(case.force_df)
        residual_final_step = final_pseudo_step_from_df(case.residual_df)
        rows.append(
            {
                "family": case.family,
                "grid_id": case.grid_id,
                "aoa_deg": case.aoa_deg,
                "selected_case_name": case.case_name,
                "selected_force_csv": str(case.force_csv),
                "selected_residual_csv": str(case.residual_csv),
                "force_final_pseudo_step": "" if force_final_step is None else force_final_step,
                "residual_final_pseudo_step": (
                    "" if residual_final_step is None else residual_final_step
                ),
                "is_10k": "_10k" in case.case_name,
                "fallback_used": case.fallback_used,
                "warning": case.warning,
                "selected_case_id": case.case_id,
                "reason": case.reason,
                "force_csv": str(case.force_csv),
                "residual_csv": str(case.residual_csv),
                "n_force_rows": 0 if case.force_df is None else len(case.force_df),
                "n_residual_rows": 0 if case.residual_df is None else len(case.residual_df),
                "final_pseudo_step": "" if final_step is None else final_step,
                "final_CL": "" if final_cl is None else f"{final_cl:.10g}",
                "final_CD": "" if final_cd is None else f"{final_cd:.10g}",
                "final_CMy": "" if final_cmy is None else f"{final_cmy:.10g}",
            }
        )
    selection = pd.DataFrame(rows)
    for column, value in correction_metadata().items():
        selection[column] = value
    selection.to_csv(path, index=False)
    return path


def write_index_csv(rows: list[dict[str, object]]) -> Path:
    path = OUTPUT_ROOT / "index.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "family",
        "grid_id",
        "aoa_deg",
        "case_name",
        "plot_type",
        "plot_scope",
        "plot_path",
        "status",
        "message",
    ]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path


def write_readme(cases: list[SelectedCase]) -> Path:
    path = OUTPUT_ROOT / "README.txt"
    lines = [
        "Grid C convergence plots for HLPW6 TC1 Families 3 and 4",
        "",
        "Family 3 Grid C uses F1_C. Family 4 Grid C uses F2_C.",
        "AoA 25 and AoA 30 prefer CFL=0.5 10k continuations when present in the registry.",
        "AoA 35 uses the best available 10k continuation when present in the registry.",
        "",
        "Outputs:",
        "- combined CL, CD, CL/CD, CMy overlays per family",
        "- combined 0_cont and 5_nuHat residual overlays per family",
        "- individual CL, CD, CMy, combined force, and residual convergence plots per selected case",
        "",
        "Selected cases:",
    ]
    for case in sorted(cases, key=lambda item: (item.family, item.aoa_deg)):
        lines.append(
            f"- family {case.family} {case.grid_id} AoA {case.aoa_deg}: "
            f"{case.case_name} ({case.reason})"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def print_list(cases: list[SelectedCase]) -> None:
    print("Selected Grid C cases:")
    for case in sorted(cases, key=lambda item: (item.family, item.aoa_deg)):
        print(
            f"  family {case.family} {case.grid_id} AoA {case.aoa_deg}: "
            f"{case.case_name} | case_id={case.case_id or 'MISSING'} | {case.reason}"
        )


def main() -> int:
    args = parse_args()
    families = args.family or ["3", "4"]
    aoas = args.aoa or AOAS

    registry = read_registry()
    cases = select_cases(families, aoas, registry)
    print_list(cases)

    if args.list_only:
        return 0

    force_found, force_downloaded, residual_found, residual_downloaded, missing = ensure_histories(
        cases, args.download_missing
    )

    index_rows: list[dict[str, object]] = []
    combined_written = 0
    individual_written = 0

    for family in families:
        family_cases = [case for case in cases if case.family == family]
        if not family_cases:
            continue

        combined_jobs = [
            ("CL", lambda: plot_combined_force_field(family_cases, "CL", args.overwrite)),
            ("CD", lambda: plot_combined_force_field(family_cases, "CD", args.overwrite)),
            ("CL_CD", lambda: plot_combined_cl_cd(family_cases, args.overwrite)),
            ("CMy", lambda: plot_combined_force_field(family_cases, "CMy", args.overwrite)),
            (
                "residual_continuity",
                lambda: plot_combined_residual_field(
                    family_cases, "0_cont", "continuity", "Continuity", args.overwrite
                ),
            ),
            (
                "residual_nuhat",
                lambda: plot_combined_residual_field(
                    family_cases, "5_nuHat", "nuhat", "nuHat", args.overwrite
                ),
            ),
            ("residual_all", lambda: plot_combined_residual_all(family_cases, args.overwrite)),
        ]

        for plot_type, plotter in combined_jobs:
            path, status, message = plotter()
            combined_written += int(status == "written")
            index_rows.append(
                {
                    "family": family,
                    "grid_id": FAMILIES[family]["grid_id"],
                    "aoa_deg": "all",
                    "case_name": "",
                    "plot_type": plot_type,
                    "plot_scope": "combined",
                    "plot_path": str(path),
                    "status": status,
                    "message": message,
                }
            )

    for case in cases:
        individual_jobs = [
            ("CL", lambda case=case: plot_individual_force_field(case, "CL", args.overwrite)),
            ("CD", lambda case=case: plot_individual_force_field(case, "CD", args.overwrite)),
            ("CMy", lambda case=case: plot_individual_force_field(case, "CMy", args.overwrite)),
            ("force_CL_CD_CMy", lambda case=case: plot_individual_force(case, args.overwrite)),
            ("residual", lambda case=case: plot_individual_residual(case, args.overwrite)),
        ]
        for plot_type, plotter in individual_jobs:
            path, status, message = plotter()
            individual_written += int(status == "written")
            index_rows.append(
                {
                    "family": case.family,
                    "grid_id": case.grid_id,
                    "aoa_deg": case.aoa_deg,
                    "case_name": case.case_name,
                    "plot_type": plot_type,
                    "plot_scope": "individual",
                    "plot_path": str(path),
                    "status": status,
                    "message": message,
                }
            )

    selection_path = write_selection_csv(cases)
    index_path = write_index_csv(index_rows)
    readme_path = write_readme(cases)

    print()
    print(f"selected cases: {len(cases)}")
    print(f"force CSVs found/downloaded: {force_found}/{force_downloaded}")
    print(f"residual CSVs found/downloaded: {residual_found}/{residual_downloaded}")
    print(f"combined plots written: {combined_written}")
    print(f"individual plots written: {individual_written}")
    print(
        f"missing/skipped cases: {missing + sum(1 for row in index_rows if row['status'] in {'missing', 'skipped'})}"
    )
    print(f"selection CSV: {format_path(selection_path)}")
    print(f"index CSV: {format_path(index_path)}")
    print(f"README: {format_path(readme_path)}")
    print(f"output root: {format_path(OUTPUT_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
