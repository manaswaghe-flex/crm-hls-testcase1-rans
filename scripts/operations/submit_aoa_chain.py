from pathlib import Path
import argparse
import csv
import sys

import flow360 as fl

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR
from operations.submit_cases import (
    ROOT,
    SOLVER_VERSION,
    load_run_matrix,
    filter_cases,
    build_params,
)

CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"


def append_case_registry(row: dict) -> None:
    CASE_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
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

    file_exists = CASE_REGISTRY_PATH.exists()

    with CASE_REGISTRY_PATH.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)

        if not file_exists:
            writer.writeheader()

        writer.writerow(row)


def sort_by_aoa(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda row: float(row["aoa_deg"]))


def load_or_upload_volume_mesh(row: dict, volume_mesh_id: str | None) -> str:
    mesh_path = ROOT / row["mesh_path"]
    project_name = f"crm_hls_tc1_f{row['family']}-{row['grid_id']}"

    if volume_mesh_id:
        print(f"Using existing uploaded volume mesh: {volume_mesh_id}")
        volume_mesh = fl.VolumeMesh.from_cloud(volume_mesh_id)
        volume_mesh.wait()
        return volume_mesh

    if not mesh_path.exists():
        raise FileNotFoundError(mesh_path)

    print("Creating volume mesh draft...")
    volume_mesh_draft = fl.VolumeMesh.from_file(
        file_name=str(mesh_path),
        project_name=project_name,
        length_unit="inch",
        solver_version=SOLVER_VERSION,
    )

    print("Submitting volume mesh draft...")
    volume_mesh = volume_mesh_draft.submit()
    volume_mesh.wait()
    return volume_mesh


def main() -> None:
    parser = argparse.ArgumentParser(description="Submit a forked AOA chain for one grid.")
    parser.add_argument("--family", type=int, required=True)
    parser.add_argument("--grid-id", dest="grid_id", required=True)
    parser.add_argument("--volume-mesh-id")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument(
        "--no-wait",
        action="store_true",
        help="Submit only the first case without waiting/forking. Mostly for debugging",
    )
    parser.add_argument(
        "--convergence-limiting-factor",
        type=float,
        default=0.25,
        help="Adaptive CFL convergence limiting factor. Default: 0.25",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=2000,
        help="Maximum steady solver steps. Default: 2000",
    )

    args = parser.parse_args()

    rows = load_run_matrix()
    selected = filter_cases(
        rows,
        family=args.family,
        grid_id=args.grid_id,
    )
    selected = sort_by_aoa(selected)

    print(f"Selected {len(selected)} case(s) for family {args.family} grid {args.grid_id}.")
    for row in selected:
        print(
            f" {row['case_name']} | Family={row['family']} | AOA: {row['aoa_deg']} deg | Grid: {row['grid_id']} "
        )

    if not selected:
        print("No cases to submit. Exiting. Check --family and --grid-id.")

    if not args.submit:
        print()
        print("Dry run only. Add --submit to upload meshes and create Flow360 cases.")
        return

    first_row = selected[0]
    volume_mesh = load_or_upload_volume_mesh(first_row, args.volume_mesh_id)

    print()
    print("Loading project from uploaded volume mesh...")
    project = fl.Project.from_cloud(volume_mesh.project_id)

    previous_case = None

    for i, row in enumerate(selected):
        aoa = float(row["aoa_deg"])
        case_name = row["case_name"]

        print()
        print("=" * 80)
        print(f"Submitting case {i+1}/{len(selected)}: {case_name} | AOA: {aoa} deg")
        print(f"Fork from: {previous_case.id if previous_case else 'None - cold start'}")
        print("=" * 80)

        print("building Simulation Params...")
        params = build_params(
            float(row["aoa_deg"]),
            volume_mesh,
            int(row["family"]),
            convergence_limiting_factor=args.convergence_limiting_factor,
            max_steps=args.max_steps,
        )

        print("Submitting case...")
        case = project.run_case(
            params=params,
            name=case_name,
            run_async=True,
            fork_from=previous_case if previous_case else None,
            solver_version=SOLVER_VERSION,
        )

        print("Submitted case:")
        print(case)

        append_case_registry(
            {
                "case_name": case_name,
                "family": row["family"],
                "grid_id": row["grid_id"],
                "aoa_deg": row["aoa_deg"],
                "mesh_path": row["mesh_path"],
                "volume_mesh_id": volume_mesh.id,
                "project_id": project.id,
                "case_id": case.id,
                "parent_case_id": previous_case.id if previous_case else "",
                "status": "submitted",
            }
        )

        if args.no_wait:
            print("No wait specified, stopping after first submission.")
            break

        print("Waiting for case to complete before submitting next case in chain...")
        case.wait()

        print(f"Case finished or stopped waiting. Refreshing case object...")
        case = fl.Case.from_cloud(case.id)
        print(case.info)

        previous_case = case

    print()
    print(f"Done. Registry written/appended at {CASE_REGISTRY_PATH}")


if __name__ == "__main__":
    main()
