#!/usr/bin/env python3
"""Compose ParaView AoA 15 slice renders into HeldenMesh-style comparisons."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR


DEFAULT_ROOTS = {
    "pointwise": OUTPUTS_DIR / "volume_slices" / "aoa15_pointwise_d",
    "pointwise_a": OUTPUTS_DIR / "volume_slices" / "aoa15_pointwise_a",
    "helden": OUTPUTS_DIR / "volume_slices" / "aoa15_helden_d",
    "helden_finest": OUTPUTS_DIR / "volume_slices" / "aoa15_helden_finest",
    "finest_all": OUTPUTS_DIR / "volume_slices" / "aoa15_all_finest",
    "all": OUTPUTS_DIR / "volume_slices" / "aoa15_all_d_grids",
}
STATIONS = {
    "airfoil_section": "Airfoil cut through wing near outboard bracket 2",
    "leading_edge": "Leading-edge cut through wing near outboard bracket 2",
    "bracket_cross_section": "Horizontal cross-section through outboard bracket 2",
}
MESH_SET_LABELS = {
    "pointwise": "Pointwise D grids",
    "pointwise_a": "Pointwise A grids",
    "helden": "HeldenMesh D grids",
    "helden_finest": "finest HeldenMesh grids",
    "finest_all": "finest grids from all four families",
    "all": "all D grids",
}
CASE_SETS = {
    "pointwise_a": (
        ("family3_F1_A", "Family 3 / F1_A (Pointwise F1 A)"),
        ("family4_F2_A", "Family 4 / F2_A (Pointwise F2 A)"),
    ),
    "pointwise": (
        ("family3_F1_D", "Family 3 / F1_D (Pointwise F1 D)"),
        ("family4_F2_D", "Family 4 / F2_D (Pointwise F2 D)"),
    ),
    "helden": (
        ("family1_3d", "Family 1 / 3d (HeldenMesh Series 3 D)"),
        ("family2_4d", "Family 2 / 4d (HeldenMesh Series 4 D)"),
    ),
    "helden_finest": (
        ("family1_3f", "Family 1 / 3f (finest fixed HeldenMesh)"),
        ("family2_4f", "Family 2 / 4f (finest adapted HeldenMesh)"),
    ),
}
CASE_SETS["all"] = CASE_SETS["helden"] + CASE_SETS["pointwise"]
CASE_SETS["finest_all"] = CASE_SETS["helden_finest"] + CASE_SETS["pointwise"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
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
    parser.add_argument("--root", type=Path)
    parser.add_argument("--station", action="append", choices=sorted(STATIONS))
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidates = (
        Path("/usr/share/fonts/truetype/dejavu") / name,
        Path("/usr/share/fonts/dejavu") / name,
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def centered(
    draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str, font, fill
) -> None:
    left, top, right, bottom = box
    text_box = draw.textbbox((0, 0), text, font=font)
    width = text_box[2] - text_box[0]
    height = text_box[3] - text_box[1]
    draw.text(
        (left + (right - left - width) / 2, top + (bottom - top - height) / 2),
        text,
        font=font,
        fill=fill,
    )


def input_path(root: Path, case_key: str, station: str, mode: str) -> Path:
    return root / "individual" / station / f"aoa15_{case_key}_{station}_{mode}.png"


def compose_station(
    root: Path,
    station: str,
    mesh_set: str,
    cases: tuple[tuple[str, str], ...],
    overwrite: bool,
) -> Path:
    title = STATIONS[station]
    output_name = f"aoa15_{mesh_set}_{station}_mesh_mach.png"
    output_path = root / output_name
    if output_path.exists() and not overwrite:
        return output_path

    images: dict[tuple[str, str], Image.Image] = {}
    for case_key, _ in cases:
        for mode in ("mesh", "mach"):
            path = input_path(root, case_key, station, mode)
            if not path.exists():
                raise FileNotFoundError(f"Missing ParaView render: {path}")
            images[(case_key, mode)] = Image.open(path).convert("RGB")

    sample = next(iter(images.values()))
    image_width, image_height = sample.size
    margin = 42
    gutter = 20
    title_height = 92
    subtitle_height = 42
    column_height = 48
    row_label_height = 46
    footer_height = 52
    canvas_width = 2 * image_width + gutter + 2 * margin
    canvas_height = (
        title_height
        + subtitle_height
        + column_height
        + len(cases) * (row_label_height + image_height)
        + footer_height
        + margin
    )
    canvas = Image.new("RGB", (canvas_width, canvas_height), "white")
    draw = ImageDraw.Draw(canvas)
    navy = (12, 42, 75)
    dark = (34, 34, 34)
    muted = (80, 88, 96)
    line = (205, 210, 216)
    title_font = load_font(48, bold=True)
    subtitle_font = load_font(25)
    header_font = load_font(30, bold=True)
    row_font = load_font(27, bold=True)
    footer_font = load_font(21)

    centered(draw, (margin, 8, canvas_width - margin, title_height), title, title_font, navy)
    centered(
        draw,
        (margin, title_height - 2, canvas_width - margin, title_height + subtitle_height),
        f"HLPW6 TC1, AoA 15 deg | {MESH_SET_LABELS[mesh_set]} | matched camera and Mach range",
        subtitle_font,
        muted,
    )
    y = title_height + subtitle_height
    centered(
        draw, (margin, y, margin + image_width, y + column_height), "Volume mesh", header_font, dark
    )
    centered(
        draw,
        (margin + image_width + gutter, y, canvas_width - margin, y + column_height),
        "Mach",
        header_font,
        dark,
    )
    y += column_height
    draw.line((margin, y, canvas_width - margin, y), fill=line, width=2)

    for case_key, case_label in cases:
        centered(
            draw,
            (margin, y, canvas_width - margin, y + row_label_height),
            case_label,
            row_font,
            navy,
        )
        y += row_label_height
        canvas.paste(images[(case_key, "mesh")], (margin, y))
        canvas.paste(images[(case_key, "mach")], (margin + image_width + gutter, y))
        y += image_height
        draw.line((margin, y, canvas_width - margin, y), fill=line, width=2)

    footer = "Outboard-bracket-2 region; matched planes and cameras; Mach range 0.00-0.45; ParaView offscreen rendering"
    centered(
        draw, (margin, y, canvas_width - margin, y + footer_height), footer, footer_font, muted
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG", optimize=True)
    for image in images.values():
        image.close()
    return output_path


def main() -> int:
    args = parse_args()
    root = args.root.resolve() if args.root is not None else DEFAULT_ROOTS[args.mesh_set].resolve()
    cases = CASE_SETS[args.mesh_set]
    for station in args.station or list(STATIONS):
        output = compose_station(root, station, args.mesh_set, cases, args.overwrite)
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
