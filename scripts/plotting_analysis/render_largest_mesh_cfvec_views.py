#!/usr/bin/env python3
"""Batch render largest-mesh CfVec magnitude surface views."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys
from typing import Any


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT

ROOT = REPO_ROOT
CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
SURFACE_ROOT = OUTPUTS_DIR / "surface_outputs" / "extracted"
OUTPUT_ROOT = OUTPUTS_DIR / "skin_friction" / "largest_meshes" / "cfvec_views"
INDEX_PATH = OUTPUT_ROOT / "index.csv"

AOAS = [10, 15, 20, 25, 30, 35]
VIEWS = ["top", "bottom"]
SURFACE_IDS = {"surface_1", "surface_2", "surface_3", "surface_4", "surface_6"}
CLIM = [0.0, 0.008]
CMAP_CANDIDATES = ("turbo", "jet")
WINDOW_SIZE = (1800, 1200)

CASE_SPECS = [
    {
        "family": "1",
        "grid_id": "3f",
        "label": "R.1.TC1.01 / 3f",
        "aoa_cases": {
            10: ["tc1_f1_3f_aoa10"],
            15: ["tc1_f1_3f_aoa15"],
            20: ["tc1_f1_3f_aoa20"],
            25: ["tc1_f1_3f_aoa25"],
            30: ["tc1_f1_3f_aoa30"],
            35: [
                "tc1_f1_3f_aoa35_10k",
                "tc1_f1_3f_aoa35",
            ],
        },
    },
    {
        "family": "2",
        "grid_id": "4f",
        "label": "R.2.TC1.02 / 4f",
        "aoa_cases": {
            10: ["tc1_f2_4f_aoa10"],
            15: ["tc1_f2_4f_aoa15"],
            20: ["tc1_f2_4f_aoa20"],
            25: ["tc1_f2_4f_aoa25"],
            30: ["tc1_f2_4f_aoa30"],
            35: [
                "tc1_f2_4f_aoa35_10k",
                "tc1_f2_4f_aoa35",
            ],
        },
    },
    {
        "family": "3",
        "grid_id": "F1_D",
        "label": "R.1.TC1.03 / F1_D",
        "aoa_cases": {
            10: ["tc1_f3_F1_D_aoa10"],
            15: ["tc1_f3_F1_D_aoa15"],
            20: ["tc1_f3_F1_D_aoa20"],
            25: ["tc1_f3_F1_D_aoa25"],
            30: ["tc1_f3_F1_D_aoa30"],
            35: [
                "tc1_f3_F1_D_aoa35_20k",
                "tc1_f3_F1_D_aoa35_10k",
                "tc1_f3_F1_D_aoa35",
            ],
        },
    },
    {
        "family": "4",
        "grid_id": "F2_D",
        "label": "R.1.TC1.04 / F2_D",
        "aoa_cases": {
            10: ["tc1_f4_F2_D_aoa10"],
            15: ["tc1_f4_F2_D_aoa15"],
            20: ["tc1_f4_F2_D_aoa20"],
            25: ["tc1_f4_F2_D_aoa25"],
            30: ["tc1_f4_F2_D_aoa30"],
            35: [
                "tc1_f4_F2_D_aoa35_20k",
                "tc1_f4_F2_D_aoa35_10k",
                "tc1_f4_F2_D_aoa35",
            ],
        },
    },
]

INDEX_COLUMNS = [
    "family",
    "grid_id",
    "label",
    "aoa_deg",
    "case_name",
    "case_id",
    "view",
    "surface_dir",
    "image_path",
    "field_used",
    "scalar_min",
    "scalar_max",
    "status",
    "message",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render top/bottom CfVec magnitude views for largest CRM-HLS meshes."
    )
    parser.add_argument("--aoa", action="append", type=int, help="AoA filter. Can be repeated.")
    parser.add_argument("--family", action="append", help="Family filter. Can be repeated.")
    parser.add_argument("--grid-id", action="append", help="Grid ID filter. Can be repeated.")
    parser.add_argument(
        "--view",
        action="append",
        choices=VIEWS,
        help="View filter. Can be repeated.",
    )
    parser.add_argument("--download-missing", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--with-title", action="store_true")
    parser.add_argument("--list-only", action="store_true")
    return parser.parse_args()


def split_filters(values: list[str] | None) -> set[str]:
    if not values:
        return set()
    result: set[str] = set()
    for value in values:
        result.update(part.strip() for part in str(value).split(",") if part.strip())
    return result


def load_registry() -> dict[str, dict[str, str]]:
    if not CASE_REGISTRY_PATH.exists():
        raise FileNotFoundError(CASE_REGISTRY_PATH)
    with CASE_REGISTRY_PATH.open(newline="") as csv_file:
        rows = list(csv.DictReader(csv_file))
    return {row["case_name"]: row for row in rows}


def choose_case_name(candidates: list[str], registry: dict[str, dict[str, str]]) -> str:
    for candidate in candidates:
        if candidate in registry:
            return candidate
    return candidates[0]


def selected_cases(
    args: argparse.Namespace, registry: dict[str, dict[str, str]]
) -> list[dict[str, Any]]:
    family_filter = split_filters(args.family)
    grid_filter = split_filters(args.grid_id)
    aoa_filter = set(args.aoa or [])

    selected: list[dict[str, Any]] = []
    for spec in CASE_SPECS:
        if family_filter and spec["family"] not in family_filter:
            continue
        if grid_filter and spec["grid_id"] not in grid_filter:
            continue
        for aoa in AOAS:
            if aoa_filter and aoa not in aoa_filter:
                continue
            case_name = choose_case_name(spec["aoa_cases"][aoa], registry)
            row = registry.get(case_name, {})
            selected.append(
                {
                    "family": spec["family"],
                    "grid_id": spec["grid_id"],
                    "label": spec["label"],
                    "aoa_deg": aoa,
                    "case_name": case_name,
                    "case_id": row.get("case_id", ""),
                }
            )
    return selected


def selected_views(args: argparse.Namespace) -> list[str]:
    return args.view or VIEWS


def safe_surface_files(case_name: str) -> list[Path]:
    surface_dir = SURFACE_ROOT / case_name
    if not surface_dir.exists():
        return []

    pvtus = sorted(surface_dir.glob("surface_*.pvtu"))
    preferred_pvtus = [path for path in pvtus if path.stem in SURFACE_IDS]
    if preferred_pvtus:
        return preferred_pvtus
    if pvtus:
        return pvtus

    vtus = [
        path
        for path in sorted(surface_dir.glob("surface_*.vtu"))
        if path.stem in SURFACE_IDS or path.stem.replace("_proc0", "") in SURFACE_IDS
    ]
    if vtus:
        return vtus

    return sorted(surface_dir.glob("surface_*.vtu"))


def relative_path(path: Path | str) -> str:
    path = Path(path)
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def list_selected(cases: list[dict[str, Any]], views: list[str]) -> None:
    print(f"Selected cases: {len(cases)}")
    print(f"Selected views: {', '.join(views)}")
    print(f"Expected images: {len(cases) * len(views)}")
    for case in cases:
        files = safe_surface_files(case["case_name"])
        availability = "surfaces present" if files else "surfaces missing"
        print(
            f"{case['case_name']} | family={case['family']} | grid={case['grid_id']} | "
            f"AoA={case['aoa_deg']} | case_id={case['case_id']} | {availability}"
        )


def load_pyvista_and_numpy() -> tuple[Any, Any]:
    os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")
    try:
        import numpy as np
        import pyvista as pv
    except Exception as exc:
        raise SystemExit(
            "ERROR: pyvista is required to render snapshots. Install it with: pip install pyvista\n"
            f"{type(exc).__name__}: {exc}"
        ) from exc
    pv.OFF_SCREEN = True
    return pv, np


def resolve_colormap() -> str:
    try:
        import matplotlib.pyplot as plt

        for name in CMAP_CANDIDATES:
            try:
                plt.get_cmap(name)
                return name
            except ValueError:
                continue
    except Exception:
        pass
    return "jet"


def download_surfaces(case: dict[str, Any]) -> tuple[bool, str]:
    if not case.get("case_id"):
        return False, "case_id missing from registry; cannot download surfaces"
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "operations" / "export_surface_outputs.py"),
        "--case-id",
        str(case["case_id"]),
        "--field-hint",
        "CfVec",
        "Cf",
    ]
    try:
        result = subprocess.run(
            cmd,
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
    except Exception as exc:
        return False, f"download subprocess failed: {type(exc).__name__}: {exc}"
    if result.returncode != 0:
        tail = "\n".join(result.stdout.splitlines()[-10:])
        return False, f"download failed with exit code {result.returncode}: {tail}"

    if not safe_surface_files(case["case_name"]):
        tail = "\n".join(result.stdout.splitlines()[-12:])
        return (
            False,
            "download subprocess completed, but no renderable surface_*.pvtu/.vtu "
            f"files were found. Output tail: {tail}",
        )

    return True, "downloaded/extracted missing surfaces"


def combined_dataset(dataset: Any) -> Any:
    if hasattr(dataset, "point_data") and hasattr(dataset, "cell_data"):
        return dataset
    if hasattr(dataset, "combine"):
        try:
            return dataset.combine()
        except Exception:
            return dataset
    return dataset


def find_array(mesh: Any, field: str) -> tuple[str, str, Any]:
    if field in mesh.point_data:
        return "point", field, mesh.point_data[field]
    if field in mesh.cell_data:
        return "cell", field, mesh.cell_data[field]
    field_lower = field.lower()
    for name in mesh.point_data:
        if str(name).lower() == field_lower:
            return "point", str(name), mesh.point_data[name]
    for name in mesh.cell_data:
        if str(name).lower() == field_lower:
            return "cell", str(name), mesh.cell_data[name]
    raise KeyError(field)


def add_cfvec_magnitude(mesh: Any, np: Any) -> tuple[str, str, Any, str]:
    try:
        location, actual_field, values = find_array(mesh, "CfVec")
        values = np.asarray(values)
        if values.ndim == 2 and values.shape[1] >= 3:
            scalar_values = np.linalg.norm(values[:, :3], axis=1)
        elif values.ndim == 1 and values.size % 3 == 0:
            reshaped = values.reshape((-1, 3))
            scalar_values = np.linalg.norm(reshaped[:, :3], axis=1)
        else:
            raise ValueError(f"CfVec has unsupported shape {values.shape}")
        scalar_name = "CfVec_magnitude"
        if location == "point":
            mesh.point_data[scalar_name] = scalar_values
        else:
            mesh.cell_data[scalar_name] = scalar_values
        return scalar_name, "CfVec_magnitude", scalar_values, ""
    except Exception as cfvec_exc:
        try:
            location, actual_field, values = find_array(mesh, "Cf")
        except Exception:
            raise RuntimeError(
                f"CfVec missing/unusable and Cf fallback unavailable: {cfvec_exc}"
            ) from cfvec_exc
        scalar_values = np.asarray(values).reshape(-1)
        return (
            actual_field,
            "Cf_fallback",
            scalar_values,
            "WARNING: CfVec missing; rendered Cf fallback",
        )


def scalar_bar_args() -> dict[str, object]:
    return {
        "title": "CfVec",
        "title_font_size": 22,
        "label_font_size": 16,
        "vertical": False,
        "position_x": 0.30,
        "position_y": 0.06,
        "width": 0.45,
        "height": 0.08,
        "fmt": "%.3f",
        "n_labels": 5,
    }


def call_view(plotter: Any, method_name: str, negative: bool = False) -> None:
    method = getattr(plotter, method_name)
    if negative:
        try:
            method(negative=True)
            return
        except TypeError:
            pass
    method()


def set_camera(plotter: Any, view: str) -> None:
    if view == "top":
        call_view(plotter, "view_xy")
    elif view == "bottom":
        call_view(plotter, "view_xy", negative=True)
    else:
        raise ValueError(f"Unsupported view: {view}")
    plotter.reset_camera()


def output_path(case_name: str, view: str) -> Path:
    return OUTPUT_ROOT / view / f"{case_name}_all_body_CfVec_{view}.png"


def make_index_row(
    case: dict[str, Any],
    view: str,
    image_path: Path,
    surface_dir: Path,
    field_used: str,
    scalar_min: str | float,
    scalar_max: str | float,
    status: str,
    message: str,
) -> dict[str, Any]:
    return {
        "family": case["family"],
        "grid_id": case["grid_id"],
        "label": case["label"],
        "aoa_deg": case["aoa_deg"],
        "case_name": case["case_name"],
        "case_id": case.get("case_id", ""),
        "view": view,
        "surface_dir": relative_path(surface_dir) if surface_dir else "",
        "image_path": relative_path(image_path) if image_path else "",
        "field_used": field_used,
        "scalar_min": scalar_min,
        "scalar_max": scalar_max,
        "status": status,
        "message": message,
    }


def render_case_views(
    pv: Any,
    np: Any,
    case: dict[str, Any],
    views: list[str],
    overwrite: bool,
    with_title: bool,
    cmap: str,
) -> list[dict[str, Any]]:
    case_name = case["case_name"]
    surface_dir = SURFACE_ROOT / case_name
    surface_files = safe_surface_files(case_name)
    index_rows: list[dict[str, Any]] = []
    if not surface_files:
        for view in views:
            index_rows.append(
                make_index_row(
                    case,
                    view,
                    output_path(case_name, view),
                    surface_dir,
                    "",
                    "",
                    "",
                    "missing_surfaces",
                    "No extracted wall surface files found.",
                )
            )
        return index_rows

    meshes = []
    values_list = []
    field_used = "CfVec_magnitude"
    messages = []
    if len(surface_files) > len(SURFACE_IDS):
        messages.append(
            f"Rendered {len(surface_files)} discovered surface files; canonical "
            "surface_1/2/3/4/6 subset was not present."
        )
    try:
        for path in surface_files:
            mesh = combined_dataset(pv.read(path))
            scalar_name, used, scalar_values, message = add_cfvec_magnitude(mesh, np)
            if message:
                messages.append(f"{path.name}: {message}")
            if used != "CfVec_magnitude":
                field_used = used
            finite = np.asarray(scalar_values).reshape(-1)
            finite = finite[np.isfinite(finite)]
            if finite.size == 0:
                raise ValueError(f"{path.name} has no finite scalar values")
            meshes.append((mesh, scalar_name))
            values_list.append(finite)
    except Exception as exc:
        for view in views:
            index_rows.append(
                make_index_row(
                    case,
                    view,
                    output_path(case_name, view),
                    surface_dir,
                    field_used,
                    "",
                    "",
                    "failed",
                    f"{type(exc).__name__}: {exc}",
                )
            )
        return index_rows

    scalar_min = float(np.min(np.concatenate(values_list)))
    scalar_max = float(np.max(np.concatenate(values_list)))
    message = "; ".join(messages)

    for view in views:
        image_path = output_path(case_name, view)
        if image_path.exists() and not overwrite:
            index_rows.append(
                make_index_row(
                    case,
                    view,
                    image_path,
                    surface_dir,
                    field_used,
                    scalar_min,
                    scalar_max,
                    "skipped_exists",
                    "Image exists; use --overwrite to regenerate.",
                )
            )
            continue

        image_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            plotter = pv.Plotter(off_screen=True, window_size=WINDOW_SIZE)
            plotter.set_background("white")
            for index, (mesh, scalar_name) in enumerate(meshes):
                plotter.add_mesh(
                    mesh,
                    scalars=scalar_name,
                    cmap=cmap,
                    clim=CLIM,
                    lighting=True,
                    show_edges=False,
                    show_scalar_bar=index == 0,
                    scalar_bar_args=scalar_bar_args(),
                )
            set_camera(plotter, view)
            if with_title:
                plotter.add_text(
                    f"{case['label']} / AoA {case['aoa_deg']} / CfVec magnitude",
                    position="upper_edge",
                    font_size=22,
                    color="black",
                    shadow=True,
                )
            plotter.screenshot(str(image_path))
            plotter.close()
            index_rows.append(
                make_index_row(
                    case,
                    view,
                    image_path,
                    surface_dir,
                    field_used,
                    scalar_min,
                    scalar_max,
                    "written",
                    message,
                )
            )
        except Exception as exc:
            try:
                plotter.close()
            except Exception:
                pass
            index_rows.append(
                make_index_row(
                    case,
                    view,
                    image_path,
                    surface_dir,
                    field_used,
                    scalar_min,
                    scalar_max,
                    "failed",
                    (
                        f"{type(exc).__name__}: {exc}. "
                        "If off-screen rendering failed, try: export PYVISTA_OFF_SCREEN=true"
                    ),
                )
            )
    return index_rows


def write_index(rows: list[dict[str, Any]]) -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    with INDEX_PATH.open("w", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=INDEX_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    args = parse_args()
    registry = load_registry()
    cases = selected_cases(args, registry)
    views = selected_views(args)

    if args.list_only:
        list_selected(cases, views)
        return

    for view in views:
        (OUTPUT_ROOT / view).mkdir(parents=True, exist_ok=True)

    missing_cases = []
    for case in cases:
        if not safe_surface_files(case["case_name"]):
            missing_cases.append(case)

    download_messages: dict[str, str] = {}
    if missing_cases and args.download_missing:
        for case in missing_cases:
            ok, message = download_surfaces(case)
            download_messages[case["case_name"]] = message
            if ok:
                print(f"{case['case_name']}: {message}")
            else:
                print(f"{case['case_name']}: {message}")

    pv, np = load_pyvista_and_numpy()
    cmap = resolve_colormap()
    index_rows: list[dict[str, Any]] = []
    for case in cases:
        rows = render_case_views(pv, np, case, views, args.overwrite, args.with_title, cmap)
        if case["case_name"] in download_messages:
            for row in rows:
                if row["message"]:
                    row["message"] = f"{download_messages[case['case_name']]}; {row['message']}"
                else:
                    row["message"] = download_messages[case["case_name"]]
        index_rows.extend(rows)

    write_index(index_rows)

    images_written = sum(1 for row in index_rows if row["status"] == "written")
    images_skipped = sum(1 for row in index_rows if str(row["status"]).startswith("skipped"))
    missing_surfaces = len(
        {row["case_name"] for row in index_rows if row["status"] == "missing_surfaces"}
    )

    print("Final summary")
    print(f"colormap used: {cmap}")
    print(f"clim: {CLIM[0]} to {CLIM[1]}")
    print(f"selected cases: {len(cases)}")
    print(f"images written: {images_written}")
    print(f"images skipped: {images_skipped}")
    print(f"missing surfaces: {missing_surfaces}")
    print(f"index CSV: {relative_path(INDEX_PATH)}")


if __name__ == "__main__":
    main()
