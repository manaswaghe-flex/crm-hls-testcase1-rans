#!/usr/bin/env pvpython
"""Render matched AoA 15 Pointwise or HeldenMesh volume slices."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import sys

from paraview.simple import (  # type: ignore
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
    Slice,
)


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR, REPO_ROOT


DEFAULT_VOLUME_ROOT = OUTPUTS_DIR / "volume_outputs" / "extracted"
DEFAULT_SLICE_ROOT = OUTPUTS_DIR / "volume_outputs" / "extracted_slices"
DEFAULT_SURFACE_ROOT = OUTPUTS_DIR / "volume_outputs" / "source_surfaces"
FALLBACK_SURFACE_ROOT = OUTPUTS_DIR / "surface_outputs" / "extracted"
DEFAULT_OUTPUT_ROOTS = {
    "pointwise": OUTPUTS_DIR / "volume_slices" / "aoa15_pointwise_d",
    "pointwise_a": OUTPUTS_DIR / "volume_slices" / "aoa15_pointwise_a",
    "helden": OUTPUTS_DIR / "volume_slices" / "aoa15_helden_d",
    "helden_finest": OUTPUTS_DIR / "volume_slices" / "aoa15_helden_finest",
    "finest_all": OUTPUTS_DIR / "volume_slices" / "aoa15_all_finest",
    "all": OUTPUTS_DIR / "volume_slices" / "aoa15_all_d_grids",
}
WINDOW_SIZE = [1500, 1000]
MACH_RANGE = (0.0, 0.45)


@dataclass(frozen=True)
class CaseSource:
    key: str
    family_label: str
    case_name: str
    volume_path: Path | None
    slice_case_name: str
    slice_dir: Path
    surface_dir: Path


@dataclass(frozen=True)
class Station:
    key: str
    title: str
    origin: tuple[float, float, float]
    normal: tuple[float, float, float]
    camera_position: tuple[float, float, float]
    camera_focus: tuple[float, float, float]
    camera_up: tuple[float, float, float]
    parallel_scale: float


# CRM-HL model coordinates are inches. The y coordinate is the second outboard
# bracket location (627.01 in full scale, represented at 10% model scale).
OUTBOARD_BRACKET_2_Y = 62.701
STATIONS = (
    Station(
        key="airfoil_section",
        title="Airfoil cut through wing near outboard bracket 2",
        origin=(60.0, OUTBOARD_BRACKET_2_Y, -0.5),
        normal=(0.0, 1.0, 0.0),
        camera_position=(60.0, OUTBOARD_BRACKET_2_Y - 100.0, -0.5),
        camera_focus=(60.0, OUTBOARD_BRACKET_2_Y, -0.5),
        camera_up=(0.0, 0.0, 1.0),
        parallel_scale=15.0,
    ),
    Station(
        key="leading_edge",
        title="Leading-edge cut through wing near outboard bracket 2",
        origin=(49.0, 64.0, -1.8),
        normal=(1.0, 0.0, 0.0),
        camera_position=(149.0, 64.0, -1.8),
        camera_focus=(49.0, 64.0, -1.8),
        camera_up=(0.0, 0.0, 1.0),
        parallel_scale=5.0,
    ),
    Station(
        key="bracket_cross_section",
        title="Horizontal cross-section through outboard bracket 2",
        origin=(50.0, 64.0, -2.0),
        normal=(0.0, 0.0, 1.0),
        camera_position=(50.0, 64.0, 98.0),
        camera_focus=(50.0, 64.0, -2.0),
        camera_up=(-0.8944, 0.4472, 0.0),
        parallel_scale=7.0,
    ),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Render matched mesh and Mach slices from AoA 15 one-step visualization "
            "forks. Run with ParaView pvpython or pvbatch."
        )
    )
    parser.add_argument("--volume-root", type=Path, default=DEFAULT_VOLUME_ROOT)
    parser.add_argument("--slice-root", type=Path, default=DEFAULT_SLICE_ROOT)
    parser.add_argument("--surface-root", type=Path, default=DEFAULT_SURFACE_ROOT)
    parser.add_argument(
        "--input-kind",
        choices=("auto", "volume", "slice"),
        default="auto",
        help="Prefer cloud SliceOutput data in auto mode; use volume only as fallback.",
    )
    parser.add_argument(
        "--mesh-set",
        choices=(
            "pointwise",
            "pointwise_a",
            "helden",
            "helden_finest",
            "finest_all",
            "all",
        ),
        default="pointwise",
    )
    parser.add_argument(
        "--case",
        action="append",
        choices=(
            "family1_3d",
            "family2_4d",
            "family1_3f",
            "family2_4f",
            "family3_F1_A",
            "family4_F2_A",
            "family3_F1_D",
            "family4_F2_D",
        ),
        help="Render only the selected case key; repeat to select multiple cases.",
    )
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--station", action="append", choices=[s.key for s in STATIONS])
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def set_if_present(obj, name: str, value) -> None:
    try:
        setattr(obj, name, value)
    except Exception:
        pass


def array_names(data_info) -> list[str]:
    names: list[str] = []
    for index in range(data_info.GetNumberOfArrays()):
        info = data_info.GetArrayInformation(index)
        if info is not None:
            names.append(info.GetName())
    return names


def point_and_cell_arrays(proxy) -> tuple[list[str], list[str]]:
    proxy.UpdatePipeline()
    info = proxy.GetDataInformation()
    return (
        array_names(info.GetPointDataInformation()),
        array_names(info.GetCellDataInformation()),
    )


def find_volume_path(case_dir: Path) -> Path:
    preferred = case_dir / "volume.pvtu"
    if preferred.exists():
        return preferred
    candidates = sorted(case_dir.rglob("*.pvtu"))
    if not candidates:
        raise FileNotFoundError(f"No ParaView PVTU file found under {case_dir}")
    volume_named = [path for path in candidates if "volume" in path.name.lower()]
    return (volume_named or candidates)[0]


def find_slice_path(slice_dir: Path, station: Station) -> Path:
    candidates = sorted(
        [
            *slice_dir.rglob("*.pvtu"),
            *slice_dir.rglob("*.pvtp"),
            *slice_dir.rglob("*.vtu"),
            *slice_dir.rglob("*.vtp"),
        ],
        key=lambda path: (path.suffix not in {".pvtu", ".pvtp"}, str(path)),
    )
    if not candidates:
        raise FileNotFoundError(f"No ParaView slice PVTU files found under {slice_dir}")
    tokens = {
        "airfoil_section": ("airfoil", "section"),
        "leading_edge": ("leading", "edge"),
        "bracket_cross_section": ("bracket", "cross"),
    }[station.key]
    matches = [
        path
        for path in candidates
        if all(token in str(path.relative_to(slice_dir)).lower() for token in tokens)
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        final_step = [path for path in matches if "final" in path.name.lower()]
        return (final_step or matches)[-1]
    available = ", ".join(str(path.relative_to(slice_dir)) for path in candidates)
    raise FileNotFoundError(
        f"Could not match station {station.key!r} under {slice_dir}; available: {available}"
    )


def discover_cases(
    volume_root: Path,
    slice_root: Path,
    surface_root: Path,
    mesh_set: str,
    input_kind: str,
    selected_keys: set[str],
) -> list[CaseSource]:
    definitions = (
        (
            "pointwise_a",
            "family3_F1_A",
            "Family 3 / F1_A (Pointwise F1 A)",
            "tc1_f3_F1_A_aoa15_volume1step",
            "tc1_f3_F1_A_aoa15_slices1step",
            "tc1_f3_F1_A_aoa15_icc20k",
        ),
        (
            "pointwise_a",
            "family4_F2_A",
            "Family 4 / F2_A (Pointwise F2 A)",
            "tc1_f4_F2_A_aoa15_volume1step",
            "tc1_f4_F2_A_aoa15_slices1step",
            "tc1_f4_F2_A_aoa15_icc20k",
        ),
        (
            "pointwise",
            "family3_F1_D",
            "Family 3 / F1_D (Pointwise F1 D)",
            "tc1_f3_F1_D_aoa15_volume1step",
            "tc1_f3_F1_D_aoa15_slices1step",
            "tc1_f3_F1_D_aoa15",
        ),
        (
            "pointwise",
            "family4_F2_D",
            "Family 4 / F2_D (Pointwise F2 D)",
            "tc1_f4_F2_D_aoa15_volume1step",
            "tc1_f4_F2_D_aoa15_slices1step",
            "tc1_f4_F2_D_aoa15",
        ),
        (
            "helden",
            "family1_3d",
            "Family 1 / 3d (HeldenMesh Series 3 D)",
            "tc1_f1_3d_aoa15_volume1step",
            "",
            "tc1_f1_3d_aoa15_volume1step",
        ),
        (
            "helden",
            "family2_4d",
            "Family 2 / 4d (HeldenMesh Series 4 D)",
            "tc1_f2_4d_aoa15_volume1step_retry1",
            "",
            "tc1_f2_4d_aoa15_volume1step_retry1",
        ),
        (
            "helden_finest",
            "family1_3f",
            "Family 1 / 3f (finest fixed HeldenMesh)",
            "tc1_f1_3f_aoa15_volume1step",
            "tc1_f1_3f_aoa15_slices1step",
            "tc1_f1_3f_aoa15",
        ),
        (
            "helden_finest",
            "family2_4f",
            "Family 2 / 4f (finest adapted HeldenMesh)",
            "tc1_f2_4f_aoa15_volume1step",
            "tc1_f2_4f_aoa15_slices1step",
            "tc1_f2_4f_aoa15",
        ),
    )
    cases: list[CaseSource] = []
    for (
        case_set,
        key,
        family_label,
        volume_case_name,
        slice_case_name,
        surface_case_name,
    ) in definitions:
        included_sets = {
            "pointwise": {"pointwise"},
            "pointwise_a": {"pointwise_a"},
            "helden": {"helden"},
            "helden_finest": {"helden_finest"},
            "finest_all": {"pointwise", "helden_finest"},
            "all": {"pointwise", "helden"},
        }[mesh_set]
        if case_set not in included_sets:
            continue
        if selected_keys and key not in selected_keys:
            continue
        case_dir = volume_root / volume_case_name
        volume_path = None
        if input_kind != "slice":
            try:
                volume_path = find_volume_path(case_dir)
            except FileNotFoundError:
                if input_kind == "volume":
                    raise
        surface_dir = surface_root / surface_case_name
        fallback_surface_dir = FALLBACK_SURFACE_ROOT / surface_case_name
        if not surface_dir.exists() and fallback_surface_dir.exists():
            surface_dir = fallback_surface_dir
        cases.append(
            CaseSource(
                key=key,
                family_label=family_label,
                case_name=volume_case_name,
                volume_path=volume_path,
                slice_case_name=slice_case_name,
                slice_dir=slice_root / slice_case_name,
                surface_dir=surface_dir,
            )
        )
    return cases


def surface_paths(surface_dir: Path) -> list[Path]:
    paths = sorted(surface_dir.glob("surface_*.pvtu"))
    if not paths:
        raise FileNotFoundError(f"No surface PVTU files found under {surface_dir}")
    return paths


def configure_view(station: Station):
    view = CreateView("RenderView")
    SetActiveView(view)
    view.ViewSize = WINDOW_SIZE
    view.Background = [1.0, 1.0, 1.0]
    set_if_present(view, "UseColorPaletteForBackground", 0)
    set_if_present(view, "OrientationAxesVisibility", 0)
    view.CameraPosition = list(station.camera_position)
    view.CameraFocalPoint = list(station.camera_focus)
    view.CameraViewUp = list(station.camera_up)
    view.CameraParallelProjection = 1
    view.CameraParallelScale = station.parallel_scale
    return view


def configure_mach_lut(view):
    lut = GetColorTransferFunction("Mach")
    for preset in ("Turbo", "Rainbow Uniform", "Jet"):
        try:
            lut.ApplyPreset(preset, True)
            break
        except Exception:
            continue
    lut.RescaleTransferFunction(*MACH_RANGE)
    pwf = GetOpacityTransferFunction("Mach")
    pwf.RescaleTransferFunction(*MACH_RANGE)
    bar = GetScalarBar(lut, view)
    bar.Title = "Mach"
    bar.ComponentTitle = ""
    bar.Orientation = "Horizontal"
    bar.WindowLocation = "Any Location"
    bar.Position = [0.64, 0.055]
    set_if_present(bar, "Position2", [0.30, 0.085])
    set_if_present(bar, "ScalarBarLength", 0.30)
    set_if_present(bar, "ScalarBarThickness", 20)
    set_if_present(bar, "TitleFontSize", 23)
    set_if_present(bar, "LabelFontSize", 17)
    set_if_present(bar, "LabelFormat", "%-#6.2f")
    set_if_present(bar, "UseCustomLabels", 1)
    set_if_present(bar, "CustomLabels", [0.0, 0.1, 0.2, 0.3, 0.4, 0.45])
    set_if_present(bar, "AddRangeLabels", 0)
    set_if_present(bar, "TextColor", [0.0, 0.0, 0.0])
    set_if_present(bar, "TitleColor", [0.0, 0.0, 0.0])
    return lut


def create_slice(source, station: Station):
    sliced = Slice(Input=source)
    sliced.SliceType = "Plane"
    sliced.SliceType.Origin = list(station.origin)
    sliced.SliceType.Normal = list(station.normal)
    sliced.UpdatePipeline()
    return sliced


def load_surface_sources(paths: list[Path]):
    sources = []
    for path in paths:
        source = OpenDataFile(str(path))
        source.UpdatePipeline()
        sources.append(source)
    return sources


def add_surface_intersections(view, sources, station: Station, mode: str):
    proxies = []
    displays = []
    for source in sources:
        sliced = create_slice(source, station)
        display = Show(sliced, view)
        display.Representation = "Surface"
        ColorBy(display, ("POINTS", None))
        if mode == "mesh":
            display.DiffuseColor = [0.86, 0.86, 0.86]
            display.AmbientColor = [0.86, 0.86, 0.86]
        else:
            display.DiffuseColor = [0.02, 0.09, 0.25]
            display.AmbientColor = [0.02, 0.09, 0.25]
        set_if_present(display, "LineWidth", 2.0)
        proxies.append(sliced)
        displays.append(display)
    return proxies, displays


def render_one(
    case: CaseSource,
    station: Station,
    mode: str,
    output_path: Path,
    overwrite: bool,
    input_source,
    input_path: Path,
    input_case_name: str,
    source_is_slice: bool,
    surface_sources,
    point_arrays: list[str],
    cell_arrays: list[str],
) -> dict[str, str]:
    if output_path.exists() and not overwrite:
        return {
            "case_key": case.key,
            "case_name": input_case_name,
            "station": station.key,
            "mode": mode,
            "status": "skipped_exists",
            "output_path": str(output_path),
        }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    view = configure_view(station)
    displayed_slice = None
    surface_proxies = []
    bounds = ()
    try:
        displayed_slice = input_source if source_is_slice else create_slice(input_source, station)
        bounds = tuple(displayed_slice.GetDataInformation().GetBounds())
        display = Show(displayed_slice, view)
        if mode == "mesh":
            display.Representation = "Surface With Edges"
            ColorBy(display, ("POINTS", None))
            display.DiffuseColor = [0.96, 0.96, 0.96]
            display.AmbientColor = [0.96, 0.96, 0.96]
            display.EdgeColor = [0.28, 0.28, 0.28]
            set_if_present(display, "LineWidth", 0.7)
        else:
            display.Representation = "Surface"
            association = "POINTS" if "Mach" in point_arrays else "CELLS"
            ColorBy(display, (association, "Mach"))
            lut = configure_mach_lut(view)
            display.LookupTable = lut
            display.SetScalarBarVisibility(view, True)

        surface_proxies, _ = add_surface_intersections(view, surface_sources, station, mode)
        SaveScreenshot(
            str(output_path),
            view,
            ImageResolution=WINDOW_SIZE,
            TransparentBackground=0,
        )
    finally:
        for proxy in surface_proxies:
            try:
                Hide(proxy, view)
            except Exception:
                pass
            try:
                Delete(proxy)
            except Exception:
                pass
        for proxy in () if source_is_slice else (displayed_slice,):
            if proxy is None:
                continue
            try:
                Hide(proxy, view)
            except Exception:
                pass
            try:
                Delete(proxy)
            except Exception:
                pass
        try:
            Delete(view)
        except Exception:
            pass

    return {
        "case_key": case.key,
        "case_name": input_case_name,
        "family_label": case.family_label,
        "station": station.key,
        "station_title": station.title,
        "mode": mode,
        "status": "written",
        "input_kind": "slice" if source_is_slice else "volume",
        "input_path": str(input_path),
        "volume_path": "" if source_is_slice else str(input_path),
        "surface_dir": str(case.surface_dir),
        "origin": " ".join(f"{value:g}" for value in station.origin),
        "normal": " ".join(f"{value:g}" for value in station.normal),
        "slice_bounds": " ".join(f"{value:g}" for value in bounds),
        "point_arrays": ";".join(point_arrays),
        "cell_arrays": ";".join(cell_arrays),
        "mach_range": f"{MACH_RANGE[0]:g} {MACH_RANGE[1]:g}",
        "output_path": str(output_path),
    }


def write_manifest(path: Path, rows: list[dict[str, str]]) -> None:
    fields = [
        "case_key",
        "case_name",
        "family_label",
        "station",
        "station_title",
        "mode",
        "status",
        "input_kind",
        "input_path",
        "volume_path",
        "surface_dir",
        "origin",
        "normal",
        "slice_bounds",
        "point_arrays",
        "cell_arrays",
        "mach_range",
        "output_path",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows({field: row.get(field, "") for field in fields} for row in rows)


def main() -> int:
    args = parse_args()
    cases = discover_cases(
        args.volume_root.resolve(),
        args.slice_root.resolve(),
        args.surface_root.resolve(),
        args.mesh_set,
        args.input_kind,
        set(args.case or []),
    )
    output_root = (
        args.output_root.resolve()
        if args.output_root is not None
        else DEFAULT_OUTPUT_ROOTS[args.mesh_set].resolve()
    )
    selected_keys = set(args.station or [station.key for station in STATIONS])
    stations = [station for station in STATIONS if station.key in selected_keys]
    rows: list[dict[str, str]] = []
    for case in cases:
        surface_sources = []
        try:
            print(f"Loading surface geometry once for {case.key}: {case.surface_dir}")
            surface_sources = load_surface_sources(surface_paths(case.surface_dir))
            slice_paths: dict[str, Path] = {}
            if args.input_kind != "volume" and case.slice_case_name:
                try:
                    slice_paths = {
                        station.key: find_slice_path(case.slice_dir, station)
                        for station in stations
                    }
                except FileNotFoundError:
                    if args.input_kind == "slice":
                        raise
                    slice_paths = {}

            if slice_paths:
                print(f"Using cloud SliceOutput for {case.key}: {case.slice_dir}")
                for station in stations:
                    input_path = slice_paths[station.key]
                    source = OpenDataFile(str(input_path))
                    source.UpdatePipeline()
                    try:
                        point_arrays, cell_arrays = point_and_cell_arrays(source)
                        if "Mach" not in point_arrays and "Mach" not in cell_arrays:
                            raise RuntimeError(
                                f"Mach is missing from {input_path}; "
                                f"point={point_arrays}, cell={cell_arrays}"
                            )
                        for mode in ("mesh", "mach"):
                            output_path = (
                                output_root
                                / "individual"
                                / station.key
                                / f"aoa15_{case.key}_{station.key}_{mode}.png"
                            )
                            print(f"Rendering {case.key} / {station.key} / {mode}")
                            row = render_one(
                                case,
                                station,
                                mode,
                                output_path,
                                args.overwrite,
                                source,
                                input_path,
                                case.slice_case_name,
                                True,
                                surface_sources,
                                point_arrays,
                                cell_arrays,
                            )
                            rows.append(row)
                            print(f"  {row['status']}: {output_path}")
                    finally:
                        Delete(source)
            else:
                if case.volume_path is None:
                    raise FileNotFoundError(
                        f"Neither cloud slices nor a volume PVTU are available for {case.key}"
                    )
                print(f"Loading volume once for {case.key}: {case.volume_path}")
                volume = OpenDataFile(str(case.volume_path))
                volume.UpdatePipeline()
                try:
                    point_arrays, cell_arrays = point_and_cell_arrays(volume)
                    if "Mach" not in point_arrays and "Mach" not in cell_arrays:
                        raise RuntimeError(
                            f"Mach is missing from {case.volume_path}; "
                            f"point={point_arrays}, cell={cell_arrays}"
                        )
                    for station in stations:
                        for mode in ("mesh", "mach"):
                            output_path = (
                                output_root
                                / "individual"
                                / station.key
                                / f"aoa15_{case.key}_{station.key}_{mode}.png"
                            )
                            print(f"Rendering {case.key} / {station.key} / {mode}")
                            row = render_one(
                                case,
                                station,
                                mode,
                                output_path,
                                args.overwrite,
                                volume,
                                case.volume_path,
                                case.case_name,
                                False,
                                surface_sources,
                                point_arrays,
                                cell_arrays,
                            )
                            rows.append(row)
                            print(f"  {row['status']}: {output_path}")
                finally:
                    Delete(volume)
        finally:
            for source in surface_sources:
                try:
                    Delete(source)
                except Exception:
                    pass
    manifest = output_root / "render_manifest.csv"
    write_manifest(manifest, rows)
    print(f"Manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
