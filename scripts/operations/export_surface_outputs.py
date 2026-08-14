from __future__ import annotations

import argparse
import csv
import shutil
import tarfile
from pathlib import Path
import sys


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT

ROOT = REPO_ROOT
CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
OUTPUT_DIR = OUTPUTS_DIR / "surface_outputs"
RAW_DIR = OUTPUT_DIR / "raw"
EXTRACTED_DIR = OUTPUT_DIR / "extracted"
INDEX_PATH = OUTPUT_DIR / "surface_output_index.csv"
LEGACY_SURFACE_DIR = OUTPUTS_DIR / "surface_results"

PARAVIEW_SUFFIXES = {".pvtu", ".vtu", ".pvtp", ".vtp", ".vtk"}
SINGLE_FILE_SUFFIXES = {".vtu", ".vtp", ".vtk"}
FIELD_TARGETS = ["CfVec", "Cf", "Cp", "yPlus"]
DEFAULT_RECOMMENDED_FIELDS = ["CfVec", "Cf"]

LARGEST_GRID_BY_FAMILY = {
    "1": ("3g", "3f"),
    "2": ("4f",),
    "3": ("F1_D",),
    "4": ("F2_D",),
}

INDEX_COLUMNS = [
    "case_name",
    "family",
    "grid_id",
    "aoa_deg",
    "case_id",
    "volume_mesh_id",
    "project_id",
    "tar_path",
    "extract_dir",
    "paraview_file",
    "file_type",
    "fields_found",
    "recommended_field",
    "status",
]


def warn(message: str) -> None:
    print(f"WARNING: {message}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and extract Flow360 surface outputs for ParaView."
    )
    parser.add_argument("--family", action="append", help="Filter to a family. Can be repeated.")
    parser.add_argument("--grid-id", action="append", help="Filter to a grid ID. Can be repeated.")
    parser.add_argument(
        "--aoa", action="append", type=float, help="Filter to an AoA. Can be repeated."
    )
    parser.add_argument("--case-id", action="append", help="Filter to a case ID. Can be repeated.")
    parser.add_argument(
        "--largest-only", action="store_true", help="Keep only configured largest grids."
    )
    parser.add_argument("--limit", type=int, help="Limit selected cases after filtering.")
    parser.add_argument(
        "--overwrite", action="store_true", help="Redownload and re-extract outputs."
    )
    parser.add_argument(
        "--list-only", action="store_true", help="Print selected cases without downloading."
    )
    parser.add_argument(
        "--extract-only",
        action="store_true",
        help="Do not download; only extract existing surfaces.tar.gz files.",
    )
    parser.add_argument(
        "--field-hint",
        nargs="*",
        default=None,
        metavar="FIELD",
        help="Preferred field(s) for recommended_field. Defaults to CfVec, then Cf.",
    )
    return parser.parse_args()


def split_values(values: list[str] | None) -> list[str]:
    if not values:
        return []

    split = []
    for value in values:
        split.extend(part.strip() for part in str(value).split(","))
    return [value for value in split if value]


def safe_name(value: object) -> str:
    text = str(value)
    return "".join(char if char.isalnum() or char in "._-" else "_" for char in text).strip("_")


def format_aoa(value: object) -> str:
    try:
        aoa = float(value)
    except (TypeError, ValueError):
        return str(value)
    if aoa.is_integer():
        return str(int(aoa))
    return f"{aoa:g}"


def load_registry() -> list[dict]:
    if not CASE_REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Case registry not found at {CASE_REGISTRY_PATH}")

    with CASE_REGISTRY_PATH.open("r", newline="") as f:
        rows = list(csv.DictReader(f))

    required = [
        "case_name",
        "family",
        "grid_id",
        "aoa_deg",
        "case_id",
        "volume_mesh_id",
        "project_id",
    ]
    missing = [name for name in required if rows and name not in rows[0]]
    if missing:
        raise ValueError(f"Case registry is missing required columns: {missing}")

    return rows


def filter_rows(rows: list[dict], args: argparse.Namespace) -> list[dict]:
    families = split_values(args.family)
    grid_ids = split_values(args.grid_id)
    case_ids = split_values(args.case_id)
    aoas = args.aoa or []

    selected = []
    for row in rows:
        if families and str(row.get("family", "")) not in families:
            continue
        if grid_ids and str(row.get("grid_id", "")) not in grid_ids:
            continue
        if case_ids and str(row.get("case_id", "")) not in case_ids:
            continue
        if aoas:
            try:
                row_aoa = float(row.get("aoa_deg", "nan"))
            except ValueError:
                continue
            if not any(abs(row_aoa - float(aoa)) < 1.0e-9 for aoa in aoas):
                continue
        selected.append(row)

    if args.largest_only:
        selected = select_largest_meshes(selected, warn_missing=True)

    selected = sorted(
        selected,
        key=lambda row: (
            family_sort_key(str(row.get("family", ""))),
            str(row.get("grid_id", "")),
            float(row.get("aoa_deg", 0.0)),
            str(row.get("case_name", "")),
        ),
    )

    if args.limit is not None:
        selected = selected[: args.limit]

    return selected


def family_sort_key(family: str) -> tuple[int, str]:
    try:
        return int(family), family
    except ValueError:
        return 999, family


def select_largest_meshes(rows: list[dict], warn_missing: bool) -> list[dict]:
    by_family: dict[str, list[dict]] = {}
    for row in rows:
        by_family.setdefault(str(row.get("family", "")), []).append(row)

    selected = []
    for family, family_rows in by_family.items():
        candidates = LARGEST_GRID_BY_FAMILY.get(family)
        if not candidates:
            if warn_missing:
                warn(f"No largest-grid mapping configured for family {family}; skipping.")
            continue

        for grid_id in candidates:
            matches = [row for row in family_rows if str(row.get("grid_id", "")) == grid_id]
            if matches:
                selected.extend(matches)
                break
        else:
            if warn_missing:
                warn(f"No largest grid {candidates} found for family {family} after filters.")

    return selected


def print_selected_cases(rows: list[dict]) -> None:
    print(f"Selected cases: {len(rows)}")
    for row in rows:
        print(
            f"{row.get('case_name')} | family={row.get('family')} | "
            f"grid={row.get('grid_id')} | AoA={format_aoa(row.get('aoa_deg'))} | "
            f"case_id={row.get('case_id')}"
        )


def raw_case_dir(row: dict) -> Path:
    return RAW_DIR / safe_name(row["case_name"])


def extracted_case_dir(row: dict) -> Path:
    return EXTRACTED_DIR / safe_name(row["case_name"])


def expected_tar_path(row: dict) -> Path:
    return raw_case_dir(row) / "surfaces.tar.gz"


def legacy_tar_path(row: dict) -> Path:
    return LEGACY_SURFACE_DIR / f"{row['case_id']}_surfaces" / "surfaces.tar.gz"


def find_existing_tar(row: dict, overwrite: bool) -> Path | None:
    tar_path = expected_tar_path(row)
    if tar_path.exists() and not overwrite:
        return tar_path

    legacy_path = legacy_tar_path(row)
    if legacy_path.exists() and not overwrite:
        tar_path.parent.mkdir(parents=True, exist_ok=True)
        if not tar_path.exists():
            try:
                shutil.copy2(legacy_path, tar_path)
                print(f"Copied legacy tar into raw output: {tar_path}")
            except Exception as exc:
                warn(f"Could not copy legacy tar {legacy_path}: {type(exc).__name__}: {exc}")
                return legacy_path
        return tar_path

    return None


def download_surfaces(row: dict, overwrite: bool) -> Path:
    existing = find_existing_tar(row, overwrite=overwrite)
    if existing is not None:
        print(f"Using existing surface tar: {existing}")
        return existing

    try:
        import flow360 as fl
    except Exception as exc:
        raise RuntimeError(f"Could not import flow360: {type(exc).__name__}: {exc}") from exc

    case_id = row["case_id"]
    tar_path = expected_tar_path(row)
    case_dir = tar_path.parent
    case_dir.mkdir(parents=True, exist_ok=True)

    print(f"Downloading surfaces for {row['case_name']} to {case_dir}")
    case = fl.Case.from_cloud(case_id)
    case.results.surfaces.download(to_folder=case_dir, overwrite=overwrite)

    if tar_path.exists():
        return tar_path

    tar_candidates = sorted(case_dir.glob("*.tar.gz"))
    if len(tar_candidates) == 1:
        warn(f"Expected {tar_path.name}, found {tar_candidates[0].name}; using that tar.")
        return tar_candidates[0]

    raise FileNotFoundError(f"Expected surface tar not found: {tar_path}")


def tar_for_extract_only(row: dict, overwrite: bool) -> Path:
    existing = find_existing_tar(row, overwrite=False)
    if existing is not None:
        return existing

    tar_path = expected_tar_path(row)
    if overwrite and tar_path.exists():
        return tar_path

    raise FileNotFoundError(f"No existing surfaces.tar.gz found for {row['case_name']}")


def is_safe_tar_member(destination: Path, member_name: str) -> bool:
    destination = destination.resolve()
    member_path = (destination / member_name).resolve()
    return member_path == destination or destination in member_path.parents


def extract_tar(tar_path: Path, extract_dir: Path, overwrite: bool) -> None:
    if extract_dir.exists() and overwrite:
        shutil.rmtree(extract_dir)

    existing_files = list(extract_dir.rglob("*")) if extract_dir.exists() else []
    existing_paraview = find_paraview_files(extract_dir) if extract_dir.exists() else []
    if existing_files and existing_paraview and not overwrite:
        print(f"Using existing extraction: {extract_dir}")
        return

    extract_dir.mkdir(parents=True, exist_ok=True)
    print(f"Extracting {tar_path} to {extract_dir}")

    with tarfile.open(tar_path, "r:gz") as tar:
        members = tar.getmembers()
        unsafe = [
            member.name for member in members if not is_safe_tar_member(extract_dir, member.name)
        ]
        if unsafe:
            raise RuntimeError(f"Unsafe paths in tar archive: {unsafe[:5]}")
        tar.extractall(extract_dir, members=members)


def find_paraview_files(extract_dir: Path) -> list[Path]:
    if not extract_dir.exists():
        return []
    return sorted(
        path
        for path in extract_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in PARAVIEW_SUFFIXES
    )


def file_sort_key(path: Path) -> tuple[int, str]:
    suffix_priority = {
        ".pvtu": 0,
        ".pvtp": 1,
        ".vtu": 2,
        ".vtp": 3,
        ".vtk": 4,
    }
    return suffix_priority.get(path.suffix.lower(), 99), str(path)


def representative_file(files: list[Path]) -> Path | None:
    single_files = [path for path in files if path.suffix.lower() in SINGLE_FILE_SUFFIXES]
    if single_files:
        return sorted(single_files, key=file_sort_key)[0]
    if files:
        return sorted(files, key=file_sort_key)[0]
    return None


def recommended_paraview_file(files: list[Path]) -> Path | None:
    if not files:
        return None
    return sorted(files, key=file_sort_key)[0]


def load_pyvista():
    try:
        import pyvista as pv
    except Exception as exc:
        warn(f"pyvista is not available; fields_found will be blank: {type(exc).__name__}: {exc}")
        return None
    return pv


def detect_fields(files: list[Path]) -> list[str]:
    pv = load_pyvista()
    if pv is None:
        return []

    probe_file = representative_file(files)
    if probe_file is None:
        return []

    try:
        mesh = pv.read(probe_file)
    except Exception as exc:
        warn(f"Could not inspect fields in {probe_file}: {type(exc).__name__}: {exc}")
        return []

    fields = sorted(set(mesh.point_data.keys()) | set(mesh.cell_data.keys()))
    return [str(field) for field in fields]


def choose_recommended_field(fields_found: list[str], field_hints: list[str]) -> str:
    if not fields_found:
        return field_hints[0] if field_hints else ""

    fields_by_lower = {field.lower(): field for field in fields_found}

    for candidate in field_hints:
        match = fields_by_lower.get(candidate.lower())
        if match is not None:
            return match

    for candidate in FIELD_TARGETS:
        match = fields_by_lower.get(candidate.lower())
        if match is not None:
            return match

    return ""


def make_index_row(
    row: dict,
    tar_path: Path | str,
    extract_dir: Path | str,
    paraview_file: Path | str,
    fields_found: list[str],
    recommended_field: str,
    status: str,
) -> dict:
    paraview_path = Path(paraview_file) if paraview_file else None
    return {
        "case_name": row.get("case_name", ""),
        "family": row.get("family", ""),
        "grid_id": row.get("grid_id", ""),
        "aoa_deg": row.get("aoa_deg", ""),
        "case_id": row.get("case_id", ""),
        "volume_mesh_id": row.get("volume_mesh_id", ""),
        "project_id": row.get("project_id", ""),
        "tar_path": str(tar_path) if tar_path else "",
        "extract_dir": str(extract_dir) if extract_dir else "",
        "paraview_file": str(paraview_file) if paraview_file else "",
        "file_type": paraview_path.suffix.lower().lstrip(".") if paraview_path else "",
        "fields_found": ";".join(fields_found),
        "recommended_field": recommended_field,
        "status": status,
    }


def write_index(rows: list[dict]) -> None:
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with INDEX_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=INDEX_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def process_case(row: dict, args: argparse.Namespace, field_hints: list[str]) -> list[dict]:
    case_name = row["case_name"]
    print()
    print("=" * 100)
    print(
        f"{case_name} | family={row.get('family')} | grid={row.get('grid_id')} | "
        f"AoA={format_aoa(row.get('aoa_deg'))} | case_id={row.get('case_id')}"
    )
    print("=" * 100)

    extract_dir = extracted_case_dir(row)
    tar_path: Path | None = None

    try:
        if args.extract_only:
            tar_path = tar_for_extract_only(row, overwrite=args.overwrite)
            print(f"Using existing tar for extract-only mode: {tar_path}")
        else:
            tar_path = download_surfaces(row, overwrite=args.overwrite)

        extract_tar(tar_path, extract_dir, overwrite=args.overwrite)
        paraview_files = find_paraview_files(extract_dir)

        if not paraview_files:
            warn(f"No ParaView-readable files found for {case_name} in {extract_dir}")
            return [
                make_index_row(
                    row=row,
                    tar_path=tar_path,
                    extract_dir=extract_dir,
                    paraview_file="",
                    fields_found=[],
                    recommended_field="",
                    status="failed: no ParaView-readable files found",
                )
            ]

        paraview_files = sorted(paraview_files, key=file_sort_key)
        fields_found = detect_fields(paraview_files)
        recommended_field = choose_recommended_field(fields_found, field_hints)
        open_file = recommended_paraview_file(paraview_files) or paraview_files[0]

        print(f"Downloaded/extracted path: {extract_dir}")
        print(f"ParaView file to open: {open_file}")
        print(f"Available fields: {fields_found if fields_found else 'not inspected'}")
        print(f"Recommended field: {recommended_field or 'CfVec if present, else Cf'}")
        print(f"ParaView-readable files found: {len(paraview_files)}")

        return [
            make_index_row(
                row=row,
                tar_path=tar_path,
                extract_dir=extract_dir,
                paraview_file=path,
                fields_found=fields_found,
                recommended_field=recommended_field,
                status="ok",
            )
            for path in paraview_files
        ]

    except Exception as exc:
        warn(f"{case_name} failed: {type(exc).__name__}: {exc}")
        return [
            make_index_row(
                row=row,
                tar_path=tar_path or "",
                extract_dir=extract_dir,
                paraview_file="",
                fields_found=[],
                recommended_field="",
                status=f"failed: {type(exc).__name__}: {exc}",
            )
        ]


def normalize_field_hints(values: list[str] | None) -> list[str]:
    hints = split_values(values)
    return hints or DEFAULT_RECOMMENDED_FIELDS


def main() -> None:
    args = parse_args()
    if args.list_only and args.extract_only:
        raise ValueError("--list-only and --extract-only cannot be used together.")

    registry_rows = load_registry()
    selected_rows = filter_rows(registry_rows, args)

    if args.list_only:
        print_selected_cases(selected_rows)
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Total cases in registry: {len(registry_rows)}")
    print(f"Selected cases: {len(selected_rows)}")
    if args.extract_only:
        print("Mode: extract-only; no Flow360 downloads will be attempted.")

    field_hints = normalize_field_hints(args.field_hint)
    index_rows: list[dict] = []

    for row in selected_rows:
        index_rows.extend(process_case(row, args, field_hints))

    write_index(index_rows)

    failed_cases = sum(1 for row in index_rows if str(row["status"]).startswith("failed"))
    ok_files = sum(1 for row in index_rows if row["status"] == "ok")

    print()
    print("Final summary")
    print(f"cases selected: {len(selected_rows)}")
    print(f"index rows written: {len(index_rows)}")
    print(f"ParaView-readable file rows: {ok_files}")
    print(f"failed rows: {failed_cases}")
    print(f"index CSV: {INDEX_PATH}")
    print()
    print(
        "Open the paraview_file path in ParaView. Use Surface coloring by CfVec or Cf. "
        "For separation visualization, use CfVec magnitude or LIC/vector visualization if available."
    )


if __name__ == "__main__":
    main()
