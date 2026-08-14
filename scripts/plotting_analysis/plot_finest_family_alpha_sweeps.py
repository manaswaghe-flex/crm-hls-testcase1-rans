#!/usr/bin/env python3
"""Plot best-available alpha sweeps for the finest mesh in each grid family."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from cmy_normalization import correction_metadata, correct_cmy_columns  # noqa: E402
from common_paths import DATA_DIR, OUTPUTS_DIR  # noqa: E402

DEFAULT_REGISTRY = DATA_DIR / "processed" / "case_registry.csv"
DEFAULT_FORCE_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
DEFAULT_OUTPUT_DIR = OUTPUTS_DIR / "lift_coefficients"

COEFFICIENTS = ("CL", "CD", "CMy")
AOA_VALUES = (10.0, 15.0, 20.0, 25.0, 30.0, 35.0)

FINEST_GRIDS = {
    "1": {
        "grid_id": "3f",
        "family_name": "R.1.TC1.01",
        "node_count": 134_413_941,
        "color": "#2673b8",
        "marker": "o",
        "linestyle": "-",
    },
    "2": {
        "grid_id": "4f",
        "family_name": "R.2.TC1.02",
        "node_count": 106_917_219,
        "color": "#e07a25",
        "marker": "s",
        "linestyle": "--",
    },
    "3": {
        "grid_id": "F1_D",
        "family_name": "R.1.TC1.03",
        "node_count": 180_918_004,
        "color": "#27854a",
        "marker": "^",
        "linestyle": "-.",
    },
    "4": {
        "grid_id": "F2_D",
        "family_name": "R.1.TC1.04",
        "node_count": 164_250_168,
        "color": "#bd3b42",
        "marker": "D",
        "linestyle": ":",
    },
}

OUTPUT_NAMES = {
    "CL": "cl_vs_aoa_finest_meshes_best_available",
    "CD": "cd_vs_aoa_finest_meshes_best_available",
    "CMy": "cmy_vs_aoa_finest_meshes_best_available",
}

Y_LABELS = {
    "CL": "Lift coefficient, $C_L$",
    "CD": "Drag coefficient, $C_D$",
    "CMy": "Pitching-moment coefficient, $C_{M_y}$",
}

SELECTION_COLUMNS = [
    "family",
    "family_label",
    "grid_id",
    "node_count",
    "aoa_deg",
    "selected_case_name",
    "selected_case_id",
    "source_csv",
    "source_rows",
    "raw_final_pseudo_step",
    "cumulative_final_pseudo_step",
    "selection_status",
    "selection_reason",
    "rejected_cases",
    "CL_final",
    "CD_final",
    "CMy_final",
    *correction_metadata().keys(),
]


@dataclass(frozen=True)
class Candidate:
    registry_row: dict[str, str]
    history: pd.DataFrame
    source_csv: Path
    raw_final_step: float
    chain_names: tuple[str, ...]
    cumulative_final_step: float
    valid: bool
    validity_reason: str

    @property
    def case_name(self) -> str:
        return self.registry_row["case_name"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Select the best valid local force result at each AoA and plot the "
            "finest grid from all four CRM-HL grid families."
        )
    )
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--force-dir", type=Path, default=DEFAULT_FORCE_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--quality-csv",
        type=Path,
        help=(
            "Latest continuation quality audit. When omitted, the newest "
            "outputs/convergence/icc/**/latest_result_quality.csv is used."
        ),
    )
    return parser.parse_args()


def resolve(path: Path) -> Path:
    path = path.expanduser()
    return path if path.is_absolute() else (REPO_ROOT / path).resolve()


def newest_quality_csv() -> Path | None:
    candidates = list(
        (REPO_ROOT / "outputs" / "convergence" / "icc").glob("**/latest_result_quality.csv")
    )
    return max(candidates, key=lambda path: path.stat().st_mtime) if candidates else None


def load_quality_decisions(path: Path | None) -> dict[str, dict[str, str]]:
    if path is None:
        print("WARNING: no continuation quality CSV found; using history completeness only")
        return {}
    if not path.is_file():
        raise FileNotFoundError(f"Continuation quality CSV not found: {path}")

    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    decisions = {row["attempted_case_name"]: row for row in rows if row.get("attempted_case_name")}
    print(f"Using continuation quality decisions from: {relative(path)}")
    return decisions


def load_registry(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Case registry not found: {path}")
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    required = {
        "case_name",
        "case_id",
        "parent_case_id",
        "family",
        "grid_id",
        "aoa_deg",
    }
    missing = required.difference(rows[0] if rows else {})
    if missing:
        raise ValueError(f"Registry is missing columns: {sorted(missing)}")
    names = [row["case_name"] for row in rows]
    if len(names) != len(set(names)):
        raise ValueError("Registry contains duplicate case names")
    return rows


def same_point(row: dict[str, str], family: str, grid_id: str, aoa: float) -> bool:
    try:
        row_aoa = float(row["aoa_deg"])
    except (KeyError, TypeError, ValueError):
        return False
    return (
        row.get("family") == family and row.get("grid_id") == grid_id and math.isclose(row_aoa, aoa)
    )


def read_history(path: Path) -> pd.DataFrame:
    history = correct_cmy_columns(
        pd.read_csv(path),
        source_is_raw=True,
        add_metadata=False,
    )
    required = {"pseudo_step", *COEFFICIENTS}
    missing = required.difference(history.columns)
    if missing:
        raise ValueError(f"{path} is missing columns: {sorted(missing)}")
    clean = history[["pseudo_step", *COEFFICIENTS]].copy()
    for column in clean.columns:
        clean[column] = pd.to_numeric(clean[column], errors="coerce")
    clean = clean.dropna(subset=["pseudo_step"]).sort_values("pseudo_step")
    clean = clean.drop_duplicates(subset=["pseudo_step"], keep="last")
    if clean.empty:
        raise ValueError(f"No force history rows in {path}")
    if not all(math.isfinite(float(clean[column].dropna().iloc[-1])) for column in COEFFICIENTS):
        raise ValueError(f"No finite final force coefficients in {path}")
    return clean.reset_index(drop=True)


def registry_chain(
    selected: dict[str, str],
    by_name: dict[str, dict[str, str]],
    id_to_name: dict[str, str],
) -> list[dict[str, str]]:
    family = selected["family"]
    grid_id = selected["grid_id"]
    aoa = float(selected["aoa_deg"])
    chain: list[dict[str, str]] = []
    seen: set[str] = set()
    current = selected
    while current["case_name"] not in seen:
        seen.add(current["case_name"])
        chain.append(current)
        parent_name = id_to_name.get(current.get("parent_case_id", ""), "")
        parent = by_name.get(parent_name)
        if parent is None or not same_point(parent, family, grid_id, aoa):
            break
        current = parent
    chain.reverse()
    return chain


def cumulative_final_step(
    chain: list[dict[str, str]],
    histories: dict[str, pd.DataFrame],
) -> tuple[tuple[str, ...], float]:
    names: list[str] = []
    previous_final: float | None = None
    for row in chain:
        name = row["case_name"]
        history = histories.get(name)
        if history is None:
            continue
        first = float(history["pseudo_step"].iloc[0])
        raw_final = float(history["pseudo_step"].iloc[-1])
        offset = (
            0.0
            if previous_final is None or first > previous_final
            else previous_final + 1.0 - first
        )
        previous_final = raw_final + offset
        names.append(name)
    if previous_final is None:
        raise ValueError("No local histories available in candidate chain")
    return tuple(names), previous_final


def candidate_validity(
    row: dict[str, str],
    history: pd.DataFrame,
    chain_names: tuple[str, ...],
    quality: dict[str, dict[str, str]],
) -> tuple[bool, str]:
    name = row["case_name"]
    decision = quality.get(name)
    if decision is not None:
        is_valid = str(decision.get("attempted_child_valid_for_icc", "")).lower() == "true"
        classification = decision.get("quality_classification", "quality audit")
        reason = decision.get("selection_reason", "")
        return is_valid, f"{classification}: {reason}".rstrip(": ")

    raw_final = float(history["pseudo_step"].iloc[-1])
    is_continuation = len(chain_names) > 1
    minimum_step = 9_990.0 if is_continuation else 1_990.0
    if raw_final < minimum_step:
        return False, (
            f"incomplete local history: final raw pseudo step {raw_final:g} " f"< {minimum_step:g}"
        )
    return True, "complete local force history"


def build_candidates(
    rows: list[dict[str, str]],
    force_dir: Path,
    quality: dict[str, dict[str, str]],
) -> dict[tuple[str, float], list[Candidate]]:
    by_name = {row["case_name"]: row for row in rows}
    id_to_name = {row["case_id"]: row["case_name"] for row in rows if row.get("case_id")}
    histories: dict[str, pd.DataFrame] = {}
    source_paths: dict[str, Path] = {}
    finest_rows: list[dict[str, str]] = []

    for row in rows:
        family = row.get("family", "")
        metadata = FINEST_GRIDS.get(family)
        if metadata is None or row.get("grid_id") != metadata["grid_id"]:
            continue
        try:
            aoa = float(row["aoa_deg"])
        except (TypeError, ValueError):
            continue
        if aoa not in AOA_VALUES:
            continue
        path = force_dir / f"{row['case_name']}_total_forces.csv"
        if not path.is_file():
            continue
        histories[row["case_name"]] = read_history(path)
        source_paths[row["case_name"]] = path
        finest_rows.append(row)

    grouped: dict[tuple[str, float], list[Candidate]] = {}
    for row in finest_rows:
        name = row["case_name"]
        history = histories[name]
        chain = registry_chain(row, by_name, id_to_name)
        chain_names, cumulative_step = cumulative_final_step(chain, histories)
        valid, reason = candidate_validity(row, history, chain_names, quality)
        candidate = Candidate(
            registry_row=row,
            history=history,
            source_csv=source_paths[name],
            raw_final_step=float(history["pseudo_step"].iloc[-1]),
            chain_names=chain_names,
            cumulative_final_step=cumulative_step,
            valid=valid,
            validity_reason=reason,
        )
        grouped.setdefault((row["family"], float(row["aoa_deg"])), []).append(candidate)
    return grouped


def final_value(candidate: Candidate, coefficient: str) -> float:
    values = candidate.history[coefficient].dropna()
    if values.empty:
        raise ValueError(f"No finite {coefficient} values for {candidate.case_name}")
    return float(values.iloc[-1])


def select_best(grouped: dict[tuple[str, float], list[Candidate]]) -> list[dict[str, object]]:
    selections: list[dict[str, object]] = []
    for family, metadata in FINEST_GRIDS.items():
        for aoa in AOA_VALUES:
            candidates = grouped.get((family, aoa), [])
            if not candidates:
                raise ValueError(
                    f"No local force result for family {family} / "
                    f"{metadata['grid_id']} at AoA {aoa:g}"
                )
            valid = [candidate for candidate in candidates if candidate.valid]
            if not valid:
                details = "; ".join(
                    f"{candidate.case_name}: {candidate.validity_reason}"
                    for candidate in candidates
                )
                raise ValueError(f"No valid result for family {family} at AoA {aoa:g}: {details}")

            selected = max(
                valid,
                key=lambda candidate: (
                    candidate.cumulative_final_step,
                    len(candidate.chain_names),
                    candidate.raw_final_step,
                    candidate.case_name,
                ),
            )
            rejected = sorted(
                (
                    f"{candidate.case_name} [{candidate.validity_reason}]"
                    for candidate in candidates
                    if not candidate.valid
                )
            )
            is_baseline = len(selected.chain_names) == 1
            status = (
                "baseline fallback"
                if is_baseline and rejected
                else ("baseline" if is_baseline else "best valid continuation")
            )
            reason = (
                f"selected deepest valid local chain through cumulative pseudo step "
                f"{selected.cumulative_final_step:g}"
            )
            if rejected:
                reason += "; rejected incomplete/error continuation(s)"

            selections.append(
                {
                    "family": family,
                    "family_label": f"{metadata['family_name']} / {metadata['grid_id']}",
                    "grid_id": metadata["grid_id"],
                    "node_count": metadata["node_count"],
                    "aoa_deg": int(aoa),
                    "selected_case_name": selected.case_name,
                    "selected_case_id": selected.registry_row.get("case_id", ""),
                    "source_csv": relative(selected.source_csv),
                    "source_rows": len(selected.history),
                    "raw_final_pseudo_step": format_number(selected.raw_final_step),
                    "cumulative_final_pseudo_step": format_number(selected.cumulative_final_step),
                    "selection_status": status,
                    "selection_reason": reason,
                    "rejected_cases": "; ".join(rejected),
                    "CL_final": final_value(selected, "CL"),
                    "CD_final": final_value(selected, "CD"),
                    "CMy_final": final_value(selected, "CMy"),
                    **correction_metadata(),
                }
            )
    return selections


def write_selections(rows: list[dict[str, object]], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    full_path = output_dir / "force_vs_aoa_finest_meshes_best_available_selection.csv"
    with full_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SELECTION_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    legacy_path = output_dir / "cl_vs_aoa_finest_meshes_best_available_selection.csv"
    legacy_columns = [
        "family_label",
        "aoa_deg",
        "selected_case_name",
        "source_csv",
        "CL_final",
        "selection_status",
        "selection_reason",
    ]
    with legacy_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=legacy_columns)
        writer.writeheader()
        writer.writerows({column: row[column] for column in legacy_columns} for row in rows)
    return full_path, legacy_path


def plot_coefficient(rows: list[dict[str, object]], coefficient: str, output_dir: Path) -> None:
    frame = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(10.8, 6.6))
    for family, metadata in FINEST_GRIDS.items():
        group = frame[frame["family"].eq(family)].sort_values("aoa_deg")
        node_count = int(metadata["node_count"])
        label = (
            f"{metadata['family_name']} / {metadata['grid_id']} "
            f"({node_count / 1_000_000:.1f}M nodes)"
        )
        ax.plot(
            group["aoa_deg"],
            group[f"{coefficient}_final"],
            color=metadata["color"],
            marker=metadata["marker"],
            linestyle=metadata["linestyle"],
            linewidth=2.2,
            markersize=7,
            markerfacecolor="white",
            markeredgewidth=1.6,
            label=label,
        )

    ax.set_xlabel(r"Angle of attack, $\alpha$ [deg]")
    ax.set_ylabel(Y_LABELS[coefficient])
    ax.set_title("CRM-HL Test Case 1: Finest-Grid Alpha Sweep\nBest Available Valid Result")
    ax.set_xticks(AOA_VALUES)
    ax.set_xlim(min(AOA_VALUES) - 1.0, max(AOA_VALUES) + 1.0)
    ax.grid(True, color="#c8cdd3", linewidth=0.8, alpha=0.65)
    ax.set_axisbelow(True)
    ax.legend(loc="best", frameon=True, fontsize=9)
    for spine in ax.spines.values():
        spine.set_color("#5f6770")

    fig.tight_layout()
    stem = OUTPUT_NAMES[coefficient]
    png_path = output_dir / f"{stem}.png"
    pdf_path = output_dir / f"{stem}.pdf"
    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {relative(png_path)}")
    print(f"Wrote {relative(pdf_path)}")


def print_summary(rows: list[dict[str, object]]) -> None:
    print()
    print("Selected best-available cases")
    print(
        f"{'family/grid':<22} {'AoA':>4} {'cum step':>10} " f"{'CL':>9} {'CD':>9} {'CMy':>10}  case"
    )
    for row in rows:
        print(
            f"{row['family_label']:<22} {int(row['aoa_deg']):4d} "
            f"{int(row['cumulative_final_pseudo_step']):10d} "
            f"{float(row['CL_final']):9.5f} {float(row['CD_final']):9.5f} "
            f"{float(row['CMy_final']):10.5f}  {row['selected_case_name']}"
        )
    fallback_rows = [row for row in rows if row["rejected_cases"]]
    print()
    print(
        f"Selected {len(rows)} points; {len(fallback_rows)} point(s) rejected at "
        "least one incomplete/error continuation and used the latest valid parent."
    )


def format_number(value: float) -> int | float:
    return int(value) if value.is_integer() else value


def relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def main() -> int:
    args = parse_args()
    registry_path = resolve(args.registry)
    force_dir = resolve(args.force_dir)
    output_dir = resolve(args.output_dir)
    quality_path = resolve(args.quality_csv) if args.quality_csv else newest_quality_csv()

    rows = load_registry(registry_path)
    quality = load_quality_decisions(quality_path)
    grouped = build_candidates(rows, force_dir, quality)
    selections = select_best(grouped)
    full_csv, legacy_csv = write_selections(selections, output_dir)
    for coefficient in COEFFICIENTS:
        plot_coefficient(selections, coefficient, output_dir)

    print(f"Wrote {relative(full_csv)}")
    print(f"Wrote {relative(legacy_csv)}")
    print_summary(selections)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
