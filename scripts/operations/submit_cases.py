from pathlib import Path
import sys
import argparse
import csv
import yaml

import flow360 as fl

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import CONFIGS_DIR, DATA_DIR, REPO_ROOT

ROOT = REPO_ROOT
RUN_MATRIX_PATH = DATA_DIR / "processed" / "run_matrix.csv"
SOLVER_VERSION = "release-25.9"
BOUNDARIES_PATH = CONFIGS_DIR / "boundaries.yaml"


def load_run_matrix() -> list[dict]:
    with RUN_MATRIX_PATH.open("r", newline="") as f:
        return list(csv.DictReader(f))


def load_yaml(path: Path) -> dict:
    with path.open("r") as f:
        return yaml.safe_load(f)


def load_boundary_config() -> dict:
    return load_yaml(BOUNDARIES_PATH)


def get_surfaces_by_name(volume_mesh, names: list[str]):
    boundaries = volume_mesh.entity_info.boundaries
    by_name = {surface.name: surface for surface in boundaries}

    missing = [name for name in names if name not in by_name]
    if missing:
        raise ValueError(
            f"Missing boundary names: {missing}\n" f"Available boundary names: {sorted(by_name)}"
        )

    return [by_name[name] for name in names]


def filter_cases(rows, family=None, grid_id=None, aoa=None, limit=None):
    filtered = []

    for row in rows:
        if family is not None and int(row["family"]) != family:
            continue
        if grid_id is not None and row["grid_id"] != grid_id:
            continue
        if aoa is not None and float(row["aoa_deg"]) != aoa:
            continue
        filtered.append(row)

    if limit is not None:
        filtered = filtered[:limit]

    return filtered


def build_params(
    aoa_deg: float,
    volume_mesh,
    family: int,
    convergence_limiting_factor: float = 0.25,
    max_steps: int = 2000,
):
    reynolds_chord = 3.55e6
    mac_in = 30.0
    reynolds_per_inch = reynolds_chord / mac_in

    boundary_cfg = load_boundary_config()
    family_key = str(family)

    if family_key not in boundary_cfg["family_boundary_groups"]:
        raise ValueError(
            f"No boundary mapping found for family {family}. "
            f"Available families: {sorted(boundary_cfg['family_boundary_groups'])}"
        )

    groups = boundary_cfg["family_boundary_groups"][family_key]

    wall_surfaces = get_surfaces_by_name(volume_mesh, groups["wall"])
    freestream_surfaces = get_surfaces_by_name(volume_mesh, groups["freestream"])
    symmetry_surfaces = get_surfaces_by_name(volume_mesh, groups["symmetry"])
    output_surfaces = wall_surfaces

    print("Wall surfaces:", [s.name for s in wall_surfaces])
    print("Freestream surfaces:", [s.name for s in freestream_surfaces])
    print("Symmetry surfaces:", [s.name for s in symmetry_surfaces])
    print("Output surfaces:", [s.name for s in output_surfaces])

    with fl.imperial_unit_system:
        params = fl.SimulationParams(
            reference_geometry=fl.ReferenceGeometry(
                area=2160.0 * fl.u.inch**2,
                moment_center=[34.8082, 0.0, 0.0] * fl.u.inch,
                # HLPW6 TC1 reference dimensions:
                # CMx and CMz use the 72-inch reference semispan.
                # CMy uses the 30-inch mean aerodynamic chord.
                moment_length=[72.0, 30.0, 72.0] * fl.u.inch,
            ),
            operating_condition=fl.AerospaceCondition.from_mach_reynolds(
                mach=0.20,
                reynolds_mesh_unit=reynolds_per_inch,
                project_length_unit=1.0 * fl.u.inch,
                alpha=aoa_deg * fl.u.deg,
                beta=0.0 * fl.u.deg,
                temperature=518.67 * fl.u.rankine,
                reference_mach=0.20,
            ),
            models=[
                fl.Wall(surfaces=wall_surfaces),
                fl.Freestream(surfaces=freestream_surfaces),
                fl.SymmetryPlane(surfaces=symmetry_surfaces),
            ],
            time_stepping=fl.Steady(
                max_steps=max_steps,
                CFL=fl.AdaptiveCFL(
                    min=0.1,
                    max=10000.0,
                    max_relative_change=1.0,
                    convergence_limiting_factor=convergence_limiting_factor,
                ),
            ),
            outputs=[
                fl.SurfaceOutput(
                    surfaces=output_surfaces,
                    output_fields=["Cp", "Cf", "yPlus", "CfVec"],
                )
            ],
        )

    return params


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", type=int)
    parser.add_argument("--grid-id", "--grid_id", dest="grid_id")
    parser.add_argument("--aoa", type=float)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--volume-mesh-id")
    parser.add_argument(
        "--convergence-limiting-factor",
        type=float,
        default=0.25,
        help="Adaptive CFL convergence limiting factor. Default: 0.25",
    )
    parser.add_argument(
        "--max_steps", type=int, default=2000, help="Maximum steady solver steps. Default is 2000"
    )
    args = parser.parse_args()

    rows = load_run_matrix()
    selected = filter_cases(
        rows,
        family=args.family,
        grid_id=args.grid_id,
        aoa=args.aoa,
        limit=args.limit,
    )

    print(f"Selected {len(selected)} case(s).")

    for row in selected:
        mesh_path = ROOT / row["mesh_path"]
        case_name = row["case_name"]
        project_name = f"crm-hls-tc1-f{row['family']}-{row['grid_id']}"

        print()
        print(f"Case: {case_name}")
        print(f"Project: {project_name}")
        print(f"Mesh path: {mesh_path}")
        print(f"AOA: {row['aoa_deg']} deg")

        if not args.submit:
            print("Dry run only. Add --submit to upload mesh and create Flow360 case.")
            continue

        if args.volume_mesh_id:
            print(f"Using existing uploaded volume mesh: {args.volume_mesh_id}")
            volume_mesh = fl.VolumeMesh.from_cloud(args.volume_mesh_id)
            volume_mesh.wait()
        else:
            if not mesh_path.exists():
                print(f"Mesh file {mesh_path} does not exist. Skipping.")
                continue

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

        print("Building simulation params...")
        params = build_params(
            float(row["aoa_deg"]),
            volume_mesh,
            int(row["family"]),
            convergence_limiting_factor=args.convergence_limiting_factor,
            max_steps=args.max_steps,
        )

        print("Loading project from uploaded volume mesh...")
        project = fl.Project.from_cloud(volume_mesh.project_id)

        print("Submitting case...")
        case = project.run_case(
            params=params,
            name=case_name,
            run_async=True,
            solver_version=SOLVER_VERSION,
        )

        print("Submitted case.")
        print(case)


if __name__ == "__main__":
    main()
