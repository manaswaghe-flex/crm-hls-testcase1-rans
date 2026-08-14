#!/usr/bin/env python3
"""Compare RANS Family 4 Mesh D coefficients against HRLES/DDES results."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import re
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HRLES_ROOT = Path(__file__).resolve().parents[1]
RANS_ROOT = HRLES_ROOT.parent
PLOT_DIRNAME = "plots"

AOA_ALIASES = ["aoa", "alpha", "angle_of_attack", "angleofattack", "alpha_deg", "aoa_deg"]
CL_ALIASES = ["cl", "c_l", "lift", "lift_coefficient", "cl_final", "cl_tail_mean", "cl_last"]
CD_ALIASES = ["cd", "c_d", "drag", "drag_coefficient", "cd_final", "cd_tail_mean", "cd_last"]
STEP_ALIASES = [
    "physical_step",
    "pseudo_step",
    "step",
    "iter",
    "iteration",
    "time",
    "t",
    "time_step",
]

RANS_F4_MESH_D_FORCE_FILES = {
    10.0: "tc1_f4_F2_D_aoa10_total_forces.csv",
    15.0: "tc1_f4_F2_D_aoa15_total_forces.csv",
    20.0: "tc1_f4_F2_D_aoa20_total_forces.csv",
    25.0: "tc1_f4_F2_D_aoa25_total_forces.csv",
    30.0: "tc1_f4_F2_D_aoa30_total_forces.csv",
    35.0: "tc1_f4_F2_D_aoa35_20k_total_forces.csv",
}

RANS_SERIES = "RANS Family 4 Mesh D"
HRLES_SERIES = "HRLES/DDES Hybrid"


@dataclass
class ParseResult:
    rows: list[dict]
    used_files: list[Path]
    skipped: list[tuple[Path, str]]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot HRLES/DDES hybrid force coefficients against RANS F4 Mesh D."
    )
    parser.add_argument("--hrles-root", type=Path, default=HRLES_ROOT)
    parser.add_argument("--rans-root", type=Path, default=RANS_ROOT)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory. Defaults to <hrles-root>/results.",
    )
    return parser.parse_args()


def relative(path: Path) -> str:
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def normalize_token(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    renamed = {}
    seen: dict[str, int] = {}
    for col in df.columns:
        base = str(col).strip()
        name = re.sub(r"\s+", "_", base)
        count = seen.get(name, 0)
        seen[name] = count + 1
        renamed[col] = name if count == 0 else f"{name}_{count}"
    return df.rename(columns=renamed)


def find_column(df: pd.DataFrame, aliases: Iterable[str]) -> str | None:
    by_normalized = {normalize_token(col): col for col in df.columns}
    for alias in aliases:
        match = by_normalized.get(normalize_token(alias))
        if match is not None:
            return match
    for col in df.columns:
        normalized = normalize_token(col)
        if any(normalize_token(alias) == normalized for alias in aliases):
            return col
    return None


def infer_aoa_from_text(text: str) -> float | None:
    patterns = [
        r"aoa[_\-\s]*(-?\d+(?:\.\d+)?)",
        r"alpha[_\-\s]*(-?\d+(?:\.\d+)?)",
        r"AOA[_\-\s]*(-?\d+(?:\.\d+)?)",
        r"(-?\d+(?:\.\d+)?)\s*deg",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def score_candidate_file(path: Path, keywords: Iterable[str]) -> int:
    text = str(path).lower()
    score = 0
    for keyword in keywords:
        if keyword.lower() in text:
            score += 3
    preferred = [
        "summary",
        "force",
        "forces",
        "coefficient",
        "coefficients",
        "cl",
        "cd",
        "history",
        "result",
        "results",
    ]
    for word in preferred:
        if word in text:
            score += 1
    # Avoid obvious non-force files when possible.
    for word in ["residual", "surface", "skin_friction", "cpcf", "iterative"]:
        if word in text:
            score -= 2
    return score


def find_candidate_files(root: Path, keywords: Iterable[str]) -> list[Path]:
    suffixes = {".csv", ".dat", ".txt"}
    if not root.exists():
        return []
    files = [path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in suffixes]
    scored = [(score_candidate_file(path, keywords), path) for path in files]
    scored = [(score, path) for score, path in scored if score > 0]
    return [path for _score, path in sorted(scored, key=lambda item: (-item[0], str(item[1])))]


def read_table(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    try:
        return pd.read_csv(path, sep=None, engine="python", comment="#")
    except Exception:
        return pd.read_csv(path, delim_whitespace=True, comment="#")


def numeric_series(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce")


def tail_mean(df: pd.DataFrame, col: str) -> float:
    values = numeric_series(df, col)
    valid = values.dropna()
    if valid.empty:
        raise ValueError(f"No numeric values in {col}")
    step_col = find_column(df, STEP_ALIASES)
    if step_col is None:
        return float(valid.iloc[-1])
    steps = numeric_series(df, step_col)
    usable = df.loc[values.notna() & steps.notna()].copy()
    if usable.empty:
        return float(valid.iloc[-1])
    usable["_step_for_tail"] = pd.to_numeric(usable[step_col], errors="coerce")
    cutoff = usable["_step_for_tail"].min() + 0.5 * (
        usable["_step_for_tail"].max() - usable["_step_for_tail"].min()
    )
    tail = pd.to_numeric(
        usable.loc[usable["_step_for_tail"] >= cutoff, col], errors="coerce"
    ).dropna()
    if tail.empty:
        return float(valid.iloc[-1])
    return float(tail.mean())


def extract_coefficients_from_file(path: Path, dataset_label: str) -> list[dict]:
    df = normalize_columns(read_table(path))
    if df.empty:
        raise ValueError("empty table")

    cl_col = find_column(df, CL_ALIASES)
    cd_col = find_column(df, CD_ALIASES)
    if cl_col is None or cd_col is None:
        raise ValueError(f"missing CL/CD columns; columns={list(df.columns)}")

    aoa_col = find_column(df, AOA_ALIASES)
    rows: list[dict] = []

    if aoa_col is not None:
        aoa_values = pd.to_numeric(df[aoa_col], errors="coerce")
        if aoa_values.notna().any():
            for aoa, group in (
                df.assign(_aoa_numeric=aoa_values)
                .dropna(subset=["_aoa_numeric"])
                .groupby("_aoa_numeric")
            ):
                rows.append(
                    {
                        "dataset": dataset_label,
                        "aoa_deg": float(aoa),
                        "CL": tail_mean(group, cl_col),
                        "CD": tail_mean(group, cd_col),
                        "source_file": str(path),
                    }
                )
            if rows:
                return rows

    aoa = infer_aoa_from_text(str(path))
    if aoa is None:
        raise ValueError("could not infer AoA from columns or filename")

    rows.append(
        {
            "dataset": dataset_label,
            "aoa_deg": float(aoa),
            "CL": tail_mean(df, cl_col),
            "CD": tail_mean(df, cd_col),
            "source_file": str(path),
        }
    )
    return rows


def summary_rows_from_file(path: Path, dataset_label: str) -> list[dict]:
    df = normalize_columns(read_table(path))
    if df.empty:
        raise ValueError("empty summary")
    aoa_col = find_column(df, AOA_ALIASES)
    if aoa_col is None:
        raise ValueError("summary has no AoA column")
    cl_col = find_column(df, ["CL_tail_mean", "CL_final", "CL_last", *CL_ALIASES])
    cd_col = find_column(df, ["CD_tail_mean", "CD_final", "CD_last", *CD_ALIASES])
    if cl_col is None or cd_col is None:
        raise ValueError("summary missing CL/CD columns")
    rows = []
    for _, row in df.iterrows():
        aoa = pd.to_numeric(pd.Series([row[aoa_col]]), errors="coerce").iloc[0]
        cl = pd.to_numeric(pd.Series([row[cl_col]]), errors="coerce").iloc[0]
        cd = pd.to_numeric(pd.Series([row[cd_col]]), errors="coerce").iloc[0]
        if pd.notna(aoa) and pd.notna(cl) and pd.notna(cd):
            rows.append(
                {
                    "dataset": dataset_label,
                    "aoa_deg": float(aoa),
                    "CL": float(cl),
                    "CD": float(cd),
                    "source_file": str(path),
                }
            )
    if not rows:
        raise ValueError("summary produced no numeric rows")
    return rows


def load_hrles_results(hrles_root: Path) -> ParseResult:
    results_dir = hrles_root / "results"
    used: list[Path] = []
    skipped: list[tuple[Path, str]] = []
    rows: list[dict] = []

    summary = results_dir / "unsteady_total_forces_summary.csv"
    all_history = results_dir / "unsteady_total_forces_all_aoa.csv"
    per_aoa = sorted(results_dir.glob("total_forces_aoa_*.csv"))

    if summary.exists():
        try:
            rows.extend(summary_rows_from_file(summary, HRLES_SERIES))
            used.append(summary)
            return ParseResult(rows, used, skipped)
        except Exception as exc:
            skipped.append((summary, str(exc)))

    if all_history.exists():
        try:
            rows.extend(extract_coefficients_from_file(all_history, HRLES_SERIES))
            used.append(all_history)
            return ParseResult(rows, used, skipped)
        except Exception as exc:
            skipped.append((all_history, str(exc)))

    for path in per_aoa:
        try:
            file_rows = extract_coefficients_from_file(path, HRLES_SERIES)
            rows.extend(file_rows)
            used.append(path)
        except Exception as exc:
            skipped.append((path, str(exc)))
    return ParseResult(rows, used, skipped)


def rans_summary_filter(rows: list[dict], path: Path) -> list[dict]:
    filtered = []
    for row in rows:
        text = f"{row.get('source_file', '')} {path} {row.get('case_name', '')}".lower()
        if "tc1_f4_f2_d" in text or "f4_f2_d" in text or "f2_d" in text:
            filtered.append(row)
    return filtered


def load_rans_f4_mesh_d_results(rans_root: Path) -> ParseResult:
    used: list[Path] = []
    skipped: list[tuple[Path, str]] = []
    rows: list[dict] = []

    force_dir = rans_root / "outputs" / "convergence" / "csv" / "forces"
    for aoa, filename in RANS_F4_MESH_D_FORCE_FILES.items():
        path = force_dir / filename
        try:
            if not path.exists():
                raise FileNotFoundError(path)
            df = normalize_columns(read_table(path)).dropna(how="all")
            if df.empty:
                raise ValueError("empty table")
            cl_col = find_column(df, CL_ALIASES)
            cd_col = find_column(df, CD_ALIASES)
            if cl_col is None or cd_col is None:
                raise ValueError(f"missing CL/CD columns; columns={list(df.columns)}")
            final_row = df.iloc[-1]
            rows.append(
                {
                    "dataset": RANS_SERIES,
                    "aoa_deg": float(aoa),
                    "CL": float(
                        pd.to_numeric(pd.Series([final_row[cl_col]]), errors="coerce").iloc[0]
                    ),
                    "CD": float(
                        pd.to_numeric(pd.Series([final_row[cd_col]]), errors="coerce").iloc[0]
                    ),
                    "source_file": str(path),
                }
            )
            used.append(path)
        except Exception as exc:
            skipped.append((path, str(exc)))
    return ParseResult(rows, used, skipped)


def combine_and_deduplicate(*parse_results: ParseResult) -> pd.DataFrame:
    rows = [row for result in parse_results for row in result.rows]
    df = pd.DataFrame(rows, columns=["dataset", "aoa_deg", "CL", "CD", "source_file"])
    if df.empty:
        return df
    df["aoa_deg"] = pd.to_numeric(df["aoa_deg"], errors="coerce")
    df["CL"] = pd.to_numeric(df["CL"], errors="coerce")
    df["CD"] = pd.to_numeric(df["CD"], errors="coerce")
    df = df.dropna(subset=["dataset", "aoa_deg", "CL", "CD"])
    grouped = (
        df.groupby(["dataset", "aoa_deg"], as_index=False)
        .agg(
            CL=("CL", "mean"),
            CD=("CD", "mean"),
            source_file=("source_file", lambda values: ";".join(sorted(set(map(str, values))))),
        )
        .sort_values(["dataset", "aoa_deg"])
    )
    return grouped


def plot_quantity(
    df: pd.DataFrame, quantity_col: str, ylabel: str, title: str, out_path: Path
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    for dataset, group in df.groupby("dataset"):
        group = group.sort_values("aoa_deg")
        ax.plot(group["aoa_deg"], group[quantity_col], marker="o", linewidth=2, label=dataset)
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=0.35)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def print_file_report(name: str, result: ParseResult) -> None:
    print()
    print(f"{name} files used:")
    if result.used_files:
        for path in result.used_files:
            print(f"  USED: {path}")
    else:
        print("  WARNING: none")
    if result.skipped:
        print(f"{name} files skipped:")
        for path, reason in result.skipped:
            print(f"  SKIPPED: {path} | {reason}")


def main() -> None:
    args = parse_args()
    hrles_root = args.hrles_root.expanduser().resolve()
    rans_root = args.rans_root.expanduser().resolve()
    out_dir = args.out_dir.expanduser().resolve() if args.out_dir else hrles_root / "results"
    plot_dir = out_dir / PLOT_DIRNAME

    hrles = load_hrles_results(hrles_root)
    rans = load_rans_f4_mesh_d_results(rans_root)
    df = combine_and_deduplicate(rans, hrles)

    print_file_report("RANS", rans)
    print_file_report("HRLES", hrles)

    if df.empty:
        raise SystemExit("No plottable data found.")
    present = set(df["dataset"])
    for dataset in [RANS_SERIES, HRLES_SERIES]:
        if dataset not in present:
            print(f"WARNING: {dataset} dataset is missing; plotting available data only.")

    csv_path = out_dir / "hrles_vs_rans_f4_mesh_d_plot_data.csv"
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False)

    cl_path = plot_dir / "hrles_vs_rans_f4_mesh_d_cl_vs_aoa.png"
    cd_path = plot_dir / "hrles_vs_rans_f4_mesh_d_cd_vs_aoa.png"
    plot_quantity(
        df,
        "CL",
        "CL",
        "CL vs AoA: RANS F4 Mesh D vs HRLES/DDES",
        cl_path,
    )
    plot_quantity(
        df,
        "CD",
        "CD",
        "CD vs AoA: RANS F4 Mesh D vs HRLES/DDES",
        cd_path,
    )

    print()
    print("Final plot dataframe:")
    print(df.to_string(index=False))
    print()
    for dataset in [RANS_SERIES, HRLES_SERIES]:
        aoas = sorted(df.loc[df["dataset"] == dataset, "aoa_deg"].tolist())
        print(f"{dataset} AoA values plotted: {aoas}")
    print(f"Saved CSV: {csv_path}")
    print(f"Saved CL plot: {cl_path}")
    print(f"Saved CD plot: {cd_path}")


if __name__ == "__main__":
    main()
