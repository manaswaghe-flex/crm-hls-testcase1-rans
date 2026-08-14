#!/usr/bin/env python3
"""ParaView-side renderer for HRLES/DDES top-view CfVec images."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

from paraview.simple import (  # type: ignore
    AppendDatasets,
    Calculator,
    ColorBy,
    GetColorTransferFunction,
    GetLayout,
    GetScalarBar,
    GetActiveViewOrCreate,
    HideScalarBarIfNotNeeded,
    LoadPalette,
    OpenDataFile,
    Render,
    SaveScreenshot,
    SetActiveSource,
    Show,
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    parser = argparse.ArgumentParser(description="Render a top-view CfVec image in ParaView.")
    parser.add_argument("--manifest", type=Path, required=True)
    return parser.parse_args(argv)


def array_names(source, association: str) -> list[tuple[str, int]]:
    source.UpdatePipeline()
    info = source.GetDataInformation()
    data_info = (
        info.GetPointDataInformation() if association == "POINTS" else info.GetCellDataInformation()
    )
    names = []
    for idx in range(data_info.GetNumberOfArrays()):
        arr = data_info.GetArrayInformation(idx)
        names.append((arr.GetName(), arr.GetNumberOfComponents()))
    return names


def choose_field(source) -> tuple[object, str, str, str, list[str]]:
    warnings: list[str] = []
    arrays = {
        "POINTS": dict(array_names(source, "POINTS")),
        "CELLS": dict(array_names(source, "CELLS")),
    }
    for assoc in ["POINTS", "CELLS"]:
        if "CfVec" in arrays[assoc]:
            calc = Calculator(Input=source)
            calc.AttributeType = "Point Data" if assoc == "POINTS" else "Cell Data"
            calc.ResultArrayName = "CfVec_magnitude"
            calc.Function = "mag(CfVec)" if arrays[assoc]["CfVec"] > 1 else "CfVec"
            calc.UpdatePipeline()
            return calc, assoc, "CfVec_magnitude", "CfVec", warnings
    for assoc in ["POINTS", "CELLS"]:
        if "Cf" in arrays[assoc]:
            return source, assoc, "Cf", "Cf", warnings
    for assoc in ["POINTS", "CELLS"]:
        if "wall_shear_stress_magnitude" in arrays[assoc]:
            warnings.append("CfVec/Cf unavailable; using wall_shear_stress_magnitude.")
            return (
                source,
                assoc,
                "wall_shear_stress_magnitude",
                "wall_shear_stress_magnitude",
                warnings,
            )
    available = []
    for assoc, names in arrays.items():
        available.extend(f"{assoc}:{name}" for name in sorted(names))
    raise RuntimeError(
        "No CfVec, Cf, or wall_shear_stress_magnitude arrays found. Available: "
        + ", ".join(available)
    )


def bounds_center_diag(source) -> tuple[list[float], float]:
    source.UpdatePipeline()
    bounds = source.GetDataInformation().GetBounds()
    center = [
        0.5 * (bounds[0] + bounds[1]),
        0.5 * (bounds[2] + bounds[3]),
        0.5 * (bounds[4] + bounds[5]),
    ]
    diag = math.sqrt(
        (bounds[1] - bounds[0]) ** 2 + (bounds[3] - bounds[2]) ** 2 + (bounds[5] - bounds[4]) ** 2
    )
    return center, max(diag, 1.0)


def apply_turbo(color_map) -> str:
    for preset in ["Turbo", "turbo"]:
        try:
            color_map.ApplyPreset(preset, True)
            return preset
        except Exception:
            continue
    # ParaView may not expose the named matplotlib Turbo preset in older builds.
    try:
        color_map.ApplyPreset("Rainbow Desaturated", True)
        return "Rainbow Desaturated fallback"
    except Exception:
        return "default fallback"


def try_set(obj, name: str, value, applied: list[str], failed: list[str]) -> None:
    try:
        setattr(obj, name, value)
        applied.append(name)
    except Exception as exc:
        failed.append(f"{name}: {exc}")


def main() -> None:
    args = parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    files = manifest["files"]
    output = manifest["output"]
    color_min = float(manifest["color_min"])
    color_max = float(manifest["color_max"])
    image_size = manifest.get("image_size", [1600, 1000])
    show_scalar_bar = bool(manifest.get("show_scalar_bar", True))

    sources = [OpenDataFile(path) for path in files]
    if len(sources) == 1:
        surface = sources[0]
    else:
        surface = AppendDatasets(Input=sources)
    surface.UpdatePipeline()
    field_source, association, field, label, warnings = choose_field(surface)
    SetActiveSource(field_source)

    view = GetActiveViewOrCreate("RenderView")
    LoadPalette(paletteName="WhiteBackground")
    view.Background = [1.0, 1.0, 1.0]
    view.UseColorPaletteForBackground = 0
    view.OrientationAxesVisibility = 0

    display = Show(field_source, view, "UnstructuredGridRepresentation")
    display.Representation = "Surface"
    ColorBy(display, (association, field))
    display.RescaleTransferFunctionToDataRange(False, True)

    lut = GetColorTransferFunction(field)
    preset_used = apply_turbo(lut)
    lut.RescaleTransferFunction(color_min, color_max)

    scalar_bar = GetScalarBar(lut, view)
    colorbar_applied: list[str] = []
    colorbar_failed: list[str] = []
    try_set(scalar_bar, "Title", label, colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "ComponentTitle", "", colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "Orientation", "Horizontal", colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "WindowLocation", "Any Location", colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "Position", [0.24, 0.035], colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "ScalarBarLength", 0.52, colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "ScalarBarThickness", 14, colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "TitleFontSize", 18, colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "LabelFontSize", 15, colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "LabelFormat", "%.3f", colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "UseCustomLabels", 1, colorbar_applied, colorbar_failed)
    try_set(
        scalar_bar,
        "CustomLabels",
        [0.0, 0.002, 0.004, 0.006, 0.008],
        colorbar_applied,
        colorbar_failed,
    )
    try_set(scalar_bar, "AddRangeLabels", 0, colorbar_applied, colorbar_failed)
    try_set(scalar_bar, "DrawTickMarks", 1, colorbar_applied, colorbar_failed)
    try_set(
        scalar_bar, "Visibility", 1 if show_scalar_bar else 0, colorbar_applied, colorbar_failed
    )
    display.SetScalarBarVisibility(view, show_scalar_bar)

    center, diag = bounds_center_diag(field_source)
    view.CameraFocalPoint = center
    view.CameraPosition = [center[0], center[1], center[2] + 3.0 * diag]
    view.CameraViewUp = [0.45, 0.89, 0.0]
    view.CameraParallelProjection = 1
    view.CameraParallelScale = 0.58 * diag
    Render(view)

    Path(output).parent.mkdir(parents=True, exist_ok=True)
    SaveScreenshot(output, view, ImageResolution=image_size, TransparentBackground=0)
    HideScalarBarIfNotNeeded(lut, view)

    report = {
        "field": label,
        "paraview_array": field,
        "association": association,
        "colormap": preset_used,
        "show_scalar_bar": show_scalar_bar,
        "colorbar_label_format": "%.3f",
        "colorbar_custom_labels": [0.0, 0.002, 0.004, 0.006, 0.008],
        "colorbar_properties_applied": colorbar_applied,
        "colorbar_properties_failed": colorbar_failed,
        "warnings": warnings,
    }
    Path(manifest["report"]).write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
