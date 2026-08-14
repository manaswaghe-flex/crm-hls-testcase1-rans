from pathlib import Path
import argparse
import csv
import sys
import tarfile
import tempfile

import flow360 as fl
import numpy as np
import pandas as pd
import pyvista as pv


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT

ROOT = REPO_ROOT
CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
OUTPUT_PATH = DATA_DIR / "processed" / "skin_friction_summary.csv"
SURFACE_DOWNLOAD_DIR = OUTPUTS_DIR / "surface_results"


VTK_SUFFIXES = {".vtk", ".vtu", ".vtp", ".pvtu", ".pvtp"}


def norm_aoa(value) -> float:
    return float(value)


def load_registry() -> list[dict]:
    with CASE_REGISTRY_PATH.open("r", newline="") as f:
        return list(csv.DictReader(f))


def filter_rows(rows, family=None, grid_id=None, aoa=None, limit=None):
    filtered = []

    for row in rows:
        if family is not None and str(row["family"]) != str(family):
            continue
        if grid_id is not None and str(row["grid_id"]) != str(grid_id):
            continue
        if aoa is not None and norm_aoa(row["aoa_deg"]) != float(aoa):
            continue

        filtered.append(row)

    if limit is not None:
        filtered = filtered[:limit]

    return filtered


def download_surfaces(case_id: str) -> Path:
    case = fl.Case.from_cloud(case_id)

    case_dir = SURFACE_DOWNLOAD_DIR / f"{case_id}_surfaces"
    tar_path = case_dir / "surfaces.tar.gz"

    if tar_path.exists():
        return tar_path

    case_dir.mkdir(parents=True, exist_ok=True)
    case.results.surfaces.download(to_folder=case_dir, overwrite=True)

    if not tar_path.exists():
        raise FileNotFoundError(f"Expected surface tar not found: {tar_path}")

    return tar_path


def find_surface_files(extract_dir: Path) -> list[Path]:
    files = []

    for path in extract_dir.rglob("*"):
        if path.is_file() and path.suffix.lower() in VTK_SUFFIXES:
            files.append(path)

    return sorted(files)


def get_array_from_mesh(mesh, names):
    for name in names:
        if name in mesh.cell_data:
            return np.asarray(mesh.cell_data[name]), "cell", name
        if name in mesh.point_data:
            return np.asarray(mesh.point_data[name]), "point", name

    return None, None, None


def compute_cf_stats_for_file(path: Path) -> dict | None:
    mesh = pv.read(path)

    # Prefer scalar Cf. Fall back to magnitude of CfVec.
    cf, location, array_name = get_array_from_mesh(mesh, ["Cf", "cf", "skinFrictionCoefficient"])

    if cf is None:
        cf_vec, location, array_name = get_array_from_mesh(
            mesh, ["CfVec", "cfVec", "skinFrictionVector"]
        )
        if cf_vec is None:
            return None

        cf_vec = np.asarray(cf_vec)
        if cf_vec.ndim == 2 and cf_vec.shape[1] >= 3:
            cf = np.linalg.norm(cf_vec[:, :3], axis=1)
        else:
            cf = np.asarray(cf_vec).reshape(-1)

    cf = np.asarray(cf, dtype=float).reshape(-1)

    # Convert point data to cell data when needed so area-weighting is easier.
    if location == "point":
        mesh2 = mesh.point_data_to_cell_data()
        if array_name in mesh2.cell_data:
            arr = np.asarray(mesh2.cell_data[array_name])
            if arr.ndim == 2 and arr.shape[1] >= 3:
                cf = np.linalg.norm(arr[:, :3], axis=1)
            else:
                cf = arr.reshape(-1)
            mesh = mesh2

    sized = mesh.compute_cell_sizes(length=False, area=True, volume=False)
    area = np.asarray(sized.cell_data.get("Area", []), dtype=float)

    if len(area) == len(cf) and np.sum(area) > 0:
        cf_mean = float(np.average(cf, weights=area))
    else:
        cf_mean = float(np.mean(cf))

    return {
        "file": str(path),
        "n_values": int(len(cf)),
        "cf_mean": cf_mean,
        "cf_min": float(np.min(cf)),
        "cf_max": float(np.max(cf)),
        "cf_p95": float(np.percentile(cf, 95)),
        "array_name": array_name,
        "location": location,
    }


def compute_cf_stats_from_tar(tar_path: Path) -> dict:
    per_file = []

    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)

        with tarfile.open(tar_path, "r:gz") as tar:
            tar.extractall(tmpdir)

        surface_files = find_surface_files(tmpdir)

        if not surface_files:
            raise RuntimeError(f"No VTK/VTU/VTP files found in {tar_path}")

        for surface_file in surface_files:
            stats = compute_cf_stats_for_file(surface_file)
            if stats is not None:
                per_file.append(stats)

    if not per_file:
        raise RuntimeError(f"No Cf or CfVec arrays found in {tar_path}")

    total_values = sum(item["n_values"] for item in per_file)

    # Weighted by number of values per file. This is a practical global summary.
    cf_mean = sum(item["cf_mean"] * item["n_values"] for item in per_file) / total_values

    return {
        "cf_mean": cf_mean,
        "cf_min": min(item["cf_min"] for item in per_file),
        "cf_max": max(item["cf_max"] for item in per_file),
        "cf_p95": max(item["cf_p95"] for item in per_file),
        "n_surface_files": len(per_file),
        "n_values": total_values,
        "arrays_found": ";".join(sorted(set(item["array_name"] for item in per_file))),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--family")
    parser.add_argument("--grid-id")
    parser.add_argument("--aoa", type=float)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    rows = load_registry()
    rows = filter_rows(
        rows,
        family=args.family,
        grid_id=args.grid_id,
        aoa=args.aoa,
        limit=args.limit,
    )

    print(f"Processing {len(rows)} case(s).")

    output_rows = []

    for row in rows:
        case_id = row["case_id"]
        case_name = row["case_name"]

        print()
        print("=" * 100)
        print(f"Processing {case_name} | {case_id}")
        print("=" * 100)

        try:
            tar_path = download_surfaces(case_id)
            stats = compute_cf_stats_from_tar(tar_path)

            output_row = {
                "case_name": case_name,
                "family": row["family"],
                "grid_id": row["grid_id"],
                "aoa_deg": row["aoa_deg"],
                "case_id": case_id,
                "volume_mesh_id": row.get("volume_mesh_id", ""),
                "project_id": row.get("project_id", ""),
                "status": "ok",
                **stats,
            }

            print(
                f"Cf mean={output_row['cf_mean']:.6g} | "
                f"Cf max={output_row['cf_max']:.6g} | "
                f"files={output_row['n_surface_files']}"
            )

        except Exception as exc:
            print(f"FAILED: {type(exc).__name__}: {exc}")
            output_row = {
                "case_name": case_name,
                "family": row["family"],
                "grid_id": row["grid_id"],
                "aoa_deg": row["aoa_deg"],
                "case_id": case_id,
                "volume_mesh_id": row.get("volume_mesh_id", ""),
                "project_id": row.get("project_id", ""),
                "status": f"failed: {type(exc).__name__}: {exc}",
                "cf_mean": "",
                "cf_min": "",
                "cf_max": "",
                "cf_p95": "",
                "n_surface_files": "",
                "n_values": "",
                "arrays_found": "",
            }

        output_rows.append(output_row)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "case_name",
        "family",
        "grid_id",
        "aoa_deg",
        "case_id",
        "volume_mesh_id",
        "project_id",
        "status",
        "cf_mean",
        "cf_min",
        "cf_max",
        "cf_p95",
        "n_surface_files",
        "n_values",
        "arrays_found",
    ]

    with OUTPUT_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)

    print()
    print(f"Wrote: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
