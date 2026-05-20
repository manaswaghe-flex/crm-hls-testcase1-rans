from pathlib import Path
import argparse

import flow360 as fl


ROOT = Path(__file__).resolve().parents[1]
SOLVER_VERSION = "release-25.9"

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mesh-path",
        default="meshes/Grid_Family_1/h6c1_rans_3a/h6c1_rans_3a_1.b8.ugrid",
    )
    parser.add_argument("--submit", action="store_true")
    args = parser.parse_args()

    mesh_path = ROOT / args.mesh_path

    print(f"Mesh path: {mesh_path}")
    print(f"Exists: {mesh_path.exists()}")

    if not mesh_path.exists():
        raise FileNotFoundError(mesh_path)

    print("Creating volume mesh draft...")
    mesh = fl.VolumeMesh.from_file(
        file_name = str(mesh_path),
        project_name="crm_hls_tc1_inspect_mesh",
        length_unit='inch',
        solver_version=SOLVER_VERSION,
    )

    print()
    print("Draft object:")
    print(mesh)

    if not args.submit:
        print("Dry run only. Add --submit to upload mesh and create Flow360 case.")
        return
    
    print("Uploading/loading volume mesh...")
    submitted_mesh = mesh.submit()

    print("Submitted mesh object:")
    print(submitted_mesh)

    print()
    print("Available attributes/methods:")
    for name in dir(submitted_mesh):
        if not name.startswith("_"):
            print("-", name)



if __name__ == "__main__":
    main()