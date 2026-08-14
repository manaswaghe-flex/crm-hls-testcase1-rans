from pathlib import Path
import argparse
import csv
import sys

import flow360 as fl


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, REPO_ROOT

ROOT = REPO_ROOT
CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"


FIELDNAMES = [
    "case_name",
    "family",
    "grid_id",
    "aoa_deg",
    "mesh_path",
    "volume_mesh_id",
    "project_id",
    "case_id",
    "parent_case_id",
    "status",
]


def append_registry(row: dict) -> None:
    CASE_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    file_exists = CASE_REGISTRY_PATH.exists()

    with CASE_REGISTRY_PATH.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)

        if not file_exists:
            writer.writeheader()

        writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Add a manually submitted Flow360 case to case_registry.csv."
    )
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--family", type=int, required=True)
    parser.add_argument("--grid-id", required=True)
    parser.add_argument("--aoa", type=float, required=True)
    parser.add_argument("--mesh-path", required=True)
    parser.add_argument("--volume-mesh-id", required=True)
    parser.add_argument("--parent-case-id", default="")
    args = parser.parse_args()

    case = fl.Case.from_cloud(args.case_id)
    info = case.info

    mesh = fl.VolumeMesh.from_cloud(args.volume_mesh_id)
    mesh.wait()

    case_name = getattr(info, "name", None) or getattr(info, "caseName", None)
    if not case_name:
        case_name = f"tc1_f{args.family}_{args.grid_id}_aoa{int(args.aoa)}"

    status = str(getattr(info, "caseStatus", None) or getattr(info, "status", None) or "manual")

    row = {
        "case_name": case_name,
        "family": args.family,
        "grid_id": args.grid_id,
        "aoa_deg": int(args.aoa) if args.aoa.is_integer() else args.aoa,
        "mesh_path": args.mesh_path,
        "volume_mesh_id": mesh.id,
        "project_id": mesh.project_id,
        "case_id": args.case_id,
        "parent_case_id": args.parent_case_id,
        "status": status,
    }

    append_registry(row)

    print("Registered manual case:")
    for key in FIELDNAMES:
        print(f"{key}: {row[key]}")


if __name__ == "__main__":
    main()
