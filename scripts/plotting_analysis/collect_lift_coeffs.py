from pathlib import Path
import csv
import sys

import flow360 as fl
import pandas as pd

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, REPO_ROOT
from cmy_normalization import correction_metadata, correct_cmy_columns

ROOT = REPO_ROOT
CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
OUTPUT_PATH = DATA_DIR / "processed" / "lift_coefficients.csv"


def average_final_window(
    df: pd.DataFrame, fraction: float = 0.1, min_points: int = 10
) -> pd.Series:
    if df.empty:
        raise ValueError("total_forces DataFrame is empty")

    n_tail = max(int(len(df) * fraction), min_points)
    n_tail = min(n_tail, len(df))

    return df.tail(n_tail).mean(numeric_only=True)


def get_case_status(case) -> str:
    info = case.info

    for attr in ["caseStatus", "combinedStatus", "status"]:
        value = getattr(info, attr, None)
        if value is not None:
            return str(value)

    return "unknown"


def main() -> None:
    if not CASE_REGISTRY_PATH.exists():
        raise FileNotFoundError(
            f"Case registry not found at {CASE_REGISTRY_PATH}\n"
            "run submit_aoa_chain.py or submit_cases.py first."
        )

    with CASE_REGISTRY_PATH.open("r", newline="") as f:
        registry_rows = list(csv.DictReader(f))

    print(f"Total cases in registry: {len(registry_rows)}")

    output_rows = []

    for row in registry_rows:
        case_id = row["case_id"]
        case_name = row["case_name"]

        print()
        print(f"Processing case {case_name} ({case_id})...")

        case = fl.Case.from_cloud(case_id)
        status = get_case_status(case)

        print(f"Case status: {status}")

        try:
            df = case.results.total_forces.as_dataframe()
        except Exception as e:
            print(f"Error retrieving total forces for case {case_name}: {e}")
            output_rows.append(
                {
                    "case_name": case_name,
                    "family": row["family"],
                    "grid_id": row["grid_id"],
                    "aoa_deg": row["aoa_deg"],
                    "case_id": case_id,
                    "parent_case_id": row.get("parent_case_id", ""),
                    "volume_mesh_id": row.get("volume_mesh_id", ""),
                    "project_id": row.get("project_id", ""),
                    "status": status,
                    "n_force_rows": 0,
                    "CL": "",
                    "CD": "",
                    "CMy": "",
                    "CMz": "",
                    "CMx": "",
                }
            )
            continue

        df = correct_cmy_columns(
            df,
            source_is_raw=True,
            add_metadata=False,
        )
        avg_forces = average_final_window(df)

        output_row = {
            "case_name": case_name,
            "family": row["family"],
            "grid_id": row["grid_id"],
            "aoa_deg": row["aoa_deg"],
            "case_id": case_id,
            "parent_case_id": row.get("parent_case_id", ""),
            "volume_mesh_id": row.get("volume_mesh_id", ""),
            "project_id": row.get("project_id", ""),
            "status": status,
            "n_force_rows": len(df),
            "CL": avg_forces.get("CL", ""),
            "CD": avg_forces.get("CD", ""),
            "CMy": avg_forces.get("CMy", ""),
            "CMz": avg_forces.get("CMz", ""),
            "CMx": avg_forces.get("CMx", ""),
        }
        output_rows.append(output_row)

        print(f"CL={output_row['CL']} | " f"CD={output_row['CD']} | " f"CMy={output_row['CMy']}")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "case_name",
        "family",
        "grid_id",
        "aoa_deg",
        "case_id",
        "parent_case_id",
        "volume_mesh_id",
        "project_id",
        "status",
        "n_force_rows",
        "CL",
        "CD",
        "CMy",
        "CMz",
        "CMx",
        *correction_metadata().keys(),
    ]

    for output_row in output_rows:
        output_row.update(correction_metadata())

    with OUTPUT_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)

    print()
    print(f"Done. Lift coefficients written at {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
