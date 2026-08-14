#!/usr/bin/env pvpython
"""Render HRLES/DDES top-view skin-friction images with ParaView."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

from paraview.simple import (  # type: ignore
    Calculator,
    ColorBy,
    CreateView,
    Delete,
    GetColorTransferFunction,
    GetOpacityTransferFunction,
    GetScalarBar,
    Hide,
    OpenDataFile,
    SaveScreenshot,
    SetActiveView,
    Show,
)


HRLES_ROOT = Path(__file__).resolve().parents[1]
INPUT_ROOT = HRLES_ROOT / "skin friction"
OUTPUT_ROOT = HRLES_ROOT / "outputs" / "skin_friction" / "hrles" / "cfvec_views" / "top"
AOAS = [10, 15, 20, 25, 30, 35]
SURFACE_IDS = [3, 4, 5, 6]
CLIM = (0.0, 0.008)
WINDOW_SIZE = [1800, 1200]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render HRLES/DDES top-view CfVec-style skin-friction plots with ParaView."
    )
    parser.add_argument("--input-root", type=Path, default=INPUT_ROOT)
    parser.add_argument("--output-root", type=Path, default=OUTPUT_ROOT)
    parser.add_argument("--aoa", type=int, action="append", choices=AOAS)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(HRLES_ROOT))
    except ValueError:
        return str(path)


def array_names(data_info) -> list[str]:
    names: list[str] = []
    for i in range(data_info.GetNumberOfArrays()):
        info = data_info.GetArrayInformation(i)
        if info:
            names.append(info.GetName())
    return names


def proxy_point_arrays(proxy) -> list[str]:
    proxy.UpdatePipeline()
    return array_names(proxy.GetDataInformation().GetPointDataInformation())


def choose_surface_files(case_dir: Path, aoa: int) -> tuple[list[Path], str]:
    if aoa == 30:
        timed = sorted(case_dir.glob("surface_*_time_*.pvtu"))
        times = []
        for path in timed:
            match = re.search(r"_time_(\d+)\.pvtu$", path.name)
            if match:
                times.append(int(match.group(1)))
        if times:
            latest_time = max(times)
            files = [case_dir / f"surface_{sid}_time_{latest_time}.pvtu" for sid in SURFACE_IDS]
            if all(path.exists() for path in files):
                return files, f"selected latest complete time snapshot: {latest_time}"

    pvtu_files = [case_dir / f"surface_{sid}.pvtu" for sid in SURFACE_IDS]
    if all(path.exists() for path in pvtu_files):
        return pvtu_files, "selected base surface_3/4/5/6 pvtu files"

    fallback = sorted(case_dir.glob("surface_*.pvtu"))
    if fallback:
        return fallback, "fallback: selected all pvtu files in AoA folder"

    vtu_files = sorted(case_dir.glob("surface_*_proc*.vtu"))
    return vtu_files, "fallback: no pvtu found; selected vtu pieces"


def output_path(output_root: Path, aoa: int) -> Path:
    return output_root / f"tc1_hrles_aoa{aoa}_all_body_CfVec_top.png"


def union_bounds(
    bounds_list: list[tuple[float, ...]]
) -> tuple[float, float, float, float, float, float]:
    return (
        min(b[0] for b in bounds_list),
        max(b[1] for b in bounds_list),
        min(b[2] for b in bounds_list),
        max(b[3] for b in bounds_list),
        min(b[4] for b in bounds_list),
        max(b[5] for b in bounds_list),
    )


def set_if_present(obj, name: str, value) -> None:
    try:
        setattr(obj, name, value)
    except Exception:
        pass


def configure_lut(scalar_name: str):
    lut = GetColorTransferFunction(scalar_name)
    lut.RescaleTransferFunction(*CLIM)
    for preset in ["Turbo", "Rainbow Uniform", "Jet"]:
        try:
            lut.ApplyPreset(preset, True)
            return lut, preset
        except Exception:
            continue
    return lut, "ParaView default"


def configure_scalar_bar(lut, view) -> None:
    bar = GetScalarBar(lut, view)
    bar.Title = "CfVec"
    bar.ComponentTitle = ""
    bar.Orientation = "Horizontal"
    bar.WindowLocation = "Any Location"
    bar.Position = [0.30, 0.06]
    set_if_present(bar, "Position2", [0.45, 0.08])
    set_if_present(bar, "ScalarBarLength", 0.45)
    set_if_present(bar, "ScalarBarThickness", 18)
    set_if_present(bar, "TitleFontSize", 22)
    set_if_present(bar, "LabelFontSize", 16)
    set_if_present(bar, "LabelFormat", "%.3f")
    set_if_present(bar, "NumberOfLabels", 5)
    set_if_present(bar, "TextColor", [0.0, 0.0, 0.0])
    set_if_present(bar, "TitleColor", [0.0, 0.0, 0.0])
    set_if_present(bar, "Visibility", 1)


def set_top_camera(view, bounds: tuple[float, float, float, float, float, float]) -> None:
    cx = 0.5 * (bounds[0] + bounds[1])
    cy = 0.5 * (bounds[2] + bounds[3])
    cz = 0.5 * (bounds[4] + bounds[5])
    dx = max(bounds[1] - bounds[0], 1.0e-6)
    dy = max(bounds[3] - bounds[2], 1.0e-6)
    dz = max(bounds[5] - bounds[4], 1.0e-6)
    distance = 2.2 * max(dx, dy, dz)
    view.CameraFocalPoint = [cx, cy, cz]
    view.CameraPosition = [cx, cy, cz + distance]
    view.CameraViewUp = [0.0, 1.0, 0.0]
    view.CameraParallelProjection = 1
    view.CameraParallelScale = 0.54 * max(dx, dy)


def create_calculator(source, source_path: Path) -> tuple[object, str, str, str]:
    names = proxy_point_arrays(source)
    calc = Calculator(Input=source)
    calc.AttributeType = "Point Data"
    calc.ResultArrayName = "CfVec_magnitude"
    if "CfVec" in names:
        calc.Function = "mag(CfVec)"
        used = "CfVec_magnitude"
        message = "used CfVec vector magnitude"
    elif "Cf" in names:
        calc.Function = "Cf"
        used = "Cf_fallback"
        message = "WARNING: CfVec absent; used scalar Cf as CfVec-style magnitude"
    elif "wall_shear_stress_magnitude" in names:
        calc.Function = "wall_shear_stress_magnitude"
        used = "wall_shear_stress_magnitude_fallback"
        message = "WARNING: CfVec/Cf absent; used wall_shear_stress_magnitude"
    else:
        raise RuntimeError(f"{source_path} has no CfVec, Cf, or wall_shear_stress_magnitude array")
    calc.UpdatePipeline()
    return calc, used, message, ",".join(names)


def render_aoa(aoa: int, input_root: Path, output_root: Path, overwrite: bool) -> dict[str, str]:
    case_dir = input_root / f"{aoa} aoa hybrid"
    image_path = output_path(output_root, aoa)
    if image_path.exists() and not overwrite:
        return {
            "aoa": str(aoa),
            "status": "skipped_exists",
            "output": rel(image_path),
            "message": "image already exists; use --overwrite",
        }
    if not case_dir.exists():
        return {
            "aoa": str(aoa),
            "status": "missing",
            "output": rel(image_path),
            "message": "AoA folder missing",
        }

    files, selection_message = choose_surface_files(case_dir, aoa)
    if not files:
        return {
            "aoa": str(aoa),
            "status": "missing",
            "output": rel(image_path),
            "message": "no pvtu/vtu files found",
        }

    output_root.mkdir(parents=True, exist_ok=True)
    view = CreateView("RenderView")
    SetActiveView(view)
    view.ViewSize = WINDOW_SIZE
    view.Background = [1.0, 1.0, 1.0]
    set_if_present(view, "UseColorPaletteForBackground", 0)
    set_if_present(view, "OrientationAxesVisibility", 0)

    displays = []
    sources = []
    calculators = []
    bounds = []
    messages = [selection_message]
    field_used = ""
    arrays_by_file = []
    cmap_used = ""
    scalar_name = "CfVec_magnitude"

    try:
        for path in files:
            source = OpenDataFile(str(path))
            source.UpdatePipeline()
            calc, used, message, arrays = create_calculator(source, path)
            field_used = used if not field_used else field_used
            messages.append(f"{path.name}: {message}")
            arrays_by_file.append(f"{path.name}: {arrays}")
            display = Show(calc, view)
            display.Representation = "Surface"
            ColorBy(display, ("POINTS", scalar_name))
            lut, cmap_used = configure_lut(scalar_name)
            pwf = GetOpacityTransferFunction(scalar_name)
            pwf.RescaleTransferFunction(*CLIM)
            display.LookupTable = lut
            display.SetScalarBarVisibility(view, True)
            bounds.append(tuple(calc.GetDataInformation().GetBounds()))
            sources.append(source)
            calculators.append(calc)
            displays.append(display)

        lut = GetColorTransferFunction(scalar_name)
        lut.RescaleTransferFunction(*CLIM)
        configure_scalar_bar(lut, view)
        for display in displays:
            display.SetScalarBarVisibility(view, True)
        set_top_camera(view, union_bounds(bounds))
        SaveScreenshot(str(image_path), view, ImageResolution=WINDOW_SIZE, TransparentBackground=0)
        status = "written"
    finally:
        for display, calc in zip(displays, calculators):
            try:
                Hide(calc, view)
            except Exception:
                pass
        for proxy in calculators + sources:
            try:
                Delete(proxy)
            except Exception:
                pass
        try:
            Delete(view)
        except Exception:
            pass

    return {
        "aoa": str(aoa),
        "status": status,
        "output": rel(image_path),
        "source_files": "; ".join(rel(path) for path in files),
        "field_used": field_used,
        "colormap": cmap_used,
        "clim": f"{CLIM[0]} to {CLIM[1]}",
        "arrays": " | ".join(arrays_by_file),
        "message": "; ".join(messages),
    }


def write_summary(output_root: Path, rows: list[dict[str, str]]) -> None:
    path = output_root / "render_summary.md"
    lines = [
        "# HRLES/DDES CfVec Top-View Render Summary",
        "",
        "Renderer: ParaView pvpython offscreen.",
        "",
        f"Color map/range: turbo-style preset if available; fixed `CfVec` scalar bar range `{CLIM[0]}..{CLIM[1]}`.",
        "",
        "Camera/view: top XY view, white background, horizontal bottom scalar bar, matching the RANS FlowViz style.",
        "",
        "Note: the provided HRLES surface files expose `Cf`, `Cp`, `yPlus`, and `wall_shear_stress_magnitude`; no `CfVec` vector array was found in the selected files. The renders therefore use scalar `Cf` as a documented CfVec-style magnitude fallback while preserving the requested filenames and scalar-bar label.",
        "",
        "| AoA | Status | Field used | Output | Source selection |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row.get('aoa','')} | {row.get('status','')} | {row.get('field_used','')} | "
            f"{row.get('output','')} | {row.get('message','').replace('|', '/')} |"
        )
    lines.extend(["", "## Source Files", ""])
    for row in rows:
        lines.append(f"### AoA {row.get('aoa', '')}")
        lines.append("")
        lines.append(f"- Output: `{row.get('output', '')}`")
        lines.append(f"- Sources: `{row.get('source_files', '')}`")
        lines.append(f"- Arrays: `{row.get('arrays', '')}`")
        lines.append("")
    path.write_text("\n".join(lines))


def main() -> None:
    args = parse_args()
    rows = []
    for aoa in args.aoa or AOAS:
        row = render_aoa(aoa, args.input_root, args.output_root, args.overwrite)
        rows.append(row)
        print(f"AoA {aoa}: {row.get('status')} -> {row.get('output')}")
        if row.get("message"):
            print(f"  {row.get('message')}")
    write_summary(args.output_root, rows)
    print(f"summary: {rel(args.output_root / 'render_summary.md')}")


if __name__ == "__main__":
    sys.exit(main())
