from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np


VECTOR_COMPONENTS = {
    "x": 0,
    "y": 1,
    "z": 2,
    "0": 0,
    "1": 1,
    "2": 2,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render Flow360 surface-output file(s) off-screen with PyVista."
    )
    parser.add_argument(
        "--file",
        required=True,
        nargs="+",
        type=Path,
        help="Input .pvtu/.vtu/.vtp/.vtk file(s).",
    )
    parser.add_argument("--output", required=True, type=Path, help="Output PNG path.")
    parser.add_argument("--field", default="CfVec", help="Field to color by.")
    parser.add_argument(
        "--component",
        default="magnitude",
        help="Vector component to render: magnitude, x, y, z, 0, 1, or 2.",
    )
    parser.add_argument("--cmap", default="viridis", help="Matplotlib/PyVista colormap name.")
    parser.add_argument(
        "--view",
        default="iso",
        choices=["top", "bottom", "side", "iso", "front", "back"],
        help="Camera view.",
    )
    parser.add_argument("--show-edges", action="store_true", help="Draw mesh edges.")
    parser.add_argument("--clim-min", type=float, help="Color scale minimum.")
    parser.add_argument("--clim-max", type=float, help="Color scale maximum.")
    parser.add_argument(
        "--scalar-bar-title",
        help="Override the scalar bar title. Defaults to a clean field label.",
    )
    parser.add_argument("--title", help="Optional title text to draw in the saved PNG.")
    parser.add_argument(
        "--title-font-size",
        type=int,
        default=22,
        help="Font size for --title.",
    )
    parser.add_argument(
        "--window-size",
        nargs=2,
        type=int,
        default=[1800, 1200],
        metavar=("WIDTH", "HEIGHT"),
        help="Screenshot window size in pixels.",
    )
    return parser.parse_args()


def load_pyvista():
    os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")

    try:
        import pyvista as pv
    except Exception as exc:
        raise SystemExit(
            "ERROR: pyvista is required to render snapshots. "
            "Install it with: pip install pyvista\n"
            f"{type(exc).__name__}: {exc}"
        ) from exc

    pv.OFF_SCREEN = True
    return pv


def combined_dataset(dataset):
    if hasattr(dataset, "point_data") and hasattr(dataset, "cell_data"):
        return dataset

    if hasattr(dataset, "combine"):
        try:
            return dataset.combine()
        except Exception:
            return dataset

    return dataset


def print_available_arrays(mesh) -> None:
    point_arrays = list(getattr(mesh, "point_data", {}).keys())
    cell_arrays = list(getattr(mesh, "cell_data", {}).keys())

    print("Available point_data arrays:")
    if point_arrays:
        for name in point_arrays:
            print(f"  - {name}")
    else:
        print("  (none)")

    print("Available cell_data arrays:")
    if cell_arrays:
        for name in cell_arrays:
            print(f"  - {name}")
    else:
        print("  (none)")


def find_array(mesh, field: str):
    if field in mesh.point_data:
        return "point", field, np.asarray(mesh.point_data[field])
    if field in mesh.cell_data:
        return "cell", field, np.asarray(mesh.cell_data[field])

    field_lower = field.lower()
    for name in mesh.point_data:
        if str(name).lower() == field_lower:
            return "point", name, np.asarray(mesh.point_data[name])
    for name in mesh.cell_data:
        if str(name).lower() == field_lower:
            return "cell", name, np.asarray(mesh.cell_data[name])

    point_arrays = list(mesh.point_data.keys())
    cell_arrays = list(mesh.cell_data.keys())
    raise ValueError(
        f"Field '{field}' not found. "
        f"point_data={point_arrays}; cell_data={cell_arrays}"
    )


def is_vector_array(values: np.ndarray) -> bool:
    return values.ndim == 2 and values.shape[1] >= 2


def add_scalar_for_render(mesh, field: str, component: str) -> tuple[str, str, np.ndarray]:
    location, actual_field, values = find_array(mesh, field)
    component = str(component)

    if is_vector_array(values):
        if component == "magnitude":
            scalar_values = np.linalg.norm(values[:, : min(values.shape[1], 3)], axis=1)
            scalar_name = f"{actual_field}_mag"
            scalar_title = f"|{actual_field}|"
        else:
            component_index = VECTOR_COMPONENTS.get(component.lower())
            if component_index is None:
                raise ValueError(
                    f"Unsupported vector component '{component}'. "
                    "Use magnitude, x, y, z, 0, 1, or 2."
                )
            if component_index >= values.shape[1]:
                raise ValueError(
                    f"Field '{actual_field}' has {values.shape[1]} component(s); "
                    f"component {component} is unavailable."
                )
            scalar_values = values[:, component_index]
            scalar_name = f"{actual_field}_{component}"
            scalar_title = f"{actual_field} {component}"

        if location == "point":
            mesh.point_data[scalar_name] = scalar_values
        else:
            mesh.cell_data[scalar_name] = scalar_values

        return scalar_name, scalar_title, scalar_values

    scalar_values = np.asarray(values).reshape(-1)
    if component != "magnitude":
        print(f"WARNING: field '{actual_field}' is scalar; ignoring --component {component}.")
    return actual_field, actual_field, scalar_values


def default_scalar_bar_title(field: str, component: str, computed_title: str) -> str:
    if str(field).lower() == "cfvec" and str(component).lower() == "magnitude":
        return "|CfVec|"
    return computed_title


def scalar_bar_label_format(clim: list[float]) -> str:
    max_abs = max(abs(float(clim[0])), abs(float(clim[1])))
    if 1.0e-4 <= max_abs < 1.0:
        return "%.3f"
    return "%.3g"


def scalar_bar_args(title: str, clim: list[float]) -> dict[str, object]:
    return {
        "title": title,
        "title_font_size": 22,
        "label_font_size": 16,
        "vertical": False,
        "position_x": 0.30,
        "position_y": 0.06,
        "width": 0.45,
        "height": 0.08,
        "fmt": scalar_bar_label_format(clim),
        "n_labels": 5,
    }


def color_limits(values_list: list[np.ndarray], clim_min: float | None, clim_max: float | None):
    finite_chunks = [
        np.asarray(values).reshape(-1)[np.isfinite(np.asarray(values).reshape(-1))]
        for values in values_list
    ]
    finite_chunks = [values for values in finite_chunks if values.size > 0]
    if not finite_chunks:
        raise ValueError("Cannot set color limits: selected scalar has no finite values.")

    finite_values = np.concatenate(finite_chunks)
    if finite_values.size == 0:
        raise ValueError("Cannot set color limits: selected scalar has no finite values.")

    lower = float(clim_min) if clim_min is not None else float(np.min(finite_values))
    upper = float(clim_max) if clim_max is not None else float(np.max(finite_values))
    if lower >= upper:
        if clim_min is not None or clim_max is not None:
            raise ValueError(f"Invalid color limits: min {lower} must be less than max {upper}.")
        delta = abs(lower) * 0.01 or 1.0
        lower -= delta
        upper += delta
    return [lower, upper]


def call_view(plotter, method_name: str, negative: bool = False) -> None:
    method = getattr(plotter, method_name)
    if negative:
        try:
            method(negative=True)
            return
        except TypeError:
            pass
    method()


def set_camera(plotter, view: str) -> None:
    if view == "top":
        call_view(plotter, "view_xy")
    elif view == "bottom":
        call_view(plotter, "view_xy", negative=True)
    elif view == "side":
        call_view(plotter, "view_yz")
    elif view == "front":
        call_view(plotter, "view_xz")
    elif view == "back":
        call_view(plotter, "view_xz", negative=True)
    elif view == "iso":
        if hasattr(plotter, "view_isometric"):
            plotter.view_isometric()
        elif hasattr(plotter, "isometric_view"):
            plotter.isometric_view()
        else:
            plotter.camera_position = "iso"
    else:
        raise ValueError(f"Unsupported view: {view}")

    plotter.reset_camera()


def main() -> None:
    args = parse_args()

    missing_files = [path for path in args.file if not path.exists()]
    if missing_files:
        missing = "\n".join(str(path) for path in missing_files)
        raise FileNotFoundError(f"Input file(s) not found:\n{missing}")

    pv = load_pyvista()

    render_items = []
    for path in args.file:
        print()
        print(f"Input file: {path}")
        mesh = combined_dataset(pv.read(path))
        print_available_arrays(mesh)

        scalar_name, scalar_title, scalar_values = add_scalar_for_render(
            mesh,
            field=args.field,
            component=args.component,
        )
        render_items.append(
            {
                "path": path,
                "mesh": mesh,
                "scalar_name": scalar_name,
                "scalar_title": scalar_title,
                "scalar_values": scalar_values,
            }
        )

    clim = color_limits(
        [item["scalar_values"] for item in render_items],
        args.clim_min,
        args.clim_max,
    )
    scalar_title = args.scalar_bar_title or default_scalar_bar_title(
        args.field,
        args.component,
        str(render_items[0]["scalar_title"]),
    )
    scalar_bar_options = scalar_bar_args(scalar_title, clim)

    args.output.parent.mkdir(parents=True, exist_ok=True)

    plotter = pv.Plotter(off_screen=True, window_size=tuple(args.window_size))
    plotter.set_background("white")
    for index, item in enumerate(render_items):
        plotter.add_mesh(
            item["mesh"],
            scalars=item["scalar_name"],
            cmap=args.cmap,
            clim=clim,
            show_edges=args.show_edges,
            lighting=True,
            show_scalar_bar=index == 0,
            scalar_bar_args=scalar_bar_options,
        )
    set_camera(plotter, args.view)
    if args.title:
        plotter.add_text(
            args.title,
            position="upper_edge",
            font_size=args.title_font_size,
            color="black",
            shadow=True,
        )

    plotter.screenshot(str(args.output))
    plotter.close()

    rendered_fields = sorted({str(item["scalar_name"]) for item in render_items})
    print(f"Rendered fields: {', '.join(rendered_fields)}")
    print(f"Shared color limits: {clim}")
    print(f"View: {args.view}")
    print(f"Wrote screenshot: {args.output}")


if __name__ == "__main__":
    main()
