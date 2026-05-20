from pathlib import Path
import csv

import flow360 as fl

from submit_cases import ROOT
from submit_aoa_chain import CASE_REGISTRY_PATH

def main() -> None:
    if not CASE_REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Case registry not found at {CASE_REGISTRY_PATH}")
    
    with CASE_REGISTRY_PATH.open("r", newline="") as f:
        rows = list(csv.DictReader(f))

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

if __name__ == "__main__":    main()
