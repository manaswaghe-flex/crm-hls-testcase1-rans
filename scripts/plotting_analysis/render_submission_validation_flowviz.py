#!/usr/bin/env python3
"""Render top and bottom F2_D Cp/Cf images from local surface archives."""

from __future__ import annotations

import argparse
import csv
import math
import os
from pathlib import Path
import shutil
import sys
import tarfile
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT  # noqa: E402


AOAS = (10, 15, 20, 25, 30, 35)
VIEWS = ("top", "bottom")
SURFACE_IDS = ("surface_1", "surface_2", "surface_3", "surface_4", "surface_6")
SURFACE_CASES = {
    10: "tc1_f4_F2_D_aoa10",
    15: "tc1_f4_F2_D_aoa15",
    20: "tc1_f4_F2_D_aoa20",
    25: "tc1_f4_F2_D_aoa25",
    30: "tc1_f4_F2_D_aoa30",
    35: "tc1_f4_F2_D_aoa35_20k",
}
CF_COLOR_RANGE = (0.0, 0.008)
CP_VISIBLE_PERCENTILES = (2.0, 98.0)
WINDOW_SIZE = (1800, 1200)
RANGE_ANALYSIS_WINDOW_SIZE = (900, 600)
CAMERAS = {
    "top": {
        "position": (41.0, 31.5, 200.0),
        "focal_point": (41.0, 31.5, 0.0),
        "view_up": (0.0, 1.0, 0.0),
        "parallel_scale": 45.0,
    },
    "bottom": {
        "position": (41.0, 41.5, -200.0),
        "focal_point": (41.0, 41.5, 0.0),
        "view_up": (0.0, -1.0, 0.0),
        "parallel_scale": 45.0,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUTS_DIR / "submission_validation" / "05_flowviz",
    )
    parser.add_argument(
        "--temporary-surface-root",
        type=Path,
        default=Path("/tmp/submission_validation_surface_data"),
    )
    parser.add_argument(
        "--locked-table",
        type=Path,
        default=(
            OUTPUTS_DIR
            / "submission_validation"
            / "00_data_audit"
            / "flow360_pointwise_locked_force_data.csv"
        ),
    )
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def load_pyvista() -> Any:
    os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")
    import pyvista as pv

    pv.OFF_SCREEN = True
    return pv


def safe_extract(archive: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    root = target.resolve()
    with tarfile.open(archive, "r:gz") as handle:
        for member in handle.getmembers():
            destination = (target / member.name).resolve()
            if root not in destination.parents and destination != root:
                raise ValueError(f"Unsafe archive member: {member.name}")
        handle.extractall(target)


def ensure_surface_case(case_name: str, temporary_root: Path) -> tuple[Path, Path]:
    existing = OUTPUTS_DIR / "surface_outputs" / "extracted" / case_name
    if existing.is_dir() and list(existing.glob("surface_*.pvtu")):
        archive = OUTPUTS_DIR / "surface_outputs" / "raw" / case_name / "surfaces.tar.gz"
        return existing, archive

    target = temporary_root / case_name
    if list(target.glob("surface_*.pvtu")):
        archive = OUTPUTS_DIR / "surface_outputs" / "raw" / case_name / "surfaces.tar.gz"
        return target, archive

    archive = OUTPUTS_DIR / "surface_outputs" / "raw" / case_name / "surfaces.tar.gz"
    if not archive.exists():
        raise FileNotFoundError(archive)
    safe_extract(archive, target)
    return target, archive


def surface_files(case_dir: Path) -> list[Path]:
    files = [case_dir / f"{surface_id}.pvtu" for surface_id in SURFACE_IDS]
    present = [path for path in files if path.exists()]
    if len(present) != len(SURFACE_IDS):
        missing = sorted(path.name for path in files if not path.exists())
        raise FileNotFoundError(f"Missing expected F2_D surface pieces in {case_dir}: {missing}")
    return present


def array_name(mesh: Any, requested: str) -> tuple[str, str]:
    for association, names in (("point", mesh.point_data.keys()), ("cell", mesh.cell_data.keys())):
        for name in names:
            if str(name).casefold() == requested.casefold():
                return str(name), association
    raise KeyError(
        f"{requested} not found; point={list(mesh.point_data)} cell={list(mesh.cell_data)}"
    )


def selected_force_cases(locked_table: Path) -> dict[int, tuple[str, str]]:
    selected: dict[int, tuple[str, str]] = {}
    if not locked_table.exists():
        return selected
    with locked_table.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if str(row.get("family", "")) != "4" or row.get("grid_id") != "F2_D":
                continue
            aoa = int(float(row["aoa_deg"]))
            selected[aoa] = (row.get("case_name", ""), row.get("case_id", ""))
    return selected


def configure_camera(plotter: Any, view: str) -> None:
    camera = CAMERAS[view]
    plotter.camera.position = camera["position"]
    plotter.camera.focal_point = camera["focal_point"]
    plotter.camera.up = camera["view_up"]
    plotter.camera.parallel_projection = True
    plotter.camera.parallel_scale = camera["parallel_scale"]


def visible_cp_range(pv: Any, meshes: list[Any], view: str) -> tuple[float, float]:
    arrays: list[np.ndarray] = []
    for mesh in meshes:
        actual, association = array_name(mesh, "Cp")
        values = np.asarray(
            mesh.point_data[actual] if association == "point" else mesh.cell_data[actual]
        ).reshape(-1)
        arrays.append(values[np.isfinite(values)])

    raw_min = min(float(values.min()) for values in arrays if values.size)
    raw_max = max(float(values.max()) for values in arrays if values.size)
    if not raw_max > raw_min:
        raise ValueError(f"Invalid Cp range for {view}: ({raw_min}, {raw_max})")

    plotter = pv.Plotter(off_screen=True, window_size=RANGE_ANALYSIS_WINDOW_SIZE)
    plotter.set_background("#ff00ff")
    for mesh in meshes:
        actual, association = array_name(mesh, "Cp")
        plotter.add_mesh(
            mesh,
            scalars=actual,
            preference=association,
            cmap="gray",
            clim=(raw_min, raw_max),
            show_edges=False,
            lighting=False,
            show_scalar_bar=False,
        )
    configure_camera(plotter, view)
    image = np.asarray(plotter.screenshot(return_img=True, transparent_background=False))[
        ..., :3
    ].astype(float)
    plotter.close()

    grayscale_mask = np.ptp(image, axis=2) <= 2.0
    grayscale = image[grayscale_mask].mean(axis=1)
    if grayscale.size < 100:
        raise RuntimeError(f"Could not estimate visible Cp range for {view}")
    visible_values = raw_min + (grayscale / 255.0) * (raw_max - raw_min)
    low, high = np.percentile(visible_values, CP_VISIBLE_PERCENTILES)
    return math.floor(float(low) * 10.0) / 10.0, math.ceil(float(high) * 10.0) / 10.0


def scalar_bar_args(title: str) -> dict[str, object]:
    return {
        "title": title,
        "vertical": False,
        # The camera leaves a dedicated footer below the wing for this bar.
        "position_x": 0.22,
        "position_y": 0.018,
        "width": 0.56,
        "height": 0.052,
        "title_font_size": 19,
        "label_font_size": 16,
        "color": "black",
        "n_labels": 5,
        "fmt": "%.3g",
    }


def set_png_dpi(path: Path) -> None:
    from PIL import Image

    with Image.open(path) as image:
        image.save(path, dpi=(300, 300))


def render_scalar(
    pv: Any,
    meshes: list[Any],
    *,
    requested: str,
    aoa: int,
    case_name: str,
    view: str,
    clim: tuple[float, float],
    output: Path,
) -> tuple[str, str, float, float]:
    output.parent.mkdir(parents=True, exist_ok=True)
    plotter = pv.Plotter(off_screen=True, window_size=WINDOW_SIZE)
    plotter.set_background("white")
    association_used = ""
    actual_name = ""
    data_min = float("inf")
    data_max = float("-inf")
    for index, mesh in enumerate(meshes):
        actual, association = array_name(mesh, requested)
        values = np.asarray(
            mesh.point_data[actual] if association == "point" else mesh.cell_data[actual]
        )
        finite = values[np.isfinite(values)]
        if finite.size:
            data_min = min(data_min, float(finite.min()))
            data_max = max(data_max, float(finite.max()))
        association_used = association
        actual_name = actual
        plotter.add_mesh(
            mesh,
            scalars=actual,
            preference=association,
            cmap="turbo",
            clim=clim,
            show_edges=False,
            lighting=False,
            show_scalar_bar=index == 0,
            scalar_bar_args=scalar_bar_args(requested),
        )
    configure_camera(plotter, view)
    plotter.add_text(
        f"F2_D  |  AoA {aoa} deg  |  {requested}  |  {view.title()} view",
        position="upper_left",
        font_size=18,
        color="black",
    )
    plotter.screenshot(str(output), transparent_background=False)
    plotter.close()
    set_png_dpi(output)
    return actual_name, association_used, data_min, data_max


def image_figure(paths: list[Path], labels: list[str], output: Path, *, columns: int) -> None:
    rows = int(np.ceil(len(paths) / columns))
    fig, axes = plt.subplots(rows, columns, figsize=(7.0 * columns, 4.7 * rows), squeeze=False)
    for ax, path, label in zip(axes.flat, paths, labels):
        ax.imshow(plt.imread(path))
        ax.set_title(label, fontsize=14)
        ax.axis("off")
    for ax in axes.flat[len(paths) :]:
        ax.axis("off")
    fig.patch.set_facecolor("white")
    fig.tight_layout(pad=1.0)
    fig.savefig(output, dpi=300, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def write_manifest(path: Path, rows: list[dict[str, object]]) -> None:
    fields = [
        "aoa_deg",
        "case_name",
        "case_id",
        "surface_source",
        "array_used",
        "association",
        "view",
        "color_range",
        "camera",
        "fallback_used",
        "fallback_reason",
        "output_image",
        "notes",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.temporary_surface_root.mkdir(parents=True, exist_ok=True)
    pv = load_pyvista()
    registry_rows: dict[str, dict[str, str]] = {}
    registry_path = DATA_DIR / "processed" / "case_registry.csv"
    with registry_path.open(newline="", encoding="utf-8") as handle:
        registry_rows = {row["case_name"]: row for row in csv.DictReader(handle)}
    locked_cases = selected_force_cases(args.locked_table)

    manifest_rows: list[dict[str, object]] = []
    scalar_paths: dict[str, dict[str, list[Path]]] = {
        scalar: {view: [] for view in VIEWS} for scalar in ("Cp", "Cf")
    }
    pair_paths: list[Path] = []
    for aoa in AOAS:
        surface_case = SURFACE_CASES[aoa]
        case_dir, archive = ensure_surface_case(surface_case, args.temporary_surface_root)
        meshes = [pv.read(path) for path in surface_files(case_dir)]
        selected_case, selected_case_id = locked_cases.get(aoa, ("", ""))
        surface_case_id = registry_rows.get(surface_case, {}).get("case_id", "")
        fallback = selected_case != surface_case
        fallback_reason = (
            f"selected force case {selected_case} has no local surface archive; "
            f"used completed ancestor {surface_case} from the same F2_D/AoA chain"
            if fallback
            else ""
        )
        cp_ranges = {view: visible_cp_range(pv, meshes, view) for view in VIEWS}
        print(
            f"AoA {aoa}: Cp top range={cp_ranges['top']}, " f"Cp bottom range={cp_ranges['bottom']}"
        )

        aoa_paths: dict[str, dict[str, Path]] = {scalar: {} for scalar in ("Cp", "Cf")}
        for view in VIEWS:
            for requested in ("Cp", "Cf"):
                clim = cp_ranges[view] if requested == "Cp" else CF_COLOR_RANGE
                output = args.output_dir / f"AoA{aoa}_{requested}_{view}.png"
                actual_name, association, data_min, data_max = render_scalar(
                    pv,
                    meshes,
                    requested=requested,
                    aoa=aoa,
                    case_name=surface_case,
                    view=view,
                    clim=clim,
                    output=output,
                )
                scalar_paths[requested][view].append(output)
                aoa_paths[requested][view] = output
                manifest_rows.append(
                    {
                        "aoa_deg": aoa,
                        "case_name": surface_case,
                        "case_id": surface_case_id,
                        "surface_source": str(archive.relative_to(REPO_ROOT)),
                        "array_used": actual_name,
                        "association": association,
                        "view": view,
                        "color_range": clim,
                        "camera": CAMERAS[view],
                        "fallback_used": fallback,
                        "fallback_reason": fallback_reason,
                        "output_image": str(output.relative_to(REPO_ROOT)),
                        "notes": (
                            f"actual finite data range=({data_min:.8g}, {data_max:.8g}); "
                            f"selected force case id={selected_case_id}; "
                            + (
                                "Cp range uses visible 2nd-98th percentiles rounded outward to 0.1"
                                if requested == "Cp"
                                else "scalar Cf preferred over |CfVec|"
                            )
                        ),
                    }
                )

            pair = args.output_dir / f"AoA{aoa}_Cp_Cf_{view}_comparison.png"
            image_figure(
                [aoa_paths["Cp"][view], aoa_paths["Cf"][view]],
                [f"AoA {aoa}: Cp {view}", f"AoA {aoa}: Cf {view}"],
                pair,
                columns=2,
            )
            pair_paths.append(pair)

        all_views_pair = args.output_dir / f"AoA{aoa}_Cp_Cf_top_bottom_comparison.png"
        image_figure(
            [
                aoa_paths["Cp"]["top"],
                aoa_paths["Cp"]["bottom"],
                aoa_paths["Cf"]["top"],
                aoa_paths["Cf"]["bottom"],
            ],
            [
                f"AoA {aoa}: Cp top",
                f"AoA {aoa}: Cp bottom",
                f"AoA {aoa}: Cf top",
                f"AoA {aoa}: Cf bottom",
            ],
            all_views_pair,
            columns=2,
        )
        pair_paths.append(all_views_pair)

    cp_sheet = args.output_dir / "F2_D_Cp_all_AoA_contact_sheet.png"
    cp_bottom_sheet = args.output_dir / "F2_D_Cp_bottom_all_AoA_contact_sheet.png"
    cf_sheet = args.output_dir / "F2_D_Cf_all_AoA_contact_sheet.png"
    cf_bottom_sheet = args.output_dir / "F2_D_Cf_bottom_all_AoA_contact_sheet.png"
    combined_sheet = args.output_dir / "F2_D_Cp_Cf_all_AoA_contact_sheet.png"
    all_views_sheet = args.output_dir / "F2_D_Cp_Cf_top_bottom_all_AoA_contact_sheet.png"
    image_figure(
        scalar_paths["Cp"]["top"], [f"AoA {aoa}: top" for aoa in AOAS], cp_sheet, columns=2
    )
    image_figure(
        scalar_paths["Cp"]["bottom"],
        [f"AoA {aoa}: bottom" for aoa in AOAS],
        cp_bottom_sheet,
        columns=2,
    )
    image_figure(
        scalar_paths["Cf"]["top"], [f"AoA {aoa}: top" for aoa in AOAS], cf_sheet, columns=2
    )
    image_figure(
        scalar_paths["Cf"]["bottom"],
        [f"AoA {aoa}: bottom" for aoa in AOAS],
        cf_bottom_sheet,
        columns=2,
    )
    combined_paths: list[Path] = []
    combined_labels: list[str] = []
    for aoa, cp_path, cf_path in zip(AOAS, scalar_paths["Cp"]["top"], scalar_paths["Cf"]["top"]):
        combined_paths.extend([cp_path, cf_path])
        combined_labels.extend([f"AoA {aoa}: Cp top", f"AoA {aoa}: Cf top"])
    image_figure(combined_paths, combined_labels, combined_sheet, columns=4)
    all_view_paths: list[Path] = []
    all_view_labels: list[str] = []
    for index, aoa in enumerate(AOAS):
        for requested in ("Cp", "Cf"):
            for view in VIEWS:
                all_view_paths.append(scalar_paths[requested][view][index])
                all_view_labels.append(f"AoA {aoa}: {requested} {view}")
    image_figure(all_view_paths, all_view_labels, all_views_sheet, columns=4)
    write_manifest(args.output_dir / "flowviz_source_manifest.csv", manifest_rows)

    individual_count = sum(
        len(paths) for scalar in scalar_paths.values() for paths in scalar.values()
    )
    print(f"FlowViz individual images: {individual_count}")
    print(f"FlowViz pairs: {len(pair_paths)}")
    print("FlowViz contact sheets: 6")
    print(f"Manifest: {args.output_dir / 'flowviz_source_manifest.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
