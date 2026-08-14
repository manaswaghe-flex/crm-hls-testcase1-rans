#!/usr/bin/env python3
"""Plot RANS F4 Mesh D against HRLES/DDES with last-3-CT min/max error bars."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import re
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HRLES_ROOT = Path(__file__).resolve().parents[1]
RANS_ROOT = HRLES_ROOT.parent
RANS_LABEL = "RANS Family 4 Mesh D"
HRLES_LABEL = "HRLES/DDES Hybrid"
HRLES_ERRORBAR_LABEL = "HRLES/DDES mean, min-max over last 3 CT"

AOA_ALIASES = ["aoa", "alpha", "angle_of_attack", "Alpha", "AOA", "aoa_deg"]
CL_ALIASES = ["CL", "cl", "c_l", "lift_coefficient", "liftCoeff", "lift", "CL_final"]
CD_ALIASES = ["CD", "cd", "c_d", "drag_coefficient", "dragCoeff", "drag", "CD_final"]
STEP_ALIASES = [
    "physical_step",
    "physicalStep",
    "pseudo_step",
    "step",
    "Step",
    "iteration",
    "Iteration",
    "time",
    "Time",
    "physical_time",
]

RANS_F4_MESH_D_FORCE_FILES = {
    10.0: "tc1_f4_F2_D_aoa10_total_forces.csv",
    15.0: "tc1_f4_F2_D_aoa15_total_forces.csv",
    20.0: "tc1_f4_F2_D_aoa20_total_forces.csv",
    25.0: "tc1_f4_F2_D_aoa25_total_forces.csv",
    30.0: "tc1_f4_F2_D_aoa30_total_forces.csv",
    35.0: "tc1_f4_F2_D_aoa35_20k_total_forces.csv",
}


@dataclass
class LoadResult:
    data: pd.DataFrame
    used_files: list[Path] = field(default_factory=list)
    skipped_files: list[tuple[Path, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare RANS F4 Mesh D with HRLES/DDES using last-3-CT min/max error bars."
    )
    parser.add_argument("--hrles-root", type=Path, default=HRLES_ROOT)
    parser.add_argument("--rans-root", type=Path, default=RANS_ROOT)
    parser.add_argument("--out-dir", type=Path, default=HRLES_ROOT / "results")
    parser.add_argument("--steps-per-chord", type=int, default=400)
    parser.add_argument("--convective-times", type=float, default=3)
    return parser.parse_args()


def normalize_token(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    renamed: dict[object, str] = {}
    seen: dict[str, int] = {}
    for col in df.columns:
        clean = re.sub(r"\s+", "_", str(col).strip())
        count = seen.get(clean, 0)
        seen[clean] = count + 1
        renamed[col] = clean if count == 0 else f"{clean}_{count}"
    return df.rename(columns=renamed)


def find_column(df: pd.DataFrame, aliases: Iterable[str]) -> str | None:
    normalized = {normalize_token(col): col for col in df.columns}
    for alias in aliases:
        match = normalized.get(normalize_token(alias))
        if match is not None:
            return match
    return None


def infer_aoa_from_text(text: str) -> float | None:
    patterns = [
        r"aoa[_\-\s]*(-?\d+(?:\.\d+)?)",
        r"alpha[_\-\s]*(-?\d+(?:\.\d+)?)",
        r"\ba[_\-\s]*(-?\d+(?:\.\d+)?)\b",
        r"(-?\d+(?:\.\d+)?)\s*deg",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def read_table_robust(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    try:
        return pd.read_csv(path, sep=None, engine="python", comment="#")
    except Exception:
        return pd.read_csv(path, sep=r"\s+", comment="#")


def numeric(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce")


def candidate_score(path: Path) -> int:
    text = str(path).lower()
    family_hit = any(token in text for token in ["family4", "family_4", "fam4", "f4", "f2_d"])
    mesh_hit = any(token in text for token in ["mesh_d", "grid_d", "_d", "f2_d"])
    result_hit = any(
        token in text
        for token in [
            "result",
            "force",
            "forces",
            "coefficient",
            "coeff",
            "cl",
            "cd",
            "summary",
            "history",
        ]
    )
    if not (family_hit and mesh_hit and result_hit):
        return -999
    score = 0
    if "all_available_force_summary" in text:
        score += 50
    if "tc1_f4_f2_d" in text or "f2_d" in text:
        score += 20
    if "force" in text or "summary" in text:
        score += 10
    if any(token in text for token in ["residual", "surface", "cpcf", "iterative"]):
        score -= 25
    return score


def find_candidate_files(root: Path, keywords: Iterable[str] | None = None) -> list[Path]:
    del keywords  # Kept for the requested reusable signature.
    suffixes = {".csv", ".dat", ".txt"}
    if not root.exists():
        return []
    scored = [
        (candidate_score(path), path)
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in suffixes
    ]
    return [
        path
        for score, path in sorted(scored, key=lambda item: (-item[0], str(item[1])))
        if score > 0
    ]


def source_relative(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def load_hrles_histories(hrles_root: Path) -> LoadResult:
    results_dir = hrles_root / "results"
    all_history = results_dir / "unsteady_total_forces_all_aoa.csv"
    summary = results_dir / "unsteady_total_forces_summary.csv"
    per_aoa = sorted(results_dir.glob("total_forces_aoa_*.csv"))
    used: list[Path] = []
    skipped: list[tuple[Path, str]] = []
    warnings: list[str] = []
    frames: list[pd.DataFrame] = []

    if all_history.exists():
        try:
            df = normalize_column_names(read_table_robust(all_history))
            df["_source_file"] = str(all_history)
            frames.append(df)
            used.append(all_history)
        except Exception as exc:
            skipped.append((all_history, str(exc)))

    if not frames:
        for path in per_aoa:
            try:
                df = normalize_column_names(read_table_robust(path))
                df["_source_file"] = str(path)
                frames.append(df)
                used.append(path)
            except Exception as exc:
                skipped.append((path, str(exc)))

    if frames:
        return LoadResult(pd.concat(frames, ignore_index=True), used, skipped, warnings)

    if summary.exists():
        try:
            df = normalize_column_names(read_table_robust(summary))
            df["_source_file"] = str(summary)
            warnings.append(
                "Only HRLES summary data found; min/max error bars cannot be computed from summaries."
            )
            return LoadResult(df, [summary], skipped, warnings)
        except Exception as exc:
            skipped.append((summary, str(exc)))

    return LoadResult(pd.DataFrame(), used, skipped, warnings)


def add_aoa_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    aoa_col = find_column(df, AOA_ALIASES)
    if aoa_col is not None:
        df["_aoa_deg"] = pd.to_numeric(df[aoa_col], errors="coerce")
    else:
        df["_aoa_deg"] = np.nan
    missing = df["_aoa_deg"].isna()
    if missing.any() and "_source_file" in df:
        inferred = df.loc[missing, "_source_file"].map(
            lambda value: infer_aoa_from_text(str(value))
        )
        df.loc[missing, "_aoa_deg"] = pd.to_numeric(inferred, errors="coerce")
    return df


def compute_summary_only_hrles_stats(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    warnings = ["HRLES plotted without min/max error bars because only summary data was available."]
    df = add_aoa_column(df)
    cl_col = find_column(df, ["CL_tail_mean", "CL_mean", "CL_last", *CL_ALIASES])
    cd_col = find_column(df, ["CD_tail_mean", "CD_mean", "CD_last", *CD_ALIASES])
    if cl_col is None or cd_col is None:
        raise ValueError("summary data has no detectable CL/CD columns")
    rows = []
    for _, row in df.dropna(subset=["_aoa_deg"]).iterrows():
        cl = pd.to_numeric(pd.Series([row[cl_col]]), errors="coerce").iloc[0]
        cd = pd.to_numeric(pd.Series([row[cd_col]]), errors="coerce").iloc[0]
        if pd.notna(cl) and pd.notna(cd):
            rows.append(
                {
                    "dataset": HRLES_LABEL,
                    "aoa_deg": float(row["_aoa_deg"]),
                    "CL_mean": float(cl),
                    "CL_min": float(cl),
                    "CL_max": float(cl),
                    "CL_err_low": 0.0,
                    "CL_err_high": 0.0,
                    "CD_mean": float(cd),
                    "CD_min": float(cd),
                    "CD_max": float(cd),
                    "CD_err_low": 0.0,
                    "CD_err_high": 0.0,
                    "n_samples": 0,
                    "first_step": np.nan,
                    "last_step": np.nan,
                    "source_file": str(row.get("_source_file", "")),
                    "warning": "summary_only_no_errorbars",
                }
            )
    return pd.DataFrame(rows), warnings


def compute_hrles_errorbar_stats(
    df: pd.DataFrame,
    steps_per_chord: int = 400,
    convective_times: float = 3,
) -> tuple[pd.DataFrame, list[str]]:
    if df.empty:
        return pd.DataFrame(), ["No HRLES data loaded."]
    window_steps = int(round(steps_per_chord * convective_times))
    df = add_aoa_column(df)
    cl_col = find_column(df, CL_ALIASES)
    cd_col = find_column(df, CD_ALIASES)
    step_col = find_column(df, STEP_ALIASES)
    pseudo_col = find_column(df, ["pseudo_step", "pseudoStep"])
    if cl_col is None or cd_col is None:
        return compute_summary_only_hrles_stats(df)

    warnings: list[str] = []
    rows: list[dict] = []
    working = df.dropna(subset=["_aoa_deg"]).copy()
    working["_CL"] = pd.to_numeric(working[cl_col], errors="coerce")
    working["_CD"] = pd.to_numeric(working[cd_col], errors="coerce")
    working = working.dropna(subset=["_CL", "_CD"])

    for aoa, group in working.groupby("_aoa_deg"):
        group = group.copy()
        if step_col is not None:
            group["_step"] = pd.to_numeric(group[step_col], errors="coerce")
            group = group.dropna(subset=["_step"]).sort_values("_step")
            if group.empty:
                warnings.append(f"AoA {aoa:g}: no numeric step values; using file order.")
                group = working.loc[working["_aoa_deg"] == aoa].copy()
                group["_step"] = np.arange(len(group))
                selected = group.tail(window_steps)
            else:
                if normalize_token(step_col) == "physicalstep" and pseudo_col is not None:
                    group["_pseudo_step"] = pd.to_numeric(group[pseudo_col], errors="coerce")
                    group = (
                        group.sort_values(["_step", "_pseudo_step"], na_position="first")
                        .drop_duplicates(subset=["_step"], keep="last")
                        .copy()
                    )
                max_step = float(group["_step"].max())
                first_allowed = max_step - window_steps + 1
                selected = group.loc[group["_step"] >= first_allowed].copy()
                unique_steps = selected["_step"].nunique()
                if unique_steps < window_steps:
                    warnings.append(
                        f"AoA {aoa:g}: fewer than {window_steps} unique steps available "
                        f"in final window ({unique_steps}); using available rows."
                    )
        else:
            group["_step"] = np.arange(len(group))
            selected = group.tail(window_steps).copy()
            if len(selected) < window_steps:
                warnings.append(
                    f"AoA {aoa:g}: fewer than {window_steps} rows available ({len(selected)}); "
                    "using all available rows."
                )

        if selected.empty:
            warnings.append(f"AoA {aoa:g}: no rows selected for HRLES stats.")
            continue

        cl = selected["_CL"]
        cd = selected["_CD"]
        cl_mean = float(cl.mean())
        cd_mean = float(cd.mean())
        cl_min = float(cl.min())
        cl_max = float(cl.max())
        cd_min = float(cd.min())
        cd_max = float(cd.max())
        source_files = ";".join(
            sorted(set(map(str, selected.get("_source_file", pd.Series(dtype=str)))))
        )

        rows.append(
            {
                "dataset": HRLES_LABEL,
                "aoa_deg": float(aoa),
                "CL_mean": cl_mean,
                "CL_min": cl_min,
                "CL_max": cl_max,
                "CL_err_low": cl_mean - cl_min,
                "CL_err_high": cl_max - cl_mean,
                "CD_mean": cd_mean,
                "CD_min": cd_min,
                "CD_max": cd_max,
                "CD_err_low": cd_mean - cd_min,
                "CD_err_high": cd_max - cd_mean,
                "n_samples": int(len(selected)),
                "first_step": float(selected["_step"].min()),
                "last_step": float(selected["_step"].max()),
                "source_file": source_files,
                "warning": "",
            }
        )

    stats = pd.DataFrame(rows).sort_values("aoa_deg") if rows else pd.DataFrame()
    return stats, warnings


def tail_value_or_mean(df: pd.DataFrame, col: str) -> float:
    values = pd.to_numeric(df[col], errors="coerce").dropna()
    if values.empty:
        raise ValueError(f"No numeric values in {col}")
    n_tail = max(1, int(np.ceil(len(values) * 0.10)))
    return float(values.tail(n_tail).mean())


def extract_rans_file(path: Path) -> list[dict]:
    df = normalize_column_names(read_table_robust(path))
    if df.empty:
        raise ValueError("empty table")
    cl_col = find_column(df, ["CL_final", *CL_ALIASES])
    cd_col = find_column(df, ["CD_final", *CD_ALIASES])
    if cl_col is None or cd_col is None:
        raise ValueError(f"missing CL/CD columns; columns={list(df.columns)}")
    aoa_col = find_column(df, AOA_ALIASES)
    rows = []
    if aoa_col is not None:
        df["_aoa_deg"] = pd.to_numeric(df[aoa_col], errors="coerce")
        for aoa, group in df.dropna(subset=["_aoa_deg"]).groupby("_aoa_deg"):
            rows.append(
                {
                    "dataset": RANS_LABEL,
                    "aoa_deg": float(aoa),
                    "CL": tail_value_or_mean(group, cl_col),
                    "CD": tail_value_or_mean(group, cd_col),
                    "source_file": str(path),
                }
            )
        if rows:
            return rows
    aoa = infer_aoa_from_text(str(path))
    if aoa is None:
        raise ValueError("could not infer AoA")
    return [
        {
            "dataset": RANS_LABEL,
            "aoa_deg": float(aoa),
            "CL": tail_value_or_mean(df, cl_col),
            "CD": tail_value_or_mean(df, cd_col),
            "source_file": str(path),
        }
    ]


def load_rans_f4_mesh_d_results(rans_root: Path) -> LoadResult:
    used: list[Path] = []
    skipped: list[tuple[Path, str]] = []
    rows: list[dict] = []
    warnings: list[str] = []

    force_dir = rans_root / "outputs" / "convergence" / "csv" / "forces"
    for aoa, filename in RANS_F4_MESH_D_FORCE_FILES.items():
        path = force_dir / filename
        try:
            if not path.exists():
                raise FileNotFoundError(path)
            df = normalize_column_names(read_table_robust(path)).dropna(how="all")
            if df.empty:
                raise ValueError("empty table")
            cl_col = find_column(df, CL_ALIASES)
            cd_col = find_column(df, CD_ALIASES)
            if cl_col is None or cd_col is None:
                raise ValueError(f"missing CL/CD columns; columns={list(df.columns)}")
            step_col = find_column(df, STEP_ALIASES)
            final_row = df.iloc[-1]
            final_step = np.nan
            rans_step_col = find_column(df, ["pseudo_step", "pseudoStep"]) or step_col
            if rans_step_col is not None:
                step_values = pd.to_numeric(df[rans_step_col], errors="coerce").dropna()
                if not step_values.empty:
                    final_step = float(step_values.iloc[-1])
            rows.append(
                {
                    "dataset": RANS_LABEL,
                    "aoa_deg": float(aoa),
                    "CL": float(
                        pd.to_numeric(pd.Series([final_row[cl_col]]), errors="coerce").iloc[0]
                    ),
                    "CD": float(
                        pd.to_numeric(pd.Series([final_row[cd_col]]), errors="coerce").iloc[0]
                    ),
                    "source_file": str(path),
                    "final_step": final_step,
                    "notes": "explicit_corrected_rans_mapping_final_row",
                }
            )
            used.append(path)
        except Exception as exc:
            skipped.append((path, str(exc)))

    data = pd.DataFrame(rows).sort_values("aoa_deg") if rows else pd.DataFrame()
    aoa35 = data.loc[data["aoa_deg"] == 35.0] if not data.empty else pd.DataFrame()
    if aoa35.empty or not aoa35["source_file"].iloc[0].endswith(
        "tc1_f4_F2_D_aoa35_20k_total_forces.csv"
    ):
        warnings.append("AoA 35 RANS source is not the required 20k file.")
    return LoadResult(data, used, skipped, warnings)


def merged_plot_data(rans_df: pd.DataFrame, hrles_stats_df: pd.DataFrame) -> pd.DataFrame:
    frames = []
    if not rans_df.empty:
        rans = rans_df.copy()
        rans["CL_err_low"] = 0.0
        rans["CL_err_high"] = 0.0
        rans["CD_err_low"] = 0.0
        rans["CD_err_high"] = 0.0
        rans["CL_min"] = rans["CL"]
        rans["CL_max"] = rans["CL"]
        rans["CD_min"] = rans["CD"]
        rans["CD_max"] = rans["CD"]
        rans["source_type"] = "steady"
        if "notes" not in rans.columns:
            rans["notes"] = ""
        frames.append(
            rans[
                [
                    "dataset",
                    "aoa_deg",
                    "CL",
                    "CD",
                    "CL_min",
                    "CL_max",
                    "CD_min",
                    "CD_max",
                    "CL_err_low",
                    "CL_err_high",
                    "CD_err_low",
                    "CD_err_high",
                    "source_file",
                    "notes",
                    "source_type",
                ]
            ]
        )
    if not hrles_stats_df.empty:
        hrles = hrles_stats_df.copy()
        hrles["CL"] = hrles["CL_mean"]
        hrles["CD"] = hrles["CD_mean"]
        if "warning" in hrles.columns:
            hrles["notes"] = hrles["warning"].fillna("")
        else:
            hrles["notes"] = ""
        hrles["source_type"] = "unsteady_last3ct"
        frames.append(
            hrles[
                [
                    "dataset",
                    "aoa_deg",
                    "CL",
                    "CD",
                    "CL_min",
                    "CL_max",
                    "CD_min",
                    "CD_max",
                    "CL_err_low",
                    "CL_err_high",
                    "CD_err_low",
                    "CD_err_high",
                    "source_file",
                    "notes",
                    "source_type",
                ]
            ]
        )
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True).sort_values(["dataset", "aoa_deg"])
    return out.rename(columns={"aoa_deg": "aoa"})


def simple_plot_data(rans_df: pd.DataFrame, hrles_stats_df: pd.DataFrame) -> pd.DataFrame:
    frames = []
    if not rans_df.empty:
        rans = rans_df.copy()
        if "notes" not in rans.columns:
            rans["notes"] = ""
        frames.append(rans[["dataset", "aoa_deg", "CL", "CD", "source_file", "notes"]])
    if not hrles_stats_df.empty:
        hrles = hrles_stats_df.copy()
        hrles["CL"] = hrles["CL_mean"]
        hrles["CD"] = hrles["CD_mean"]
        hrles["notes"] = hrles.get("warning", "")
        frames.append(hrles[["dataset", "aoa_deg", "CL", "CD", "source_file", "notes"]])
    if not frames:
        return pd.DataFrame(columns=["dataset", "aoa", "CL", "CD", "source_file", "notes"])
    return (
        pd.concat(frames, ignore_index=True)
        .sort_values(["dataset", "aoa_deg"])
        .rename(columns={"aoa_deg": "aoa"})
    )


def plot_errorbar_comparison(
    rans_df: pd.DataFrame,
    hrles_stats_df: pd.DataFrame,
    quantity: str,
    out_path: Path,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    q = quantity.upper()
    if not rans_df.empty:
        rans = rans_df.sort_values("aoa_deg")
        ax.plot(rans["aoa_deg"], rans[q], marker="o", linewidth=2, label=RANS_LABEL)
    if not hrles_stats_df.empty:
        hrles = hrles_stats_df.sort_values("aoa_deg")
        mean_col = f"{q}_mean"
        yerr = np.vstack([hrles[f"{q}_err_low"], hrles[f"{q}_err_high"]])
        ax.errorbar(
            hrles["aoa_deg"],
            hrles[mean_col],
            yerr=yerr,
            fmt="s",
            markersize=6,
            capsize=5,
            linewidth=1.8,
            label=HRLES_ERRORBAR_LABEL,
        )
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel(q)
    ax.set_title(f"{q} vs AoA: RANS F4 Mesh D vs HRLES/DDES, last 3 convective times")
    ax.grid(True, alpha=0.35)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_simple_comparison(
    simple_df: pd.DataFrame,
    quantity: str,
    ylabel: str,
    title: str,
    out_path: Path,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    q = quantity.upper()
    for dataset, group in simple_df.sort_values("aoa").groupby("dataset", sort=False):
        marker = "o" if dataset == RANS_LABEL else "s"
        ax.plot(group["aoa"], group[q], marker=marker, linewidth=2, label=dataset)
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=0.35)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def print_file_report(title: str, result: LoadResult) -> None:
    print()
    print(f"{title} files found/used:")
    if result.used_files:
        for path in result.used_files:
            print(f"  USED: {path}")
    else:
        print("  WARNING: no files used")
    if result.skipped_files:
        print(f"{title} skipped files:")
        for path, reason in result.skipped_files:
            print(f"  SKIPPED: {path} | {reason}")


def resolve_out_dir(out_dir: Path, hrles_root: Path) -> Path:
    out_dir = out_dir.expanduser()
    if out_dir.is_absolute():
        return out_dir
    return hrles_root / out_dir


def main() -> None:
    args = parse_args()
    hrles_root = args.hrles_root.expanduser().resolve()
    rans_root = args.rans_root.expanduser().resolve()
    out_dir = resolve_out_dir(args.out_dir, hrles_root)
    plot_dir = out_dir / "plots"

    hrles_loaded = load_hrles_histories(hrles_root)
    hrles_stats, stats_warnings = compute_hrles_errorbar_stats(
        hrles_loaded.data,
        steps_per_chord=args.steps_per_chord,
        convective_times=args.convective_times,
    )
    hrles_loaded.warnings.extend(stats_warnings)
    rans_loaded = load_rans_f4_mesh_d_results(rans_root)

    print_file_report("HRLES", hrles_loaded)
    print_file_report("RANS", rans_loaded)

    if hrles_loaded.warnings or rans_loaded.warnings:
        print()
        print("Warnings:")
        for warning in [*hrles_loaded.warnings, *rans_loaded.warnings]:
            print(f"  WARNING: {warning}")

    print()
    print(
        f"HRLES AoAs found: {sorted(hrles_stats['aoa_deg'].tolist()) if not hrles_stats.empty else []}"
    )
    print(
        f"RANS AoAs found: {sorted(rans_loaded.data['aoa_deg'].tolist()) if not rans_loaded.data.empty else []}"
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    stats_csv = out_dir / "hrles_errorbar_stats_last3ct.csv"
    plot_data_csv = out_dir / "hrles_vs_rans_f4_mesh_d_errorbar_plot_data_last3ct.csv"
    simple_plot_data_csv = out_dir / "hrles_vs_rans_f4_mesh_d_plot_data.csv"
    cl_plot = plot_dir / "hrles_vs_rans_f4_mesh_d_cl_errorbars_last3ct.png"
    cd_plot = plot_dir / "hrles_vs_rans_f4_mesh_d_cd_errorbars_last3ct.png"
    simple_cl_plot = plot_dir / "hrles_vs_rans_f4_mesh_d_cl_vs_aoa.png"
    simple_cd_plot = plot_dir / "hrles_vs_rans_f4_mesh_d_cd_vs_aoa.png"

    hrles_stats_out = (
        hrles_stats.rename(columns={"aoa_deg": "aoa"}) if not hrles_stats.empty else hrles_stats
    )
    hrles_stats_out.to_csv(stats_csv, index=False)
    plot_df = merged_plot_data(rans_loaded.data, hrles_stats)
    plot_df.to_csv(plot_data_csv, index=False)
    simple_df = simple_plot_data(rans_loaded.data, hrles_stats)
    simple_df.to_csv(simple_plot_data_csv, index=False)

    if rans_loaded.data.empty:
        print("WARNING: RANS data missing; plotting HRLES only.")
    if hrles_stats.empty:
        print("WARNING: HRLES data missing; plotting RANS only.")
    if plot_df.empty:
        raise SystemExit("No plottable data found.")

    plot_errorbar_comparison(rans_loaded.data, hrles_stats, "CL", cl_plot)
    plot_errorbar_comparison(rans_loaded.data, hrles_stats, "CD", cd_plot)
    plot_simple_comparison(
        simple_df,
        "CL",
        "CL",
        "CL vs AoA: RANS F4 Mesh D vs HRLES/DDES",
        simple_cl_plot,
    )
    plot_simple_comparison(
        simple_df,
        "CD",
        "CD",
        "CD vs AoA: RANS F4 Mesh D vs HRLES/DDES",
        simple_cd_plot,
    )

    print()
    print("RANS values used:")
    if not rans_loaded.data.empty:
        columns = ["aoa_deg", "CL", "CD", "final_step", "source_file"]
        print(rans_loaded.data[columns].to_string(index=False))
        aoa35 = rans_loaded.data.loc[rans_loaded.data["aoa_deg"] == 35.0]
        if not aoa35.empty:
            source = str(aoa35["source_file"].iloc[0])
            if source.endswith("tc1_f4_F2_D_aoa35_20k_total_forces.csv"):
                print("AoA 35 RANS source verified: tc1_f4_F2_D_aoa35_20k_total_forces.csv")
            else:
                print(f"WARNING: AoA 35 RANS source is not the 20k file: {source}")

    print()
    print("Final HRLES errorbar stats table:")
    print(hrles_stats_out.to_string(index=False) if not hrles_stats_out.empty else "(empty)")
    print()
    print("Final plot dataframe:")
    print(plot_df.to_string(index=False) if not plot_df.empty else "(empty)")
    print()
    print("Saved outputs:")
    print(f"  HRLES stats CSV: {stats_csv}")
    print(f"  Plot data CSV: {plot_data_csv}")
    print(f"  Simple plot data CSV: {simple_plot_data_csv}")
    print(f"  CL plot: {cl_plot}")
    print(f"  CD plot: {cd_plot}")
    print(f"  Simple CL plot: {simple_cl_plot}")
    print(f"  Simple CD plot: {simple_cd_plot}")


if __name__ == "__main__":
    main()
