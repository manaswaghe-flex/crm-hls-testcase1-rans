#!/usr/bin/env python3
"""Create a 3-panel Flow360-vs-Embraer RANS/HRLES comparison plot."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = SCRIPT_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR, REPO_ROOT  # noqa: E402


HLPW_ROOT = Path.home() / "VScode" / "HLPW6-TC1"
HRLES_REPO = Path.home() / "VScode" / "tc1-hrles-hybridrans"
DEFAULT_PARSED_ROWS = OUTPUTS_DIR / "external_comparison" / "all_repo_fm_rows.csv"
DEFAULT_RANS_BEST = (
    OUTPUTS_DIR / "lift_coefficients" / "force_vs_aoa_finest_meshes_best_available_selection.csv"
)
DEFAULT_FLOW360_HRLES_FM = (
    HRLES_REPO
    / "outputs"
    / "hlpw6_submission"
    / "004_FlexCompute_Flow360"
    / "004_TC1_H_01"
    / "FM.dat"
)
DEFAULT_PLOT = OUTPUTS_DIR / "external_comparison" / "flow360_vs_embraer_rans_hrles_3panel.png"
DEFAULT_METADATA = (
    OUTPUTS_DIR / "external_comparison" / "flow360_vs_embraer_rans_hrles_selected_curves.csv"
)
DEFAULT_HRLES_ONLY_PLOT = (
    OUTPUTS_DIR / "external_comparison" / "flow360_vs_embraer_hrles_ddes_only_3panel.png"
)
DEFAULT_HRLES_ONLY_METADATA = (
    OUTPUTS_DIR / "external_comparison" / "flow360_vs_embraer_hrles_ddes_only_selected_curves.csv"
)
DEFAULT_OUR_RANS_HRLES_PLOT = (
    OUTPUTS_DIR / "external_comparison" / "flow360_rans_hrles_vs_embraer_ddes_3panel.png"
)
DEFAULT_OUR_RANS_HRLES_METADATA = (
    OUTPUTS_DIR / "external_comparison" / "flow360_rans_hrles_vs_embraer_ddes_selected_curves.csv"
)
DEFAULT_SEPARATE_PREFIX = OUTPUTS_DIR / "external_comparison" / "flow360_rans_hrles_vs_embraer_ddes"

REQUIRED_AOAS = {10.0, 15.0, 20.0, 25.0, 30.0, 35.0}
QUANTITIES = [("cl", "CL"), ("cd", "CD"), ("cm", "CMy")]


def parse_fm_dat(path: Path, hlpw_root: Path | None = None) -> pd.DataFrame:
    """Parse a HLPW-style FM.dat file into normalized rows."""
    hlpw_root = hlpw_root or path.parents[2]
    participant = ""
    dataset = ""
    try:
        rel = path.relative_to(hlpw_root)
        participant = rel.parts[0] if len(rel.parts) > 0 else ""
        dataset = rel.parts[1] if len(rel.parts) > 1 else ""
    except ValueError:
        parts = path.parts
        participant = parts[-3] if len(parts) >= 3 else ""
        dataset = parts[-2] if len(parts) >= 2 else ""

    title = ""
    variables: list[str] = []
    zone = ""
    rows: list[dict[str, object]] = []
    in_zone = False

    for raw_line in path.read_text(errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.upper().startswith("TITLE"):
            match = re.search(r'"([^"]+)"', line)
            title = match.group(1) if match else line.split("=", 1)[-1].strip()
            continue
        if line.upper().startswith("VARIABLES"):
            variables = re.findall(r'"([^"]+)"', line)
            continue
        if line.upper().startswith("ZONE"):
            match = re.search(r'T\s*=\s*"([^"]+)"', line, flags=re.IGNORECASE)
            zone = match.group(1) if match else line
            in_zone = True
            continue
        if not in_zone or not variables:
            continue
        tokens = line.split()
        if len(tokens) < 5:
            continue
        values: dict[str, float] = {}
        for name, token in zip(variables, tokens):
            try:
                values[name.lower()] = float(token)
            except ValueError:
                values[name.lower()] = float("nan")
        rows.append(
            {
                "participant": participant,
                "dataset": dataset,
                "title": title,
                "zone": zone,
                "path": str(path),
                "alpha": values.get("alpha"),
                "n": values.get("n"),
                "cl": values.get("cl"),
                "cd": values.get("cd"),
                "cm": values.get("cm"),
            }
        )

    return pd.DataFrame(rows)


def load_parsed_rows(parsed_csv: Path, hlpw_root: Path) -> pd.DataFrame:
    if parsed_csv.exists():
        return pd.read_csv(parsed_csv)
    frames = [parse_fm_dat(path, hlpw_root) for path in hlpw_root.rglob("FM.dat")]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def clean_rows(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in ["alpha", "n", "cl", "cd", "cm"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df[df["alpha"].ge(10.0)]
    df = df[df[["alpha", "cl", "cd", "cm"]].notna().all(axis=1)]
    df = df[(df[["cl", "cd", "cm"]] != -999).all(axis=1)]
    return df


def group_key_columns(df: pd.DataFrame) -> list[str]:
    return ["participant", "dataset", "zone", "path"]


def coverage_score(group: pd.DataFrame) -> int:
    alphas = set(round(float(a), 6) for a in group["alpha"].dropna())
    return len(alphas.intersection(REQUIRED_AOAS))


def select_best_group(df: pd.DataFrame, mode: str) -> tuple[pd.DataFrame | None, str]:
    candidates = []
    for key, group in df.groupby(group_key_columns(df), dropna=False):
        participant, dataset, zone, path = key
        text = f"{participant} {dataset} {zone} {path}".lower()
        max_n = float(group["n"].max()) if group["n"].notna().any() else -1.0
        complete = REQUIRED_AOAS.issubset(set(round(float(a), 6) for a in group["alpha"].dropna()))

        score = 0
        reasons = []
        if mode == "embraer_rans":
            if "tc1_r" not in dataset.lower():
                continue
            if "027_embraer_flow360" in participant.lower():
                score += 120
                reasons.append("preferred paired Embraer Flow360 RANS submission")
            elif "embraer" in participant.lower():
                score += 80
                reasons.append("Embraer RANS submission")
            if "embraer grid 2" in text:
                score += 50
                reasons.append("highest-N Embraer own grid")
            elif "pointwise grid c" in text:
                score += 35
                reasons.append("Pointwise C fine-grid zone")
            elif "grid 2" in text or "fine" in text or "finest" in text:
                score += 25
                reasons.append("fine-grid indication")
        elif mode == "embraer_srs":
            if "tc1_s" not in dataset.lower() and "tc1_h" not in dataset.lower():
                continue
            if "027_embraer_flow360" in participant.lower() and "tc1_s" in dataset.lower():
                score += 140
                reasons.append("preferred Embraer DDES submission")
            elif "028_embraer_scales" in participant.lower():
                score += 100
                reasons.append("Embraer ScaLES SRS submission")
            if "ddes" in text or "srs" in text or "scales" in text:
                score += 20
                reasons.append("scale-resolving/hybrid metadata")
        else:
            raise ValueError(f"Unknown selection mode: {mode}")

        score += coverage_score(group) * 5
        if complete:
            score += 40
            reasons.append("complete AoA 10-35 coverage")
        score += min(max_n / 1_000_000_000.0, 1.0)
        candidates.append((score, max_n, key, group.sort_values("alpha"), "; ".join(reasons)))

    if not candidates:
        return None, f"No candidate found for {mode}."

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    _, _, key, group, reason = candidates[0]
    return group.copy(), reason or f"Selected {key} by deterministic score."


def load_flow360_rans(best_csv: Path) -> tuple[pd.DataFrame | None, str]:
    if not best_csv.exists():
        return None, f"Missing Flow360 RANS best-available CSV: {best_csv}"
    df = pd.read_csv(best_csv)
    required = {"family_label", "aoa_deg", "CL_final", "CD_final", "CMy_final"}
    if not required.issubset(df.columns):
        return None, f"Flow360 RANS CSV lacks required columns: {best_csv}"
    if "grid_id" in df.columns:
        subset = df[df["grid_id"].astype(str).eq("F2_D")].copy()
    else:
        subset = df[
            df["family_label"].astype(str).str.contains(r"(?:^| / )F2_D$", regex=True)
        ].copy()
    if subset.empty:
        return None, "No Family 4 / F2_D rows found in Flow360 best-available CSV."
    out = pd.DataFrame(
        {
            "alpha": pd.to_numeric(subset["aoa_deg"], errors="coerce"),
            "n": pd.NA,
            "cl": pd.to_numeric(subset["CL_final"], errors="coerce"),
            "cd": pd.to_numeric(subset["CD_final"], errors="coerce"),
            "cm": pd.to_numeric(subset["CMy_final"], errors="coerce"),
            "selected_case_name": subset.get(
                "selected_case_name", pd.Series([""] * len(subset))
            ).values,
            "source_csv": subset.get("source_csv", pd.Series([str(best_csv)] * len(subset))).values,
        }
    )
    out = clean_rows(
        out.assign(participant="004_FlexCompute_Flow360", dataset="local", zone="F2_D")
    )
    return out.sort_values("alpha"), f"Family 4 / F2_D best-available rows from {best_csv}"


def load_flow360_hrles(fm_path: Path) -> tuple[pd.DataFrame | None, str]:
    if not fm_path.exists():
        return None, f"Missing Flow360 HRLES FM.dat: {fm_path}"
    df = parse_fm_dat(fm_path, fm_path.parents[4] if len(fm_path.parents) > 4 else fm_path.parent)
    df = clean_rows(df)
    if df.empty:
        return None, f"No usable Flow360 HRLES rows parsed from {fm_path}"
    nominal = df[df["zone"].str.contains("F2_D|NOMINAL", case=False, na=False)].copy()
    if not nominal.empty:
        df = nominal
    return df.sort_values("alpha"), f"Parsed nominal HRLES/DDES F2_D zone from {fm_path}"


def fmt_values(values: pd.Series) -> str:
    vals = []
    for value in values.dropna().unique():
        if abs(float(value) - round(float(value))) < 1e-9:
            vals.append(str(int(round(float(value)))))
        else:
            vals.append(f"{float(value):g}")
    return ";".join(vals)


def value_at_35(df: pd.DataFrame, col: str) -> str:
    rows = df[df["alpha"].round(8).eq(35.0)]
    if rows.empty:
        return ""
    return f"{float(rows.iloc[0][col]):.8g}"


def metadata_row(
    label: str,
    source: str,
    participant: str,
    dataset: str,
    method: str,
    zone: str,
    path: str,
    df: pd.DataFrame,
    reason: str,
    notes: str,
) -> dict[str, object]:
    return {
        "label_used_in_plot": label,
        "source": source,
        "participant": participant,
        "dataset": dataset,
        "method": method,
        "zone": zone,
        "path": path,
        "alpha_values_available": fmt_values(df["alpha"].sort_values()),
        "n_values": fmt_values(df["n"]) if "n" in df.columns else "",
        "cl_at_35": value_at_35(df, "cl"),
        "cd_at_35": value_at_35(df, "cd"),
        "cmy_at_35": value_at_35(df, "cm"),
        "reason_selected": reason,
        "notes": notes,
    }


def make_plot(curves: list[dict[str, object]], out_path: Path, title: str) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9), sharex=True)
    style_by_label = {
        "Flow360 RANS": {"color": "#1f77b4", "linestyle": "-", "linewidth": 2.8, "marker": "o"},
        "Flow360 HRLES": {
            "color": "#ff7f0e",
            "linestyle": "--",
            "linewidth": 2.8,
            "marker": "s",
        },
        "Embraer RANS": {"color": "#444444", "linestyle": "-", "linewidth": 2.3, "marker": "^"},
        "Embraer HRLES": {"color": "#444444", "linestyle": "--", "linewidth": 2.3, "marker": "D"},
    }

    for ax, (col, ylabel) in zip(axes, QUANTITIES):
        for curve in curves:
            df = curve["data"].sort_values("alpha")
            label = str(curve["label"])
            style = style_by_label.get(label, {"linewidth": 2.0, "marker": "o"})
            ax.plot(df["alpha"], df[col], label=label, markersize=5.2, **style)
        ax.set_xlabel("AoA [deg]")
        ax.set_ylabel(ylabel)
        ax.set_xlim(10, 35)
        ax.set_xticks([10, 15, 20, 25, 30, 35])
        ax.grid(True, alpha=0.28)

    fig.suptitle(title, fontsize=15, y=0.98)
    fig.text(
        0.5,
        0.01,
        "Nominal/fine-grid FM.dat zones; HRLES/SRS labels follow submission metadata.",
        ha="center",
        va="bottom",
        fontsize=9.5,
        color="#555555",
    )
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.91), ncol=4, frameon=True
    )
    fig.tight_layout(rect=(0.02, 0.05, 0.995, 0.84))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def make_separate_plots(curves: list[dict[str, object]], out_prefix: Path) -> list[Path]:
    style_by_label = {
        "Flow360 RANS": {"color": "#1f77b4", "linestyle": "-", "linewidth": 2.8, "marker": "o"},
        "Flow360 HRLES": {
            "color": "#ff7f0e",
            "linestyle": "--",
            "linewidth": 2.8,
            "marker": "s",
        },
        "Embraer HRLES": {"color": "#444444", "linestyle": "--", "linewidth": 2.3, "marker": "D"},
    }
    output_paths: list[Path] = []
    for col, ylabel in QUANTITIES:
        fig, ax = plt.subplots(figsize=(7.5, 5.1))
        for curve in curves:
            df = curve["data"].sort_values("alpha")
            label = str(curve["label"])
            style = style_by_label.get(label, {"linewidth": 2.0, "marker": "o"})
            ax.plot(df["alpha"], df[col], label=label, markersize=5.8, **style)
        ax.set_title(f"{ylabel} vs AoA: Flow360 RANS/HRLES vs Embraer HRLES")
        ax.set_xlabel("AoA [deg]")
        ax.set_ylabel(ylabel)
        ax.set_xlim(10, 35)
        ax.set_xticks([10, 15, 20, 25, 30, 35])
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best", frameon=True)
        fig.text(
            0.5,
            0.01,
            "Nominal/fine-grid FM.dat zones; HRLES/SRS labels follow submission metadata.",
            fontsize=8.5,
            color="#555555",
            ha="center",
            va="bottom",
        )
        fig.tight_layout(rect=(0.0, 0.04, 1.0, 1.0))
        out_path = out_prefix.with_name(f"{out_prefix.name}_{col}_vs_aoa.png")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_path, dpi=300)
        plt.close(fig)
        output_paths.append(out_path)
    return output_paths


def build_curves(
    args: argparse.Namespace,
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[str]]:
    messages: list[str] = []
    metadata: list[dict[str, object]] = []
    curves: list[dict[str, object]] = []

    flow360_rans, reason = load_flow360_rans(args.rans_best_csv)
    if flow360_rans is None:
        messages.append(reason)
    else:
        curves.append({"label": "Flow360 RANS", "data": flow360_rans})
        metadata.append(
            metadata_row(
                "Flow360 RANS",
                "local CRM-HLS best-available CSV",
                "004_FlexCompute_Flow360",
                "004_TC1_R_01",
                "RANS",
                "R.1.TC1.04.F2_D",
                str(args.rans_best_csv),
                flow360_rans,
                reason,
                "AoA 35 uses the 20k F2_D continuation through the best-available selection CSV.",
            )
        )

    flow360_hrles, reason = load_flow360_hrles(args.flow360_hrles_fm)
    if flow360_hrles is None:
        messages.append(reason)
    else:
        curves.append({"label": "Flow360 HRLES", "data": flow360_hrles})
        first = flow360_hrles.iloc[0]
        metadata.append(
            metadata_row(
                "Flow360 HRLES",
                "local HRLES submission FM.dat",
                "004_FlexCompute_Flow360",
                "004_TC1_H_01",
                "HRLES/DDES",
                str(first.get("zone", "R.1.TC1.04.F2_D HRLES/DDES")),
                str(args.flow360_hrles_fm),
                flow360_hrles,
                reason,
                "Rows are means over the final 3 convective times per the local FM.dat note.",
            )
        )

    all_rows = clean_rows(load_parsed_rows(args.parsed_rows_csv, args.hlpw_root))
    emb = all_rows[all_rows["participant"].str.contains("Embraer|EMB", case=False, na=False)].copy()
    if emb.empty:
        messages.append("No Embraer rows found in parsed HLPW6 FM data.")
        return curves, metadata, messages

    emb_rans, reason = select_best_group(emb, "embraer_rans")
    if emb_rans is None:
        messages.append(reason)
    else:
        curves.append({"label": "Embraer RANS", "data": emb_rans})
        first = emb_rans.iloc[0]
        metadata.append(
            metadata_row(
                "Embraer RANS",
                "HLPW6-TC1 parsed FM.dat",
                str(first["participant"]),
                str(first["dataset"]),
                "RANS",
                str(first["zone"]),
                str(first["path"]),
                emb_rans,
                reason,
                "Selected from Embraer TC1_R metadata; no Pointwise claim is made unless in the zone name.",
            )
        )

    emb_srs, reason = select_best_group(emb, "embraer_srs")
    if emb_srs is None:
        messages.append(reason)
    else:
        first = emb_srs.iloc[0]
        participant = str(first["participant"])
        dataset = str(first["dataset"])
        if "027_Embraer_Flow360" in participant and "TC1_S" in dataset:
            label = "Embraer HRLES"
            method = "DDES"
            notes = "Submission README identifies 027_TC1_S_01 as Standard DDES with SA-Neg."
        elif "ScaLES" in participant:
            label = "Embraer HRLES"
            method = "SRS/ScaLES"
            notes = "Submission metadata identifies this as ScaLES scale-resolving data."
        else:
            label = "Embraer HRLES"
            method = "SRS/Hybrid"
            notes = "Selected from TC1_S metadata; label kept generic because no TC1_H dataset was present."
        curves.append({"label": label, "data": emb_srs})
        metadata.append(
            metadata_row(
                label,
                "HLPW6-TC1 parsed FM.dat",
                participant,
                dataset,
                method,
                str(first["zone"]),
                str(first["path"]),
                emb_srs,
                reason,
                notes,
            )
        )

    return curves, metadata, messages


def write_metadata(rows: list[dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "label_used_in_plot",
        "source",
        "participant",
        "dataset",
        "method",
        "zone",
        "path",
        "alpha_values_available",
        "n_values",
        "cl_at_35",
        "cd_at_35",
        "cmy_at_35",
        "reason_selected",
        "notes",
    ]
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot Flow360 RANS/HRLES against Embraer RANS/HRLES/SRS FM.dat curves."
    )
    parser.add_argument("--hlpw-root", type=Path, default=HLPW_ROOT)
    parser.add_argument("--parsed-rows-csv", type=Path, default=DEFAULT_PARSED_ROWS)
    parser.add_argument("--rans-best-csv", type=Path, default=DEFAULT_RANS_BEST)
    parser.add_argument("--flow360-hrles-fm", type=Path, default=DEFAULT_FLOW360_HRLES_FM)
    parser.add_argument("--output", type=Path, default=DEFAULT_PLOT)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA)
    parser.add_argument(
        "--hrles-ddes-only",
        action="store_true",
        help="Only plot Flow360 HRLES/DDES and Embraer DDES/SRS curves.",
    )
    parser.add_argument(
        "--include-flow360-rans-only",
        action="store_true",
        help="Plot Flow360 RANS plus HRLES/DDES/SRS curves, excluding Embraer RANS.",
    )
    parser.add_argument(
        "--separate-plots",
        action="store_true",
        help="Write separate CL, CD, and CMy plots for the selected curves.",
    )
    parser.add_argument(
        "--separate-prefix",
        type=Path,
        default=DEFAULT_SEPARATE_PREFIX,
        help="Output filename prefix for --separate-plots.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    curves, metadata, messages = build_curves(args)
    if not curves:
        print("No usable curves were found; no plot written.")
        for message in messages:
            print(f"WARNING: {message}")
        return 1

    title = "Flow360 vs Embraer: RANS and HRLES/DDES comparison"
    if args.hrles_ddes_only:
        curves = [curve for curve in curves if "RANS" not in str(curve["label"]).upper()]
        metadata = [row for row in metadata if "RANS" not in str(row["label_used_in_plot"]).upper()]
        title = "Flow360 vs Embraer: HRLES/DDES comparison"
        if args.output == DEFAULT_PLOT:
            args.output = DEFAULT_HRLES_ONLY_PLOT
        if args.metadata == DEFAULT_METADATA:
            args.metadata = DEFAULT_HRLES_ONLY_METADATA
        if not curves:
            print("No HRLES/DDES/SRS curves were found; no plot written.")
            for message in messages:
                print(f"WARNING: {message}")
            return 1
    elif args.include_flow360_rans_only:
        curves = [
            curve
            for curve in curves
            if str(curve["label"]) == "Flow360 RANS" or "RANS" not in str(curve["label"]).upper()
        ]
        metadata = [
            row
            for row in metadata
            if str(row["label_used_in_plot"]) == "Flow360 RANS"
            or "RANS" not in str(row["label_used_in_plot"]).upper()
        ]
        title = "Flow360 RANS/HRLES vs Embraer HRLES comparison"
        if args.output == DEFAULT_PLOT:
            args.output = DEFAULT_OUR_RANS_HRLES_PLOT
        if args.metadata == DEFAULT_METADATA:
            args.metadata = DEFAULT_OUR_RANS_HRLES_METADATA
        if not curves:
            print("No Flow360 RANS or HRLES/DDES/SRS curves were found; no plot written.")
            for message in messages:
                print(f"WARNING: {message}")
            return 1

    make_plot(curves, args.output, title)
    separate_paths: list[Path] = []
    if args.separate_plots:
        separate_paths = make_separate_plots(curves, args.separate_prefix)
    write_metadata(metadata, args.metadata)

    emb_folders = sorted(
        str(path)
        for path in args.hlpw_root.glob("*")
        if path.is_dir() and re.search(r"embraer|emb", path.name, flags=re.IGNORECASE)
    )
    emb_fm = sorted(
        str(path)
        for path in args.hlpw_root.rglob("FM.dat")
        if re.search(r"embraer|emb", str(path), re.I)
    )

    print("Embraer folders found:")
    for item in emb_folders:
        print(f"  {item}")
    print("Embraer FM.dat files found:")
    for item in emb_fm:
        print(f"  {item}")
    print("Selected curves:")
    for row in metadata:
        print(
            f"  {row['label_used_in_plot']}: {row['participant']} / {row['dataset']} / "
            f"{row['zone']} ({row['reason_selected']})"
        )
    if messages:
        print("Warnings / missing data:")
        for message in messages:
            print(f"  {message}")
    else:
        print("Warnings / missing data: none")
    print(f"Output plot: {args.output}")
    if separate_paths:
        print("Separate plots:")
        for path in separate_paths:
            print(f"  {path}")
    print(f"Metadata CSV: {args.metadata}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
