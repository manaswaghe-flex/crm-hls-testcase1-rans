from pathlib import Path
import argparse
import csv
import sys

import flow360 as fl

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR

CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check Flow360 case status for registered cases.")
    parser.add_argument(
        "--case-name",
        action="append",
        help="Filter by exact case name. Can be repeated.",
    )
    parser.add_argument(
        "--case-id",
        action="append",
        help="Filter by exact case ID. Can be repeated.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not CASE_REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Case registry not found at {CASE_REGISTRY_PATH}")

    with CASE_REGISTRY_PATH.open("r", newline="") as f:
        rows = list(csv.DictReader(f))

    if args.case_name:
        names = set(args.case_name)
        rows = [row for row in rows if row.get("case_name") in names]
    if args.case_id:
        case_ids = set(args.case_id)
        rows = [row for row in rows if row.get("case_id") in case_ids]

    print(f"Total cases in registry: {len(rows)}")
    print()

    for row in rows:
        case_id = row["case_id"]
        case_name = row["case_name"]

        try:
            case = fl.Case.from_cloud(case_id)
            info = case.info

            print(
                f"{case_name} | "
                f"family={row['family']} | "
                f"grid={row['grid_id']} | "
                f"aoa={row['aoa_deg']} | "
                f"status={getattr(info, 'status', None)} | "
                f"caseStatus={getattr(info, 'caseStatus', None)} | "
                f"success={getattr(info, 'success', None)} | "
                f"errorType={getattr(info, 'errorType', None)}"
            )

        except Exception as exc:
            print(
                f"{case_name} | "
                f"family={row.get('family')} | "
                f"grid={row.get('grid_id')} | "
                f"aoa={row.get('aoa_deg')} | "
                f"case_id={case_id} | "
                f"STATUS_READ_FAILED | {type(exc).__name__}: {exc}"
            )


if __name__ == "__main__":
    main()
