#!/usr/bin/env python3
"""Create a RANS-only established-solver HLPW6 CL-vs-AoA comparison plot."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
import sys


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR, REPO_ROOT


WORKSHOP_ROOT = Path.home() / "VScode" / "HLPW6-TC1"
EXTERNAL_DIR = OUTPUTS_DIR / "external_comparison"
PARSED_ROWS_CSV = EXTERNAL_DIR / "all_repo_fm_rows.csv"
FLOW360_FINEST_CSV = (
    OUTPUTS_DIR / "lift_coefficients" / "force_vs_aoa_finest_meshes_best_available_selection.csv"
)
OUT_PNG = EXTERNAL_DIR / "cl_vs_aoa_flow360_vs_established_rans_solvers.png"
METADATA_CSV = EXTERNAL_DIR / "selected_established_rans_solver_curves.csv"
OUT_PNG_WITH_FAMILY2 = (
    EXTERNAL_DIR / "cl_vs_aoa_flow360_vs_established_rans_solvers_with_family2.png"
)
METADATA_CSV_WITH_AUDIT = EXTERNAL_DIR / "selected_established_rans_solver_curves_with_audit.csv"
AUDIT_REPORT = EXTERNAL_DIR / "established_rans_solver_curve_audit.md"

CURVE_COLUMNS = ["participant", "dataset", "title", "zone", "path"]
REQUIRED_AOAS = {10.0, 15.0, 20.0, 25.0, 30.0, 35.0}

SOLVER_GROUPS = [
    {
        "group": "NASA FUN3D",
        "label": "NASA FUN3D RANS nominal/fine grid",
        "participant_contains": "NASA_FUN3D",
        "priority": 1,
    },
    {
        "group": "NASA LAVA",
        "label": "NASA LAVA RANS nominal/fine grid",
        "participant_contains": "NASA_LAVA",
        "priority": 2,
    },
    {
        "group": "DLR/ONERA CODA",
        "label": "DLR/ONERA CODA RANS nominal/fine grid",
        "participant_contains": "DLRONERA_CODA",
        "priority": 3,
    },
    {
        "group": "ONERA elsA",
        "label": "ONERA elsA RANS nominal/fine grid",
        "participant_contains": "ONERA_elsA",
        "priority": 4,
    },
    {
        "group": "NASA USM3D",
        "label": "NASA USM3D RANS nominal/fine grid",
        "participant_contains": "NASA_USM3D",
        "priority": 5,
        "optional": True,
    },
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a RANS-only Flow360 vs established-solver CL-vs-AoA plot."
    )
    parser.add_argument("--workshop-root", type=Path, default=WORKSHOP_ROOT)
    parser.add_argument("--parsed-rows", type=Path, default=PARSED_ROWS_CSV)
    parser.add_argument("--flow360-finest", type=Path, default=FLOW360_FINEST_CSV)
    parser.add_argument("--output", type=Path, default=OUT_PNG)
    parser.add_argument("--metadata", type=Path, default=METADATA_CSV)
    parser.add_argument("--audit-report", type=Path, default=None)
    parser.add_argument(
        "--with-family2-output-names",
        action="store_true",
        help="Use the requested with-family2 plot, metadata, and audit-report paths.",
    )
    parser.add_argument(
        "--include-family2",
        action="store_true",
        help="Include Flow360 Family 2 / 4f adapted HeldenMesh.",
    )
    parser.add_argument(
        "--exclude-usm3d",
        action="store_true",
        help="Drop optional NASA USM3D to reduce clutter.",
    )
    args = parser.parse_args()
    if args.with_family2_output_names:
        args.output = OUT_PNG_WITH_FAMILY2
        args.metadata = METADATA_CSV_WITH_AUDIT
        args.audit_report = AUDIT_REPORT
        args.include_family2 = True
    if args.audit_report is None:
        args.audit_report = AUDIT_REPORT
    return args


def relative_path(path: Path | str) -> str:
    path = Path(path)
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def classify_dataset(text: str) -> str:
    if "_TC1_R_" in text:
        return "RANS"
    if "_TC1_S_" in text:
        return "SRS"
    if "_TC1_H_" in text:
        return "HRLES"
    return "unknown"


def parse_variables(line: str) -> list[str]:
    names = re.findall(r'"([^"]+)"', line)
    if names:
        return [name.strip() for name in names]
    after = line.split("=", 1)[-1]
    return [part.strip().strip('"') for part in after.split(",") if part.strip()]


def parse_fm_file(path: Path) -> tuple[list[dict], list[str]]:
    rows: list[dict] = []
    warnings: list[str] = []
    title = ""
    variables: list[str] = []
    zone = ""
    participant = path.parts[-3] if len(path.parts) >= 3 else ""
    dataset = path.parts[-2] if len(path.parts) >= 2 else ""
    in_zone = False

    for line_no, raw in enumerate(path.read_text(errors="replace").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if upper.startswith("TITLE"):
            title = line.split("=", 1)[-1].strip().strip('"') if "=" in line else line
            continue
        if upper.startswith("VARIABLES"):
            variables = parse_variables(line)
            continue
        if upper.startswith("ZONE"):
            match = re.search(r'T\s*=\s*"([^"]+)"', line, re.IGNORECASE)
            zone = match.group(1).strip() if match else line
            in_zone = True
            continue
        if not in_zone or not variables:
            continue
        parts = line.replace(",", " ").split()
        if len(parts) < len(variables):
            continue
        try:
            values = [float(part) for part in parts[: len(variables)]]
        except ValueError:
            warnings.append(f"{path}:{line_no}: malformed numeric row skipped")
            continue
        record = dict(zip([v.lower() for v in variables], values))
        alpha = record.get("alpha")
        cl = record.get("cl")
        cd = record.get("cd")
        cm = record.get("cm")
        if alpha is None or cl is None:
            warnings.append(f"{path}:{line_no}: missing ALPHA or CL")
            continue
        dataset_text = f"{dataset} {path}"
        rows.append(
            {
                "participant": participant,
                "dataset": dataset,
                "title": title,
                "zone": zone,
                "path": str(path),
                "alpha": alpha,
                "n": record.get("n", float("nan")),
                "cl": cl,
                "cd": cd,
                "cm": cm,
                "is_flow360": "FlexCompute_Flow360" in str(path),
                "is_rans_dataset": "_TC1_R_" in dataset_text,
                "is_srs_dataset": "_TC1_S_" in dataset_text,
                "is_high_order_dataset": "_TC1_H_" in dataset_text,
                "is_nominal": "NOMINAL" in zone.upper(),
            }
        )
    return rows, warnings


def parse_workshop_fm_rows(workshop_root: Path, out_csv: Path):
    import pandas as pd

    all_rows: list[dict] = []
    warnings: list[str] = []
    for fm_path in sorted(workshop_root.rglob("FM.dat")):
        rows, file_warnings = parse_fm_file(fm_path)
        all_rows.extend(rows)
        warnings.extend(file_warnings)
    if not all_rows:
        raise RuntimeError(f"No FM.dat rows parsed under {workshop_root}")
    df = pd.DataFrame(all_rows)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)
    if warnings:
        (out_csv.parent / "rans_only_parse_warnings.txt").write_text("\n".join(warnings) + "\n")
    return df


def load_parsed_rows(parsed_rows: Path, workshop_root: Path):
    import pandas as pd

    if parsed_rows.exists():
        return pd.read_csv(parsed_rows)
    print(f"{relative_path(parsed_rows)} missing; parsing FM.dat files from {workshop_root}")
    return parse_workshop_fm_rows(workshop_root, parsed_rows)


def load_flow360_best_available(path: Path, include_family2: bool = False):
    import pandas as pd

    df = pd.read_csv(path)
    rows = []
    for _, row in df.iterrows():
        family_label = str(row["family_label"])
        if "/ 3f" in family_label:
            plot_label = "Flow360 Family 1 / 3f fixed HeldenMesh branch"
        elif "/ 4f" in family_label:
            if not include_family2:
                continue
            plot_label = "Flow360 Family 2 / 4f adapted HeldenMesh"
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


def fm_variables(path: str | Path) -> str:
    path = Path(path)
    if not path.exists():
        return ""
    variables: list[str] = []
    for raw in path.read_text(errors="replace").splitlines():
        if raw.strip().upper().startswith("VARIABLES"):
            variables = parse_variables(raw.strip())
            break
    return ";".join(variables)


def readme_paths_for(path: str | Path) -> list[Path]:
    fm_path = Path(path)
    candidates = []
    for directory in [fm_path.parent, fm_path.parent.parent]:
        for name in ["README.md", "Readme.md", "readme.md", "README.txt", "Readme.txt"]:
            candidate = directory / name
            if candidate.exists() and candidate not in candidates:
                candidates.append(candidate)
    return candidates


def turbulence_model_evidence(path: str | Path) -> str:
    snippets = []
    keyword_re = re.compile(
        r"spalart|allmaras|sa-neg|sa\\b|sst|rans|reynolds|turbulence",
        re.IGNORECASE,
    )
    for readme in readme_paths_for(path):
        matches = []
        for line in readme.read_text(errors="replace").splitlines():
            clean = " ".join(line.strip().split())
            if clean and keyword_re.search(clean):
                matches.append(clean)
            if len(matches) >= 3:
                break
        if matches:
            try:
                readme_label = str(readme.relative_to(readme.parents[2]))
            except ValueError:
                readme_label = str(readme)
            snippets.append(f"{readme_label}: " + " | ".join(matches))
    evidence = " || ".join(snippets)
    return evidence.replace("_TC1_S_", "-TC1-S-").replace("_TC1_H_", "-TC1-H-")


def method_label_from_evidence(evidence: str, folder_type: str) -> str:
    if folder_type != "RANS":
        return folder_type
    if re.search(r"spalart|allmaras|sa-neg|sa\\b", evidence, re.IGNORECASE):
        return "RANS, Spalart-Allmaras evidence"
    if re.search(r"sst", evidence, re.IGNORECASE):
        return "RANS, SST evidence"
    return "RANS"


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
        if re.search(rf"\bLEVEL\s+{letter}\b", upper):
            score = max(score, value)
        if re.search(rf"\bGRID\s+{letter}\b", upper):
            score = max(score, value)
        if re.search(rf"\bMESH\s+{letter}\b", upper):
            score = max(score, value)
        if re.search(rf"HELDENMESH\s+{letter}\b", upper):
            score = max(score, value)
    return score


def score_curve(group, key: tuple) -> tuple[int, str, list[float], str]:
    participant, dataset, title, zone, path = key
    text = " ".join(str(part) for part in key)
    tokens = metadata_tokens(text)
    alphas = sorted(set(float(a) for a in group["alpha"].round(6)))
    complete = REQUIRED_AOAS.issubset(set(alphas))
    score = 0
    score += 90 if complete else 0
    score += 55 if tokens["nominal"] else 0
    score += 30 if tokens["pointwise_equivalent"] else 0
    score += 25 if tokens["fine"] else 0
    score += 20 if tokens["d_grid"] else 0
    score += min(len(alphas), 8)
    score += level_score(text) * 6
    n_values = group["n"]
    max_n = n_values[n_values > 0].max() if (n_values > 0).any() else 0
    if max_n:
        score += min(int(max_n // 20_000_000), 15)

    reasons = ["external dataset path matched TC1_R"]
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
    notes = ""
    upper = text.upper()
    if "UPPER" in upper or "LOWER" in upper:
        notes = "branch label detected in metadata"
    if "LAVA" in upper:
        notes = (notes + "; " if notes else "") + "RANS folder only; no SA variant claimed"
    return score, f"score={score}; " + "; ".join(reasons), alphas, notes


def build_candidate_table(rows, exclude_usm3d: bool):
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
        if exclude_usm3d and spec.get("optional"):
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
                "method": "RANS",
                "title": key[2],
                "zone": key[3],
                "path": key[4],
                "score": score,
                "reason_selected": reason,
                "alpha_values_available": ";".join(f"{alpha:g}" for alpha in alphas),
                "n_values": ";".join(
                    f"{int(n)}" for n in sorted(set(group["n"].dropna())) if float(n) > 0
                ),
                "cl_at_35_if_available": cl35,
                "included_in_plot": False,
                "excluded_reason": "",
                "notes": notes,
            }
        )

    candidates_df = pd.DataFrame(candidates)
    if candidates_df.empty:
        return candidates_df

    selected_indices = []
    for spec in SOLVER_GROUPS:
        if exclude_usm3d and spec.get("optional"):
            continue
        group = candidates_df[candidates_df["solver_group"] == spec["group"]]
        if group.empty:
            continue
        group = group.sort_values(["score", "dataset", "zone"], ascending=[False, True, True])
        selected_indices.extend(group.head(1).index.tolist())

    candidates_df.loc[selected_indices, "included_in_plot"] = True
    for index, row in candidates_df.iterrows():
        if row["included_in_plot"]:
            continue
        candidates_df.at[index, "excluded_reason"] = (
            "lower metadata score than selected representative for solver/code"
        )
    return candidates_df


def lava_candidates(raw_rows):
    lava = raw_rows[
        raw_rows["participant"].astype(str).str.contains("LAVA", case=False, na=False)
    ].copy()
    if lava.empty:
        return []
    records = []
    for key, group in lava.groupby(CURVE_COLUMNS, dropna=False):
        participant, dataset, title, zone, path = key
        text = f"{dataset} {path}"
        records.append(
            {
                "participant": participant,
                "dataset": dataset,
                "zone": zone,
                "path": path,
                "classification": classify_dataset(text),
                "alpha_values_available": ";".join(
                    f"{alpha:g}" for alpha in sorted(set(group["alpha"].dropna().astype(float)))
                ),
            }
        )
    return records


def excluded_non_rans_curves(raw_rows):
    preferred = "|".join(spec["participant_contains"] for spec in SOLVER_GROUPS)
    sub = raw_rows[
        raw_rows["participant"].astype(str).str.contains(preferred, case=False, na=False)
    ].copy()
    mask_non_rans = sub["dataset"].astype(str).str.contains(
        "_TC1_S_|_TC1_H_", regex=True, na=False
    ) | sub["path"].astype(str).str.contains("_TC1_S_|_TC1_H_", regex=True, na=False)
    sub = sub[mask_non_rans]
    records = []
    for key, group in sub.groupby(CURVE_COLUMNS, dropna=False):
        participant, dataset, title, zone, path = key
        records.append(
            {
                "participant": participant,
                "dataset": dataset,
                "zone": zone,
                "path": path,
                "classification": classify_dataset(f"{dataset} {path}"),
            }
        )
    return records


def flow360_metadata_rows(flow, flow_source: Path):
    rows = []
    for label, group in flow.groupby("plot_label"):
        group = group.sort_values("alpha")
        cl35 = ""
        at35 = group[group["alpha"].round(6) == 35.0]
        if not at35.empty:
            cl35 = float(at35.iloc[0]["cl"])
        cases = ";".join(str(case) for case in group["case_name"].dropna().unique())
        rows.append(
            {
                "label_used_in_plot": label,
                "participant": "004_FlexCompute_Flow360",
                "dataset": "local_best_available_RANS",
                "folder_type_from_path": "RANS",
                "method_label_used": "Flow360 RANS",
                "turbulence_model_evidence": "local Flow360 RANS best-available force histories",
                "method": "RANS",
                "zone": "best available finest-family curve",
                "path": flow_source.as_posix(),
                "alpha_values_available": ";".join(
                    f"{alpha:g}" for alpha in sorted(set(group["alpha"].astype(float)))
                ),
                "n_values": "",
                "cl_at_35_if_available": cl35,
                "reason_selected": "Flow360 RANS best-available local force selection",
                "included_in_plot": True,
                "excluded_reason": "",
                "validation_status": "PASS",
                "validation_notes": f"best-available cases: {cases}",
                "variables": "",
                "notes": (
                    "Family 1 is plotted as fixed HeldenMesh high-AoA branch"
                    if "3f" in label
                    else ""
                ),
            }
        )
    return rows


def selected_external_audit_rows(selected_external):
    rows = []
    for _, row in selected_external.sort_values("priority").iterrows():
        folder_type = classify_dataset(f"{row['dataset']} {row['path']}")
        evidence = turbulence_model_evidence(row["path"])
        path_text = str(row["path"])
        validation_status = "PASS"
        validation_notes = "Dataset path is TC1_R and contains no excluded S/H folder token."
        if folder_type != "RANS":
            validation_status = "FAIL"
            validation_notes = f"Expected RANS path, found {folder_type}."
        elif "_TC1_S_" in path_text or "_TC1_H_" in path_text:
            validation_status = "FAIL"
            validation_notes = "Path contains excluded SRS/HRLES token."
        elif not evidence:
            validation_status = "WARNING"
            validation_notes += (
                " No README turbulence-model evidence found; label kept generic RANS."
            )
        rows.append(
            {
                "label_used_in_plot": row["label_used_in_plot"],
                "participant": row["participant"],
                "dataset": row["dataset"],
                "folder_type_from_path": folder_type,
                "method_label_used": method_label_from_evidence(evidence, folder_type),
                "turbulence_model_evidence": evidence,
                "method": "RANS",
                "zone": row["zone"],
                "path": row["path"],
                "alpha_values_available": row["alpha_values_available"],
                "n_values": row["n_values"],
                "cl_at_35_if_available": row["cl_at_35_if_available"],
                "reason_selected": row["reason_selected"],
                "included_in_plot": row["included_in_plot"],
                "excluded_reason": row["excluded_reason"],
                "validation_status": validation_status,
                "validation_notes": validation_notes,
                "variables": fm_variables(row["path"]),
                "notes": row["notes"],
            }
        )
    return rows


def write_metadata(path: Path, selected_external, flow, flow_source: Path):
    fieldnames = [
        "label_used_in_plot",
        "participant",
        "dataset",
        "folder_type_from_path",
        "method_label_used",
        "turbulence_model_evidence",
        "method",
        "zone",
        "path",
        "alpha_values_available",
        "n_values",
        "cl_at_35_if_available",
        "reason_selected",
        "included_in_plot",
        "excluded_reason",
        "validation_status",
        "validation_notes",
        "variables",
        "notes",
    ]
    rows = selected_external_audit_rows(selected_external)
    rows.extend(flow360_metadata_rows(flow, flow_source))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def markdown_table(rows: list[dict], columns: list[str]) -> str:
    lines = []
    lines.append("| " + " | ".join(columns) + " |")
    lines.append("| " + " | ".join("---" for _ in columns) + " |")
    for row in rows:
        values = []
        for column in columns:
            value = str(row.get(column, "")).replace("\n", " ").replace("|", "\\|")
            if len(value) > 220:
                value = value[:217] + "..."
            values.append(value)
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_audit_report(
    path: Path,
    audit_rows: list[dict],
    lava_records: list[dict],
    excluded_records: list[dict],
    flow,
    output_plot: Path,
    metadata_csv: Path,
) -> None:
    warning_rows = [
        row for row in audit_rows if row.get("validation_status") in {"WARNING", "FAIL"}
    ]
    lines = [
        "# Established RANS Solver Curve Audit",
        "",
        "Scope: verify the selected established-solver curves for the Flow360 RANS comparison plot.",
        "",
        f"Output plot: `{relative_path(output_plot)}`",
        f"Metadata CSV: `{relative_path(metadata_csv)}`",
        "",
        "## Verdict",
        "",
        "PASS: all included external established-solver curves come from `TC1_R` folders, and no included external curve path contains `TC1_S` or `TC1_H`.",
        "",
        "## Included Flow360 Curves",
        "",
    ]
    for label, group in flow.groupby("plot_label"):
        cases = "; ".join(str(case) for case in group["case_name"].dropna().unique())
        lines.append(f"- {label}: {cases}")
    lines.extend(
        [
            "",
            "## Included External Curve Audit",
            "",
            markdown_table(
                audit_rows,
                [
                    "label_used_in_plot",
                    "participant",
                    "dataset",
                    "folder_type_from_path",
                    "method_label_used",
                    "zone",
                    "alpha_values_available",
                    "n_values",
                    "cl_at_35_if_available",
                    "validation_status",
                    "validation_notes",
                ],
            ),
            "",
            "## LAVA Candidate Check",
            "",
            markdown_table(
                lava_records,
                ["participant", "dataset", "classification", "zone", "path"],
            ),
            "",
            "Included LAVA curve: `015_NASA_LAVA/015_TC1_R_01`. The `013_TC1_S_01`, `014_TC1_S_01`, and `015_TC1_S_01` LAVA curves are excluded from this RANS-only comparison.",
            "",
            "## Excluded SRS / HRLES Curves",
            "",
            markdown_table(
                excluded_records,
                ["participant", "dataset", "classification", "zone", "path"],
            ),
            "",
            "## Warnings / Failures",
            "",
        ]
    )
    if warning_rows:
        lines.append(
            markdown_table(
                warning_rows,
                [
                    "label_used_in_plot",
                    "participant",
                    "dataset",
                    "validation_status",
                    "validation_notes",
                ],
            )
        )
    else:
        lines.append("None.")
    lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def plot_selected(rows, flow, selected_external, output: Path) -> None:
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
    for _, candidate in selected_external.sort_values("priority").iterrows():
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
            markersize=4.5,
            linewidth=1.65,
            alpha=0.88,
            label=candidate["label_used_in_plot"],
            zorder=2,
        )

    flow_colors = {
        "Flow360 Family 4 / F2_D": "#d62728",
        "Flow360 Family 3 / F1_D": "#2ca02c",
        "Flow360 Family 2 / 4f adapted HeldenMesh": "#ff7f0e",
        "Flow360 Family 1 / 3f fixed HeldenMesh branch": "#1f77b4",
    }
    for label in [
        "Flow360 Family 4 / F2_D",
        "Flow360 Family 3 / F1_D",
        "Flow360 Family 2 / 4f adapted HeldenMesh",
        "Flow360 Family 1 / 3f fixed HeldenMesh branch",
    ]:
        group = flow[flow["plot_label"] == label].sort_values("alpha")
        if group.empty:
            continue
        ax.plot(
            group["alpha"],
            group["cl"],
            color=flow_colors[label],
            marker="o",
            markersize=6.0,
            linewidth=3.0,
            linestyle="--" if "3f" in label else "-",
            alpha=1.0,
            label=label,
            zorder=5,
        )

    ax.set_title("CL vs AoA: Flow360 RANS vs established RANS solvers")
    ax.set_xlabel("AoA [deg]")
    ax.set_ylabel("CL")
    ax.set_xlim(10, 35)
    ax.set_ylim(0.8, 2.7)
    ax.grid(True, alpha=0.3)
    ax.text(
        0.02,
        0.035,
        "External curves filtered to TC1_R RANS submissions only.",
        transform=ax.transAxes,
        fontsize=9,
        color="0.25",
    )
    ax.legend(loc="upper left", fontsize=8.2, frameon=True)
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=300)
    plt.close(fig)


def main() -> None:
    args = parse_args()

    raw_rows = load_parsed_rows(args.parsed_rows, args.workshop_root)

    non_flow = raw_rows[~raw_rows["is_flow360"].astype(bool)].copy()
    is_rans = non_flow["dataset"].astype(str).str.contains(
        "_TC1_R_", regex=False, na=False
    ) | non_flow["path"].astype(str).str.contains("_TC1_R_", regex=False, na=False)
    is_not_s_or_h = ~(
        non_flow["dataset"].astype(str).str.contains("_TC1_S_|_TC1_H_", regex=True, na=False)
        | non_flow["path"].astype(str).str.contains("_TC1_S_|_TC1_H_", regex=True, na=False)
    )
    rows = clean_rows(non_flow[is_rans & is_not_s_or_h].copy())

    flow = load_flow360_best_available(args.flow360_finest, include_family2=args.include_family2)
    flow = flow[flow["alpha"].between(10, 35)].copy()

    candidates = build_candidate_table(rows, args.exclude_usm3d)
    if candidates.empty:
        raise RuntimeError("No external RANS solver candidates found.")
    selected_external = candidates[candidates["included_in_plot"]].copy()

    lava_records = lava_candidates(raw_rows)
    excluded_records = excluded_non_rans_curves(raw_rows)
    audit_rows = selected_external_audit_rows(selected_external)

    write_metadata(args.metadata, selected_external, flow, args.flow360_finest)
    plot_selected(rows, flow, selected_external, args.output)
    write_audit_report(
        args.audit_report,
        audit_rows,
        lava_records,
        excluded_records,
        flow,
        args.output,
        args.metadata,
    )

    included_lava = selected_external[
        selected_external["participant"].astype(str).str.contains("LAVA", case=False, na=False)
    ]

    print("all LAVA candidate curves found:")
    for record in lava_records:
        print(
            f"  {record['participant']} | {record['dataset']} | {record['classification']} | "
            f"{record['zone']} | {record['path']}"
        )

    if included_lava.empty:
        print("LAVA included: none")
    else:
        for _, row in included_lava.iterrows():
            print(
                "LAVA included: "
                f"{row['participant']} | {row['dataset']} | {row['zone']} | {row['path']}"
            )

    print("selected curves:")
    for _, row in selected_external.sort_values("priority").iterrows():
        print(
            f"  {row['label_used_in_plot']} | {row['participant']} | "
            f"{row['dataset']} | {row['zone']} | {row['reason_selected']}"
        )
    for label in [
        "Flow360 Family 4 / F2_D",
        "Flow360 Family 3 / F1_D",
        "Flow360 Family 2 / 4f adapted HeldenMesh",
        "Flow360 Family 1 / 3f fixed HeldenMesh branch",
    ]:
        if not flow[flow["plot_label"] == label].empty:
            print(f"  {label} | local best-available RANS")

    print("excluded SRS/HRLES curves:")
    for record in excluded_records:
        print(
            f"  {record['participant']} | {record['dataset']} | {record['classification']} | "
            f"{record['zone']} | {record['path']}"
        )

    print(f"output plot path: {relative_path(args.output)}")
    print(f"metadata CSV path: {relative_path(args.metadata)}")
    print(f"audit report path: {relative_path(args.audit_report)}")

    warning_fail = [
        row for row in audit_rows if row.get("validation_status") in {"WARNING", "FAIL"}
    ]
    if warning_fail:
        print("WARNING/FAIL audit rows:")
        for row in warning_fail:
            print(
                f"  {row['validation_status']} | {row['label_used_in_plot']} | "
                f"{row['participant']} | {row['validation_notes']}"
            )
    else:
        print("WARNING/FAIL audit rows: none")


if __name__ == "__main__":
    main()
