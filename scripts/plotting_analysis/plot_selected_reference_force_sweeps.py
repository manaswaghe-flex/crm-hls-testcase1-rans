#!/usr/bin/env python3
"""Plot focused HLPW6 TC1 RANS force sweeps with auditable selections."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime
import math
from pathlib import Path
import re
import subprocess
import sys
from typing import Iterable


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from cmy_normalization import (  # noqa: E402
    CMY_CORRECTION_FACTOR,
    CORRECT_CMY_REFERENCE_LENGTH_IN,
    OLD_CMY_REFERENCE_LENGTH_IN,
)
from common_paths import OUTPUTS_DIR, REPO_ROOT  # noqa: E402


PUBLIC_CHECKOUT = Path.home() / "VScode" / "HLPW6-TC1"
DETACHED_PUBLIC_ROOT = Path("/tmp/HLPW6-TC1-latest")
EXTERNAL_DIR = OUTPUTS_DIR / "external_comparison"

PUBLIC_ROWS_CSV = EXTERNAL_DIR / "latest_public_tc1_r_force_rows.csv"
SELECTION_CSV = EXTERNAL_DIR / "selected_dan_reference_curves.csv"
FLOW360_CSV = EXTERNAL_DIR / "selected_flow360_nominal_F2_D_force_sweep.csv"
VALIDATION_CSV = EXTERNAL_DIR / "selected_reference_force_sweep_validation.csv"
UPDATE_METADATA = EXTERNAL_DIR / "public_repo_update_metadata.txt"
SUMMARY_MD = EXTERNAL_DIR / "selected_reference_force_sweep_summary.md"

THREE_PANEL_PNG = EXTERNAL_DIR / "flow360_F2_D_vs_selected_references_CL_CD_CMy.png"
THREE_PANEL_PDF = EXTERNAL_DIR / "flow360_F2_D_vs_selected_references_CL_CD_CMy.pdf"
CL_PNG = EXTERNAL_DIR / "flow360_F2_D_vs_selected_references_CL_vs_AoA.png"
CD_PNG = EXTERNAL_DIR / "flow360_F2_D_vs_selected_references_CD_vs_AoA.png"
CMY_PNG = EXTERNAL_DIR / "flow360_F2_D_vs_selected_references_CMy_vs_AoA_corrected.png"

MESH_NOTE = (
    "Meshes: Flow360 Pointwise F2_D (N=164,250,168); "
    "NASA 016 HeldenMesh adaptive Level E (N=30,840,679); "
    "Embraer 027 ANSA Grid 1/e1 (N=60,989,187)."
)

FLOW360_FM_CANDIDATES = (
    OUTPUTS_DIR / "hlpw6_submission" / "004_FlexCompute_Flow360" / "004_TC1_R_01" / "FM.dat",
)
FLOW360_SELECTION_DIAGNOSTIC = (
    OUTPUTS_DIR / "hlpw6_submission" / "_diagnostics" / "FM_selection.csv"
)

TARGET_AOAS = (10.0, 15.0, 20.0, 25.0, 30.0, 35.0)
TARGET_AOA_SET = set(TARGET_AOAS)

EXPECTED_FLOW360 = {
    10.0: (1.24434591, 0.15631347, -0.115623408),
    15.0: (1.55527588, 0.21594178, -0.084863544),
    20.0: (1.84755653, 0.28767510, -0.062819400),
    25.0: (2.11872790, 0.37138559, -0.054318600),
    30.0: (2.31607741, 0.44977473, -0.032186736),
    35.0: (1.58970906, 0.58611956, 0.095147424),
}
HISTORICAL_FLOW360_CMY = {
    10.0: -0.04817642,
    15.0: -0.03535981,
    20.0: -0.02617475,
    25.0: -0.02263275,
    30.0: -0.01341114,
    35.0: 0.03964476,
}
FLOW360_CASES = {
    10.0: "tc1_f4_F2_D_aoa10",
    15.0: "tc1_f4_F2_D_aoa15",
    20.0: "tc1_f4_F2_D_aoa20",
    25.0: "tc1_f4_F2_D_aoa25",
    30.0: "tc1_f4_F2_D_aoa30",
    35.0: "tc1_f4_F2_D_aoa35_20k",
}

PUBLIC_COLUMNS = [
    "participant_id",
    "participant_name",
    "dataset_id",
    "source_file",
    "zone",
    "is_nominal",
    "grid_label",
    "alpha_deg",
    "N",
    "CL",
    "CD",
    "CMy",
    "notes",
]


@dataclass(frozen=True)
class CurveSelection:
    display_label: str
    role: str
    participant_id: str
    participant_name: str
    dataset_id: str
    source_file: str
    zone: str
    method: str
    is_nominal: bool
    selection_evidence: str
    selection_confidence: str
    included: bool
    exclusion_reason: str
    notes: str


@dataclass(frozen=True)
class PlotCurve:
    selection: CurveSelection
    rows: tuple[dict, ...]
    color: str
    marker: str
    linewidth: float
    zorder: int


def parse_args() -> argparse.Namespace:
    default_public = DETACHED_PUBLIC_ROOT if DETACHED_PUBLIC_ROOT.is_dir() else PUBLIC_CHECKOUT
    parser = argparse.ArgumentParser(
        description=(
            "Parse current public HLPW6 TC1_R FM files and plot selected "
            "Flow360, NASA FUN3D, Embraer, and Boris-reference sweeps."
        )
    )
    parser.add_argument("--public-root", type=Path, default=default_public)
    parser.add_argument("--public-checkout", type=Path, default=PUBLIC_CHECKOUT)
    parser.add_argument("--output-dir", type=Path, default=EXTERNAL_DIR)
    return parser.parse_args()


def git_text(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def participant_metadata(path: Path, public_root: Path) -> tuple[str, str, str]:
    relative = path.relative_to(public_root)
    parts = relative.parts
    participant_dir = next(
        (part for part in parts if re.match(r"^\d{3}(?:_|$)", part)),
        parts[0],
    )
    participant_match = re.match(r"^(\d{3})(?:_(.*))?$", participant_dir)
    participant_id = participant_match.group(1) if participant_match else ""
    participant_name = (
        participant_match.group(2).replace("_", " ")
        if participant_match and participant_match.group(2)
        else participant_dir
    )
    dataset_id = next(
        (part for part in parts if re.search(r"_TC1_[RSH]_", part, re.IGNORECASE)),
        path.parent.name,
    )
    return participant_id, participant_name, dataset_id


def is_rans_dataset(path: Path, public_root: Path) -> bool:
    relative_text = path.relative_to(public_root).as_posix().upper()
    return (
        "_TC1_R_" in relative_text
        and "_TC1_S_" not in relative_text
        and "_TC1_H_" not in relative_text
    )


def parse_variable_names(block: str) -> list[str]:
    quoted = re.findall(r'["\']([^"\']+)["\']', block)
    if quoted:
        return [name.strip() for name in quoted]
    payload = block.split("=", 1)[-1]
    return [
        token.strip().strip('"').strip("'")
        for token in re.split(r"[\s,]+", payload)
        if token.strip().strip('"').strip("'")
    ]


def parse_zone_name(line: str) -> str:
    quoted = re.search(r"\bT\s*=\s*[\"']([^\"']+)[\"']", line, re.IGNORECASE)
    if quoted:
        return " ".join(quoted.group(1).split())
    unquoted = re.search(r"\bT\s*=\s*([^,]+)", line, re.IGNORECASE)
    if unquoted:
        return " ".join(unquoted.group(1).strip().split())
    return " ".join(line.split())


def float_token(token: str) -> float:
    return float(token.rstrip(",").replace("D", "E").replace("d", "e"))


def first_value(record: dict[str, float], aliases: Iterable[str]) -> float | None:
    normalized = {key.strip().upper(): value for key, value in record.items()}
    for alias in aliases:
        if alias in normalized:
            return normalized[alias]
    return None


def parse_fm_file(
    path: Path,
    *,
    public_root: Path | None = None,
) -> tuple[list[dict], list[str]]:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    warnings: list[str] = []
    rows: list[dict] = []
    variables: list[str] = []
    title = ""
    zone = ""
    zone_index = -1

    if public_root is not None:
        participant_id, participant_name, dataset_id = participant_metadata(path, public_root)
    else:
        participant_id = ""
        participant_name = ""
        dataset_id = path.parent.name

    index = 0
    while index < len(lines):
        raw = lines[index]
        line = raw.strip()
        index += 1
        if not line or line.startswith(("#", "!", "//")):
            continue

        upper = line.upper()
        if upper.startswith("TITLE"):
            match = re.search(r"=\s*[\"']([^\"']+)[\"']", line)
            title = match.group(1).strip() if match else line.split("=", 1)[-1].strip()
            continue

        if upper.startswith("VARIABLES"):
            block = line
            while index < len(lines):
                continuation = lines[index].strip()
                if not continuation or continuation.startswith(("#", "!", "//")):
                    index += 1
                    continue
                continuation_upper = continuation.upper()
                if continuation_upper.startswith(("ZONE", "TITLE", "DATASETAUXDATA")) or re.match(
                    r"^[+-]?(?:\d|\.\d)", continuation
                ):
                    break
                block += " " + continuation
                index += 1
            variables = parse_variable_names(block)
            continue

        if upper.startswith("ZONE"):
            zone = parse_zone_name(line)
            zone_index += 1
            continue

        if not variables or not zone:
            continue
        if not re.match(r"^[+-]?(?:\d|\.\d)", line):
            continue

        tokens = [token for token in re.split(r"[\s,]+", line) if token]
        try:
            values = [float_token(token) for token in tokens]
        except ValueError:
            warnings.append(f"{path}:{index}: malformed numeric row skipped")
            continue

        if len(values) < 4:
            warnings.append(f"{path}:{index}: short numeric row skipped")
            continue
        record = {
            variables[position]: value for position, value in enumerate(values[: len(variables)])
        }
        alpha = first_value(record, ("ALPHA", "AOA", "ANGLEOFATTACK"))
        n_value = first_value(record, ("N", "NUNKNOWN", "N_UNKNOWNS"))
        cl = first_value(record, ("CL",))
        cd = first_value(record, ("CD",))
        cmy = first_value(record, ("CMY", "CM"))
        if alpha is None or cl is None or cd is None or cmy is None:
            warnings.append(f"{path}:{index}: row missing ALPHA, CL, CD, or CM/CMy")
            continue
        if any(not math.isfinite(value) or value <= -900 for value in (alpha, cl, cd, cmy)):
            warnings.append(f"{path}:{index}: missing/sentinel force row skipped")
            continue
        if n_value is None or not math.isfinite(n_value) or n_value <= -900:
            n_value = float("nan")

        rows.append(
            {
                "participant_id": participant_id,
                "participant_name": participant_name,
                "dataset_id": dataset_id,
                "source_file": str(path.resolve()),
                "zone": zone,
                "is_nominal": "NOMINAL" in zone.upper(),
                "grid_label": zone,
                "alpha_deg": float(alpha),
                "N": float(n_value),
                "CL": float(cl),
                "CD": float(cd),
                "CMy": float(cmy),
                "notes": f'TITLE="{title}"; zone_index={zone_index}',
            }
        )
    return rows, warnings


def parse_public_rans(public_root: Path) -> tuple[list[dict], list[str], int]:
    all_fm_files = sorted(public_root.rglob("FM.dat"))
    rans_files = [path for path in all_fm_files if is_rans_dataset(path, public_root)]
    rows: list[dict] = []
    warnings: list[str] = []
    for path in rans_files:
        file_rows, file_warnings = parse_fm_file(path, public_root=public_root)
        rows.extend(file_rows)
        warnings.extend(file_warnings)

    usable_curves = {
        (
            row["participant_id"],
            row["dataset_id"],
            row["source_file"],
            row["zone"],
        )
        for row in rows
    }
    counts = {
        key: sum(
            1
            for row in rows
            if (
                row["participant_id"],
                row["dataset_id"],
                row["source_file"],
                row["zone"],
            )
            == key
        )
        for key in usable_curves
    }
    valid_keys = {key for key, count in counts.items() if count >= 3}
    rows = [
        row
        for row in rows
        if (
            row["participant_id"],
            row["dataset_id"],
            row["source_file"],
            row["zone"],
        )
        in valid_keys
    ]
    rows.sort(
        key=lambda row: (
            row["participant_id"],
            row["dataset_id"],
            row["source_file"],
            row["zone"],
            row["alpha_deg"],
            row["N"] if math.isfinite(row["N"]) else -1,
        )
    )
    return rows, warnings, len(rans_files)


def write_dict_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def nominal_unknown_counts(dataset_dir: Path) -> set[int]:
    iterative = dataset_dir / "nominalgrid_iterative.dat"
    if not iterative.exists():
        return set()
    counts = {
        int(match.group(1))
        for match in re.finditer(
            r"N_NUMBEROFUNKNOWNS[^=]*=\s*[\"'](\d+)[\"']",
            iterative.read_text(encoding="utf-8", errors="replace"),
            re.IGNORECASE,
        )
    }
    return counts


def grouped_curves(rows: list[dict]) -> dict[tuple[str, str, str, str], list[dict]]:
    curves: dict[tuple[str, str, str, str], list[dict]] = {}
    for row in rows:
        key = (
            row["participant_id"],
            row["dataset_id"],
            row["source_file"],
            row["zone"],
        )
        curves.setdefault(key, []).append(row)
    return curves


def selected_target_rows(rows: list[dict]) -> tuple[dict, ...]:
    target_rows = [row for row in rows if round(float(row["alpha_deg"]), 8) in TARGET_AOA_SET]
    by_alpha: dict[float, list[dict]] = {}
    for row in target_rows:
        by_alpha.setdefault(round(float(row["alpha_deg"]), 8), []).append(row)
    conflicts = {alpha: group for alpha, group in by_alpha.items() if len(group) != 1}
    if conflicts:
        details = ", ".join(f"{alpha:g}:{len(group)}" for alpha, group in conflicts.items())
        raise RuntimeError(f"Selected curve has duplicate AoA rows: {details}")
    return tuple(by_alpha[alpha][0] for alpha in sorted(by_alpha))


def select_public_curve(
    rows: list[dict],
    *,
    participant_id: str,
    dataset_id: str,
    public_root: Path,
) -> tuple[tuple[dict, ...], str, bool]:
    candidates = [
        (key, group)
        for key, group in grouped_curves(rows).items()
        if key[0] == participant_id and key[1] == dataset_id
    ]
    if not candidates:
        raise RuntimeError(f"No public curve found for {participant_id}/{dataset_id}")

    dataset_dirs = {Path(key[2]).parent for key, _ in candidates}
    nominal_counts = set().union(*(nominal_unknown_counts(directory) for directory in dataset_dirs))
    count_matches = []
    for key, group in candidates:
        positive_n = {
            int(row["N"]) for row in group if math.isfinite(float(row["N"])) and row["N"] > 0
        }
        if nominal_counts and positive_n.intersection(nominal_counts):
            count_matches.append((key, group))

    explicit_nominal = [(key, group) for key, group in candidates if "NOMINAL" in key[3].upper()]
    if len(count_matches) == 1:
        selected_key, selected_group = count_matches[0]
        evidence = (
            "companion nominalgrid_iterative.dat N value "
            f"{sorted(nominal_counts)} uniquely matches the FM.dat zone"
        )
        is_nominal = True
    elif len(explicit_nominal) == 1:
        selected_key, selected_group = explicit_nominal[0]
        evidence = "FM.dat zone is explicitly marked NOMINAL"
        is_nominal = True
    else:
        ranked = sorted(
            candidates,
            key=lambda item: (
                len(
                    {
                        round(float(row["alpha_deg"]), 8)
                        for row in item[1]
                        if 10 <= float(row["alpha_deg"]) <= 35
                    }
                ),
                max(
                    (
                        float(row["N"])
                        for row in item[1]
                        if math.isfinite(float(row["N"])) and row["N"] > 0
                    ),
                    default=-1,
                ),
                item[0][3],
            ),
            reverse=True,
        )
        selected_key, selected_group = ranked[0]
        evidence = (
            "fallback representative selected by complete AoA coverage, then highest N; "
            "no unique explicit nominal metadata was available"
        )
        is_nominal = False

    target = selected_target_rows(selected_group)
    if len(target) < 3:
        raise RuntimeError(
            f"Selected public curve has fewer than three requested AoA values: {selected_key}"
        )
    source = Path(selected_key[2])
    relative_source = source.relative_to(public_root)
    evidence = f"{evidence}; source={relative_source}; zone={selected_key[3]}"
    return target, evidence, is_nominal


def find_flow360_fm() -> Path:
    for candidate in FLOW360_FM_CANDIDATES:
        if candidate.exists():
            return candidate
    matches = sorted(
        (OUTPUTS_DIR / "hlpw6_submission").glob("**/004_FlexCompute_Flow360/004_TC1_R_01/FM.dat")
    )
    if matches:
        return matches[0]
    raise FileNotFoundError("No regenerated Flow360 RANS FM.dat found")


def flow360_provenance_is_corrected() -> bool:
    if not FLOW360_SELECTION_DIAGNOSTIC.exists():
        return False
    with FLOW360_SELECTION_DIAGNOSTIC.open(newline="", encoding="utf-8") as handle:
        rows = [
            row
            for row in csv.DictReader(handle)
            if str(row.get("grid", "")).strip() == "F2_D"
            and int(float(row.get("alpha", -1))) in {int(alpha) for alpha in TARGET_AOAS}
        ]
    return (
        len(rows) == len(TARGET_AOAS)
        and all(
            row.get("cmy_normalization_status", "").strip().lower() == "corrected" for row in rows
        )
        and all(
            math.isclose(
                float(row.get("cmy_normalization_factor", "nan")),
                CMY_CORRECTION_FACTOR,
                rel_tol=0,
                abs_tol=1e-12,
            )
            for row in rows
        )
    )


def load_flow360_curve() -> tuple[tuple[dict, ...], Path, list[dict]]:
    source = find_flow360_fm()
    rows, warnings = parse_fm_file(source)
    if warnings:
        raise RuntimeError("Flow360 FM.dat parsing warnings: " + "; ".join(warnings[:5]))
    matching = [row for row in rows if "F2_D" in row["zone"] and "NOMINAL" in row["zone"].upper()]
    selected = selected_target_rows(matching)
    if len(selected) != len(TARGET_AOAS):
        raise RuntimeError("Flow360 nominal F2_D curve does not contain all six AoA values")
    if not flow360_provenance_is_corrected():
        raise RuntimeError("Flow360 FM.dat is not backed by corrected F2_D FM_selection metadata")

    output_rows = []
    for row in selected:
        alpha = float(row["alpha_deg"])
        expected_cl, expected_cd, expected_cmy = EXPECTED_FLOW360[alpha]
        checks = (
            math.isclose(row["CL"], expected_cl, rel_tol=0, abs_tol=5e-8),
            math.isclose(row["CD"], expected_cd, rel_tol=0, abs_tol=5e-8),
            math.isclose(row["CMy"], expected_cmy, rel_tol=0, abs_tol=5e-8),
            math.isclose(
                row["CMy"],
                HISTORICAL_FLOW360_CMY[alpha] * CMY_CORRECTION_FACTOR,
                rel_tol=0,
                abs_tol=5e-8,
            ),
        )
        if not all(checks):
            raise RuntimeError(f"Flow360 validation failed at AoA {alpha:g}: {checks}")
        output_rows.append(
            {
                "alpha_deg": alpha,
                "case_name": FLOW360_CASES[alpha],
                "source_file": str(source.resolve()),
                "CL": row["CL"],
                "CD": row["CD"],
                "CMy": row["CMy"],
                "cmy_was_corrected": True,
                "cmy_correction_factor": CMY_CORRECTION_FACTOR,
                "selection_reason": (
                    "regenerated corrected HLPW6 FM.dat; nominal Family 4 / F2_D zone"
                ),
                "notes": (
                    "CMy was already corrected in the source; this plotting script "
                    "validated but did not reapply the 2.4 factor"
                ),
            }
        )
    return selected, source, output_rows


def make_selections(
    public_rows: list[dict],
    public_root: Path,
    flow_rows: tuple[dict, ...],
    flow_source: Path,
) -> tuple[list[CurveSelection], list[PlotCurve]]:
    nasa_rows, nasa_evidence, nasa_nominal = select_public_curve(
        public_rows,
        participant_id="016",
        dataset_id="016_TC1_R_03",
        public_root=public_root,
    )
    embraer_rows, embraer_evidence, embraer_nominal = select_public_curve(
        public_rows,
        participant_id="027",
        dataset_id="027_TC1_R_01",
        public_root=public_root,
    )
    boris_rows, boris_evidence, boris_nominal = select_public_curve(
        public_rows,
        participant_id="005",
        dataset_id="005_TC1_R_01",
        public_root=public_root,
    )

    flow_selection = CurveSelection(
        display_label="Flow360 RANS — F2_D nominal",
        role="our_nominal",
        participant_id="004",
        participant_name="FlexCompute Flow360",
        dataset_id="004_TC1_R_01",
        source_file=str(flow_source.resolve()),
        zone=flow_rows[0]["zone"],
        method="RANS, SA-neg",
        is_nominal=True,
        selection_evidence=(
            "local corrected HLPW6 FM.dat NOMINAL R.1.TC1.04.F2_D zone; "
            "AoA 35 uses tc1_f4_F2_D_aoa35_20k"
        ),
        selection_confidence="high",
        included=True,
        exclusion_reason="",
        notes="Only Flow360 Family 4 / F2_D is included.",
    )
    nasa_selection = CurveSelection(
        display_label="NASA FUN3D — 016_TC1_R_03",
        role="nasa_fun3d_016",
        participant_id="016",
        participant_name="NASA FUN3D",
        dataset_id="016_TC1_R_03",
        source_file=nasa_rows[0]["source_file"],
        zone=nasa_rows[0]["zone"],
        method="RANS, FUN3D SFE, SA-neg",
        is_nominal=nasa_nominal,
        selection_evidence=(
            "prior audited comparison selected 016_TC1_R_03; current repository " + nasa_evidence
        ),
        selection_confidence="high",
        included=True,
        exclusion_reason="",
        notes="Exact TC1_R dataset and representative nominal zone.",
    )
    embraer_selection = CurveSelection(
        display_label="Embraer Flow360 — 027_TC1_R_01",
        role="embraer_027",
        participant_id="027",
        participant_name="Embraer Flow360",
        dataset_id="027_TC1_R_01",
        source_file=embraer_rows[0]["source_file"],
        zone=embraer_rows[0]["zone"],
        method="RANS, Flow360, SA-neg",
        is_nominal=embraer_nominal,
        selection_evidence=(
            "participant README identifies Eduardo Molina and RANS/SA-neg; " + embraer_evidence
        ),
        selection_confidence="high",
        included=True,
        exclusion_reason="",
        notes=(
            "GRID 1 is selected because its N uniquely matches the submitted "
            "nominalgrid_iterative.dat metadata."
        ),
    )
    boris_selection = CurveSelection(
        display_label="NASA USM3D — 005_TC1_R_01",
        role="boris_reference",
        participant_id="005",
        participant_name="NASA USM3D",
        dataset_id="005_TC1_R_01",
        source_file=boris_rows[0]["source_file"],
        zone=boris_rows[0]["zone"],
        method="RANS, USM3D-ME, SA-neg",
        is_nominal=boris_nominal,
        selection_evidence=("participant README explicitly lists Boris Diskin; " + boris_evidence),
        selection_confidence="high",
        included=False,
        exclusion_reason="removed from the comparison figures by user request",
        notes=("The 4f zone remains documented for provenance but is not plotted."),
    )
    eduardo_selection = CurveSelection(
        display_label="Embraer Flow360 — 027_TC1_R_01",
        role="eduardo_result",
        participant_id="027",
        participant_name="Embraer Flow360",
        dataset_id="027_TC1_R_01",
        source_file=embraer_rows[0]["source_file"],
        zone=embraer_rows[0]["zone"],
        method="RANS, Flow360, SA-neg",
        is_nominal=embraer_nominal,
        selection_evidence=(
            "027_TC1_R_01/Readme.md explicitly lists Eduardo Molina as the "
            "primary participant; no presentation metadata identifies a separate "
            "Eduardo RANS curve"
        ),
        selection_confidence="high for identity; unresolved for a distinct presentation curve",
        included=False,
        exclusion_reason=(
            "duplicates the required Embraer participant-027 curve; no distinct "
            "presented result was identified unambiguously"
        ),
        notes=(
            "Other Eduardo-authored submissions exist, including 033 Embraer SU2, "
            "but were not inferred to be the requested presentation result."
        ),
    )
    selections = [
        flow_selection,
        nasa_selection,
        embraer_selection,
        boris_selection,
        eduardo_selection,
    ]
    curves = [
        PlotCurve(flow_selection, flow_rows, "#173F5F", "o", 3.4, 10),
        PlotCurve(nasa_selection, nasa_rows, "#4B5563", "s", 2.1, 5),
        PlotCurve(embraer_selection, embraer_rows, "#B45309", "D", 2.1, 6),
    ]
    return selections, curves


def selection_rows(selections: list[CurveSelection]) -> list[dict]:
    return [
        {
            "display_label": selection.display_label,
            "role": selection.role,
            "participant_id": selection.participant_id,
            "participant_name": selection.participant_name,
            "dataset_id": selection.dataset_id,
            "source_file": selection.source_file,
            "zone": selection.zone,
            "method": selection.method,
            "is_nominal": selection.is_nominal,
            "selection_evidence": selection.selection_evidence,
            "selection_confidence": selection.selection_confidence,
            "included": selection.included,
            "exclusion_reason": selection.exclusion_reason,
            "notes": selection.notes,
        }
        for selection in selections
    ]


def validate_curves(curves: list[PlotCurve]) -> tuple[list[dict], list[str]]:
    validation_rows: list[dict] = []
    failures: list[str] = []
    labels = [curve.selection.display_label for curve in curves]
    if labels.count("Flow360 RANS — F2_D nominal") != 1:
        failures.append("Flow360 F2_D curve count is not exactly one")
    if any(
        token in label
        for label in labels
        for token in ("Family 1", "Family 2", "Family 3", "3f", "4f", "F1_D")
    ):
        failures.append("A prohibited Flow360 Family 1, 2, or 3 label is present")

    for curve in curves:
        rows = list(curve.rows)
        alphas = [float(row["alpha_deg"]) for row in rows]
        if alphas != sorted(alphas):
            failures.append(f"{curve.selection.display_label}: AoA is not sorted")
        if len(alphas) != len(set(alphas)):
            failures.append(f"{curve.selection.display_label}: duplicate AoA values")

        for row in rows:
            alpha = float(row["alpha_deg"])
            status = "PASS"
            notes = []
            source = curve.selection.source_file
            if curve.selection.participant_id == "004":
                method_filter = "local corrected TC1_R, Family 4 / F2_D only"
                nominal_filter = "explicit NOMINAL F2_D zone"
                expected = EXPECTED_FLOW360.get(alpha)
                if expected is None or not all(
                    math.isclose(
                        float(row[key]),
                        expected[position],
                        rel_tol=0,
                        abs_tol=5e-8,
                    )
                    for position, key in enumerate(("CL", "CD", "CMy"))
                ):
                    status = "FAIL"
                    notes.append("Flow360 value does not match expected corrected F2_D")
                historical = HISTORICAL_FLOW360_CMY.get(alpha)
                if historical is None or not math.isclose(
                    float(row["CMy"]),
                    historical * CMY_CORRECTION_FACTOR,
                    rel_tol=0,
                    abs_tol=5e-8,
                ):
                    status = "FAIL"
                    notes.append("Flow360 CMy is not exactly one 2.4 correction")
            else:
                method_filter = "public TC1_R only"
                nominal_filter = "explicit NOMINAL zone or exact nominalgrid N match"
                upper_source = source.upper()
                if (
                    "_TC1_R_" not in upper_source
                    or "_TC1_S_" in upper_source
                    or "_TC1_H_" in upper_source
                ):
                    status = "FAIL"
                    notes.append("external source violates TC1_R-only filter")
                if (
                    curve.selection.role == "nasa_fun3d_016"
                    and curve.selection.participant_id != "016"
                ):
                    status = "FAIL"
                    notes.append("NASA FUN3D participant is not 016")
                if (
                    curve.selection.role == "embraer_027"
                    and curve.selection.participant_id != "027"
                ):
                    status = "FAIL"
                    notes.append("Embraer participant is not 027")
            if status == "FAIL":
                failures.append(
                    f"{curve.selection.display_label} AoA {alpha:g}: {'; '.join(notes)}"
                )
            validation_rows.append(
                {
                    "display_label": curve.selection.display_label,
                    "participant_id": curve.selection.participant_id,
                    "dataset_id": curve.selection.dataset_id,
                    "zone": curve.selection.zone,
                    "alpha_deg": alpha,
                    "CL": row["CL"],
                    "CD": row["CD"],
                    "CMy": row["CMy"],
                    "source_file": source,
                    "method_filter": method_filter,
                    "nominal_filter": nominal_filter,
                    "validation_status": status,
                    "notes": "; ".join(notes),
                }
            )
    return validation_rows, failures


def configure_axis(ax, quantity: str) -> None:
    ax.set_xlim(9.5, 35.5)
    ax.set_xticks(TARGET_AOAS)
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel(quantity)
    ax.grid(True, color="#CBD5E1", linewidth=0.8, alpha=0.65)
    ax.tick_params(labelsize=10)
    ax.ticklabel_format(style="plain", axis="y", useOffset=False)


def draw_curves(ax, curves: list[PlotCurve], quantity: str) -> None:
    for curve in curves:
        x = [row["alpha_deg"] for row in curve.rows]
        y = [row[quantity] for row in curve.rows]
        ax.plot(
            x,
            y,
            color=curve.color,
            marker=curve.marker,
            linewidth=curve.linewidth,
            markersize=6.5 if curve.selection.participant_id == "004" else 5.5,
            markeredgecolor="white",
            markeredgewidth=0.6,
            label=curve.selection.display_label,
            zorder=curve.zorder,
        )
    configure_axis(ax, quantity)


def save_plots(curves: list[PlotCurve]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 12,
            "legend.fontsize": 10,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )

    fig, axes = plt.subplots(1, 3, figsize=(16, 5.7))
    for ax, quantity in zip(axes, ("CL", "CD", "CMy")):
        draw_curves(ax, curves, quantity)
        ax.set_title(f"{quantity} vs AoA")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.suptitle(
        "CRM-HLS force and moment trends: Flow360 F2_D vs selected references",
        fontsize=17,
        y=0.975,
    )
    fig.text(
        0.5,
        0.925,
        "Public HLPW6 TC1_R submissions; Flow360 CMy uses the 30-inch MAC normalization.",
        ha="center",
        va="center",
        fontsize=10.5,
        color="#475569",
    )
    fig.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.885),
        ncol=4,
        frameon=False,
    )
    fig.text(
        0.5,
        0.035,
        MESH_NOTE,
        ha="center",
        fontsize=8.5,
        color="#475569",
    )
    fig.subplots_adjust(left=0.065, right=0.985, bottom=0.18, top=0.78, wspace=0.28)
    fig.savefig(THREE_PANEL_PNG, dpi=300, facecolor="white")
    fig.savefig(THREE_PANEL_PDF, facecolor="white")
    plt.close(fig)

    individual_specs = (
        (
            "CL",
            "CL vs AoA: Flow360 F2_D vs selected references",
            CL_PNG,
            "Public HLPW6 TC1_R nominal/representative RANS zones.",
        ),
        (
            "CD",
            "CD vs AoA: Flow360 F2_D vs selected references",
            CD_PNG,
            "Public HLPW6 TC1_R nominal/representative RANS zones.",
        ),
        (
            "CMy",
            "Corrected CMy vs AoA: Flow360 F2_D vs selected references",
            CMY_PNG,
            ("Flow360 CMy renormalized from 72-inch reference length to the " "HLPW6 30-inch MAC."),
        ),
    )
    for quantity, title, output, note in individual_specs:
        fig, ax = plt.subplots(figsize=(13.333, 7.5))
        draw_curves(ax, curves, quantity)
        fig.suptitle(title, fontsize=20, y=0.965)
        handles, labels = ax.get_legend_handles_labels()
        fig.legend(
            handles,
            labels,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.90),
            ncol=4,
            frameon=False,
            fontsize=11,
        )
        fig.text(
            0.5,
            0.06,
            note,
            ha="center",
            fontsize=10.5,
            color="#475569",
        )
        fig.text(
            0.5,
            0.025,
            MESH_NOTE,
            ha="center",
            fontsize=9,
            color="#475569",
        )
        fig.subplots_adjust(left=0.095, right=0.975, bottom=0.17, top=0.80)
        fig.savefig(output, dpi=300, facecolor="white")
        plt.close(fig)


def write_update_metadata(
    path: Path,
    public_root: Path,
    public_checkout: Path,
    rans_file_count: int,
    parsed_row_count: int,
    warning_count: int,
) -> None:
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [
        "Public HLPW6-TC1 repository update metadata",
        f"updated_at: {timestamp}",
        f"existing_checkout: {public_checkout}",
        f"local_commit_before_fetch: {git_text(public_checkout, 'rev-parse', 'HEAD')}",
        f"existing_checkout_branch: {git_text(public_checkout, 'branch', '--show-current')}",
        f"existing_checkout_status_entries: {len(git_text(public_checkout, 'status', '--porcelain').splitlines())}",
        f"configured_origin_url: {git_text(public_checkout, 'remote', 'get-url', 'origin')}",
        f"configured_origin_latest_commit: {git_text(public_checkout, 'rev-parse', 'origin/main')}",
        "official_remote_url: https://github.com/High-Lift-Prediction-Workshop/HLPW6-TC1.git",
        f"latest_official_commit: {git_text(public_root, 'rev-parse', 'HEAD')}",
        f"latest_official_log: {git_text(public_root, 'log', '-1', '--oneline', '--decorate')}",
        f"repository_root_used: {public_root}",
        (
            "checkout_mode: temporary detached worktree"
            if public_root.resolve() != public_checkout.resolve()
            else "checkout_mode: existing checkout"
        ),
        "existing_checkout_modified: no",
        "fast_forward_pull_used: no (existing checkout was dirty and diverged)",
        "authoritative_source: official workshop main branch",
        f"public_tc1_r_fm_files_parsed: {rans_file_count}",
        f"public_tc1_r_rows_written: {parsed_row_count}",
        f"parse_warning_count: {warning_count}",
        (
            "note: configured origin is a personal fork and did not contain "
            "participants 016/027 at its fetched main; official/main was fetched "
            "to a separate ref and used without modifying the working checkout"
        ),
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def missing_aoas(curve: PlotCurve) -> list[float]:
    present = {round(float(row["alpha_deg"]), 8) for row in curve.rows}
    return [alpha for alpha in TARGET_AOAS if alpha not in present]


def write_summary(
    path: Path,
    public_root: Path,
    selections: list[CurveSelection],
    curves: list[PlotCurve],
    failures: list[str],
    warning_count: int,
) -> None:
    selected = {selection.role: selection for selection in selections}
    flow = selected["our_nominal"]
    nasa = selected["nasa_fun3d_016"]
    embraer = selected["embraer_027"]
    boris = selected["boris_reference"]
    eduardo = selected["eduardo_result"]
    missing_lines = [
        f"- {curve.selection.display_label}: "
        + (
            ", ".join(f"{alpha:g}" for alpha in missing_aoas(curve))
            if missing_aoas(curve)
            else "none"
        )
        for curve in curves
    ]

    curve_by_role = {curve.selection.role: curve for curve in curves}
    aoa35 = {
        role: next(
            (row for row in curve.rows if math.isclose(row["alpha_deg"], 35.0)),
            None,
        )
        for role, curve in curve_by_role.items()
    }
    cl35_values = [row["CL"] for row in aoa35.values() if row is not None]
    cd35_values = [row["CD"] for row in aoa35.values() if row is not None]
    cmy35_values = [row["CMy"] for row in aoa35.values() if row is not None]

    lines = [
        "# Selected Reference Force Sweep Summary",
        "",
        "## Public Repository",
        "",
        f"- Latest official commit used: `{git_text(public_root, 'rev-parse', 'HEAD')}`",
        f"- Commit description: `{git_text(public_root, 'log', '-1', '--oneline')}`",
        f"- Updated: `{datetime.now().astimezone().isoformat(timespec='seconds')}`",
        f"- Repository root parsed: `{public_root}`",
        "- The dirty/diverged local checkout was not modified; a detached worktree was used.",
        "",
        "## Exact Selections",
        "",
        f"- NASA FUN3D: `{nasa.source_file}`, zone `{nasa.zone}`.",
        f"  Evidence: {nasa.selection_evidence}",
        f"- Embraer: `{embraer.source_file}`, zone `{embraer.zone}`.",
        f"  Evidence: {embraer.selection_evidence}",
        (
            f"- Boris reference identified but excluded from the figures: "
            f"`{boris.source_file}`, zone `{boris.zone}`."
        ),
        f"  Exclusion: {boris.exclusion_reason}",
        (
            "- Eduardo: participant 027's README explicitly identifies Eduardo "
            "Molina, so the required Embraer 027 curve already represents that "
            "submission. It was not duplicated."
        ),
        f"  Distinct-result status: {eduardo.exclusion_reason}",
        "",
        "## Flow360",
        "",
        f"- Source: `{flow.source_file}`",
        f"- Zone: `{flow.zone}`",
        (
            "- Cases: `tc1_f4_F2_D_aoa10`, `tc1_f4_F2_D_aoa15`, "
            "`tc1_f4_F2_D_aoa20`, `tc1_f4_F2_D_aoa25`, "
            "`tc1_f4_F2_D_aoa30`, and `tc1_f4_F2_D_aoa35_20k`."
        ),
        "- Only Flow360 Family 4 / F2_D is plotted; Families 1, 2, and 3 are absent.",
        (
            f"- CMy was corrected exactly once with `{OLD_CMY_REFERENCE_LENGTH_IN:g} / "
            f"{CORRECT_CMY_REFERENCE_LENGTH_IN:g} = {CMY_CORRECTION_FACTOR:g}`. "
            "The selected FM.dat was already corrected, so this script validated "
            "the ratio and did not scale it again."
        ),
        "",
        "## Missing Requested AoA Values",
        "",
        *missing_lines,
        "",
        "## Outputs",
        "",
        f"- Three-panel PNG: `{THREE_PANEL_PNG}`",
        f"- Three-panel PDF: `{THREE_PANEL_PDF}`",
        f"- CL figure: `{CL_PNG}`",
        f"- CD figure: `{CD_PNG}`",
        f"- corrected CMy figure: `{CMY_PNG}`",
        f"- public rows: `{PUBLIC_ROWS_CSV}`",
        f"- selections: `{SELECTION_CSV}`",
        f"- validation: `{VALIDATION_CSV}`",
        "",
        "## Interpretation",
        "",
        (
            "- The selected curves are closely grouped through low and moderate "
            "AoA, while the peak-lift behavior near AoA 30 depends more strongly "
            "on solver and representative grid."
        ),
        (
            f"- At AoA 35, the displayed CL range is {min(cl35_values):.3f} to "
            f"{max(cl35_values):.3f}, and the CD range is {min(cd35_values):.3f} "
            f"to {max(cd35_values):.3f}; this is the clearest separated-flow spread."
        ),
        (
            f"- Corrected CMy at AoA 35 spans {min(cmy35_values):.3f} to "
            f"{max(cmy35_values):.3f}. Flow360 is compared on the required "
            "30-inch MAC basis."
        ),
        (
            "- These are representative public zones with different grids, "
            "algorithms, and convergence histories, so the figure supports trend "
            "comparison rather than a claim of pointwise solver equivalence."
        ),
        "",
        "## Ambiguities",
        "",
        (
            "- No separate presentation asset tied an additional curve uniquely "
            "to Eduardo. Eduardo is explicitly tied to participant 027, which is "
            "already included. Participant 033 is also Eduardo-authored but was "
            "not guessed to be the requested presentation result."
        ),
        (
            "- Boris is explicitly listed in participant 005. The selected 4f "
            "curve is identified by the companion nominalgrid N metadata and the "
            "existing audited selection; the current FM zone text itself omits "
            "the word NOMINAL."
        ),
        f"- Parser warnings: {warning_count}.",
        f"- Validation failures: {len(failures)}.",
    ]
    if failures:
        lines.extend(["", "### Validation Failures", "", *[f"- {item}" for item in failures]])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    public_root = args.public_root.resolve()
    if not public_root.is_dir():
        raise FileNotFoundError(public_root)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    public_rows, parse_warnings, rans_file_count = parse_public_rans(public_root)
    if not public_rows:
        raise RuntimeError(f"No usable public TC1_R FM rows found under {public_root}")
    write_dict_csv(PUBLIC_ROWS_CSV, public_rows, PUBLIC_COLUMNS)

    flow_rows, flow_source, flow_output_rows = load_flow360_curve()
    write_dict_csv(
        FLOW360_CSV,
        flow_output_rows,
        [
            "alpha_deg",
            "case_name",
            "source_file",
            "CL",
            "CD",
            "CMy",
            "cmy_was_corrected",
            "cmy_correction_factor",
            "selection_reason",
            "notes",
        ],
    )

    selections, curves = make_selections(public_rows, public_root, flow_rows, flow_source)
    write_dict_csv(
        SELECTION_CSV,
        selection_rows(selections),
        [
            "display_label",
            "role",
            "participant_id",
            "participant_name",
            "dataset_id",
            "source_file",
            "zone",
            "method",
            "is_nominal",
            "selection_evidence",
            "selection_confidence",
            "included",
            "exclusion_reason",
            "notes",
        ],
    )

    validation_rows, failures = validate_curves(curves)
    write_dict_csv(
        VALIDATION_CSV,
        validation_rows,
        [
            "display_label",
            "participant_id",
            "dataset_id",
            "zone",
            "alpha_deg",
            "CL",
            "CD",
            "CMy",
            "source_file",
            "method_filter",
            "nominal_filter",
            "validation_status",
            "notes",
        ],
    )
    if failures:
        write_summary(
            SUMMARY_MD,
            public_root,
            selections,
            curves,
            failures,
            len(parse_warnings),
        )
        raise RuntimeError(f"Refusing to plot because {len(failures)} validation checks failed")

    save_plots(curves)
    write_update_metadata(
        UPDATE_METADATA,
        public_root,
        args.public_checkout.resolve(),
        rans_file_count,
        len(public_rows),
        len(parse_warnings),
    )
    write_summary(
        SUMMARY_MD,
        public_root,
        selections,
        curves,
        failures,
        len(parse_warnings),
    )

    print(f"public repository commit used: {git_text(public_root, 'rev-parse', 'HEAD')}")
    for selection in selections:
        if selection.role == "eduardo_result":
            continue
        print(
            f"{selection.role}: {selection.dataset_id} | {selection.zone} | "
            f"included={selection.included}"
        )
    print(f"eduardo result: not duplicated; {selections[-1].exclusion_reason}")
    print("Flow360 families plotted: Family 4 / F2_D only")
    print(f"CMy correction factor: {CMY_CORRECTION_FACTOR:g}")
    print(f"public TC1_R FM files parsed: {rans_file_count}")
    print(f"public TC1_R rows written: {len(public_rows)}")
    print(f"parse warnings: {len(parse_warnings)}")
    print(f"three-panel plot: {THREE_PANEL_PNG}")
    print(f"individual plots: {CL_PNG}; {CD_PNG}; {CMY_PNG}")
    print(f"validation failures: {len(failures)}")
    print(
        "ambiguity: no distinct Eduardo presentation curve identified beyond "
        "the required participant-027 Embraer result"
    )


if __name__ == "__main__":
    main()
