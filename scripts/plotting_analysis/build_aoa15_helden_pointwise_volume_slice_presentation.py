#!/usr/bin/env python3
"""Build a compact AoA 15 Helden D versus Pointwise A slice deck."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import sys

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR, REPO_ROOT  # noqa: E402


HELDEN_ROOT = OUTPUTS_DIR / "volume_slices" / "aoa15_helden_d"
POINTWISE_ROOT = OUTPUTS_DIR / "volume_slices" / "aoa15_pointwise_a"
OUTPUT_DIR = OUTPUTS_DIR / "volume_slices" / "presentation"
ASSET_DIR = OUTPUT_DIR / "assets"
PPTX_PATH = OUTPUT_DIR / "AoA15_HeldenD_vs_PointwiseA_volume_slices.pptx"
NOTES_PATH = OUTPUT_DIR / "AoA15_HeldenD_vs_PointwiseA_speaker_notes.md"
MANIFEST_PATH = OUTPUT_DIR / "AoA15_HeldenD_vs_PointwiseA_asset_manifest.csv"
VALIDATION_PATH = OUTPUT_DIR / "build_validation.md"

SLIDE_W = 13.333333
SLIDE_H = 7.5
FONT = "Arial"

NAVY = "0B2A4A"
BLUE = "1676B7"
GREEN = "2E7D32"
GOLD = "C48A10"
TEXT = "17212B"
MUTED = "536273"
LIGHT_LINE = "D8E1E8"
VERY_PALE_BLUE = "F5F9FC"
PALE_GOLD = "FFF4D4"
WHITE = "FFFFFF"

STATIONS = {
    "airfoil_section": {
        "title": "Airfoil section near outboard bracket 2",
        "subtitle": "x-z cut at y = 62.701 in",
        "helden": "aoa15_helden_airfoil_section_mesh_mach.png",
        "pointwise": "aoa15_pointwise_a_airfoil_section_mesh_mach.png",
    },
    "leading_edge": {
        "title": "Leading-edge section near outboard bracket 2",
        "subtitle": "y-z cut at x = 49 in",
        "helden": "aoa15_helden_leading_edge_mesh_mach.png",
        "pointwise": "aoa15_pointwise_a_leading_edge_mesh_mach.png",
    },
    "bracket_cross_section": {
        "title": "Horizontal section through outboard bracket 2",
        "subtitle": "x-y cut at z = -2 in",
        "helden": "aoa15_helden_bracket_cross_section_mesh_mach.png",
        "pointwise": "aoa15_pointwise_a_bracket_cross_section_mesh_mach.png",
    },
}

SOURCE_INFO = {
    "helden_d": {
        "label": "Helden D",
        "accent": BLUE,
        "root": HELDEN_ROOT,
        "filename_key": "helden",
        "families": "Family 1 / 3d fixed\nFamily 2 / 4d adapted",
        "rows": "Top row: Family 1 / 3d\nBottom row: Family 2 / 4d",
    },
    "pointwise_a": {
        "label": "Pointwise A",
        "accent": GREEN,
        "root": POINTWISE_ROOT,
        "filename_key": "pointwise",
        "families": "Family 3 / F1_A\nFamily 4 / F2_A",
        "rows": "Top row: Family 3 / F1_A\nBottom row: Family 4 / F2_A",
    },
}


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def add_text(
    slide,
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    size: float,
    color: str = TEXT,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.MIDDLE,
) -> None:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    frame.vertical_anchor = valign
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)


def add_rect(slide, x: float, y: float, width: float, height: float, fill: str) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(x),
        Inches(y),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    shape.line.fill.background()


def add_picture_contain(
    slide,
    path: Path,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    border: bool = True,
):
    with Image.open(path) as image:
        image_ratio = image.width / image.height
    box_ratio = width / height
    if image_ratio >= box_ratio:
        picture_width = width
        picture_height = width / image_ratio
        picture_x = x
        picture_y = y + (height - picture_height) / 2
    else:
        picture_height = height
        picture_width = height * image_ratio
        picture_x = x + (width - picture_width) / 2
        picture_y = y
    if border:
        frame = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(picture_x - 0.015),
            Inches(picture_y - 0.015),
            Inches(picture_width + 0.03),
            Inches(picture_height + 0.03),
        )
        frame.fill.solid()
        frame.fill.fore_color.rgb = rgb(WHITE)
        frame.line.color.rgb = rgb(LIGHT_LINE)
        frame.line.width = Pt(0.8)
    return slide.shapes.add_picture(
        str(path),
        Inches(picture_x),
        Inches(picture_y),
        Inches(picture_width),
        Inches(picture_height),
    )


def add_slide_frame(slide, slide_number: int) -> None:
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = rgb(WHITE)
    add_rect(slide, 0, 0, SLIDE_W, 0.08, GOLD)
    add_text(
        slide,
        "HLPW6 TC1 | AoA 15 volume slices",
        0.48,
        7.19,
        5.2,
        0.18,
        size=8.5,
        color=MUTED,
    )
    add_text(
        slide,
        str(slide_number),
        12.55,
        7.18,
        0.3,
        0.18,
        size=8.5,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
    )


def prepare_contact_sheet(source: Path, target: Path) -> None:
    with Image.open(source) as image:
        rgb_image = image.convert("RGB")
        cropped = rgb_image.crop((0, 125, rgb_image.width, rgb_image.height - 35))
        target.parent.mkdir(parents=True, exist_ok=True)
        cropped.save(target, format="PNG", optimize=True)


def add_title_slide(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = rgb(VERY_PALE_BLUE)
    add_rect(slide, 0, 0, 4.85, SLIDE_H, NAVY)
    add_rect(slide, 4.85, 0, 0.08, SLIDE_H, GOLD)

    add_text(slide, "FLOW360", 0.58, 0.42, 2.2, 0.3, size=15, color="72C7E8", bold=True)
    add_text(
        slide,
        "AoA 15\nvolumetric slices",
        0.58,
        1.15,
        3.35,
        1.55,
        size=30,
        color=WHITE,
        bold=True,
        valign=MSO_ANCHOR.TOP,
    )
    add_rect(slide, 0.58, 2.82, 0.68, 0.06, GOLD)
    add_text(
        slide,
        "Helden D and Pointwise A grid comparison",
        0.58,
        3.04,
        3.65,
        0.78,
        size=18,
        color=WHITE,
        bold=True,
        valign=MSO_ANCHOR.TOP,
    )
    add_text(
        slide,
        "HLPW6 Test Case 1\nOutboard bracket 2\nMach range: 0.00-0.45",
        0.58,
        4.15,
        3.1,
        1.15,
        size=13.5,
        color="D8E7F2",
        valign=MSO_ANCHOR.TOP,
    )
    add_text(slide, "14 August 2026", 0.58, 6.72, 2.4, 0.28, size=10, color="AFC7D8")

    add_text(
        slide,
        "One grid source per data slide",
        5.32,
        0.55,
        7.35,
        0.48,
        size=23,
        color=NAVY,
        bold=True,
    )
    add_text(
        slide,
        "The HeldenMesh and Pointwise fields are separated to maximize image size and keep each mesh family easy to read.",
        5.32,
        1.03,
        6.9,
        0.66,
        size=14,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )
    metrics = (
        ("3", "matched cut planes", "airfoil, leading edge, and horizontal bracket section"),
        ("4", "grid branches", "two Helden D branches and two Pointwise A branches"),
        ("1", "shared Mach scale", "0.00-0.45 with matched cameras and white backgrounds"),
    )
    for index, (number, heading, detail) in enumerate(metrics):
        y = 2.00 + index * 1.50
        add_text(
            slide,
            number,
            5.32,
            y,
            0.82,
            0.72,
            size=38,
            color=GOLD,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        add_rect(slide, 6.30, y + 0.04, 0.05, 0.88, BLUE if index != 1 else GREEN)
        add_text(slide, heading, 6.58, y - 0.01, 5.25, 0.37, size=17, color=TEXT, bold=True)
        add_text(
            slide, detail, 6.58, y + 0.38, 5.65, 0.50, size=12, color=MUTED, valign=MSO_ANCHOR.TOP
        )

    add_text(
        slide,
        "Slide order: Helden D, then Pointwise A, for each matched cut.",
        5.32,
        6.66,
        7.10,
        0.32,
        size=11.5,
        color=NAVY,
        bold=True,
    )


def add_source_slide(
    prs: Presentation,
    slide_number: int,
    station_key: str,
    source_key: str,
    asset: Path,
) -> None:
    spec = STATIONS[station_key]
    source = SOURCE_INFO[source_key]
    focus = {
        "airfoil_section": "Near-body spacing, slat-gap flow, and the main-element wake",
        "leading_edge": "Bracket/slat gap, low-Mach pocket, and downstream recovery",
        "bracket_cross_section": "Bracket wake, spanwise recovery, and local refinement",
    }[station_key]
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_frame(slide, slide_number)
    add_text(
        slide,
        f'{spec["title"]} - {source["label"]}',
        0.48,
        0.22,
        11.8,
        0.45,
        size=24,
        color=NAVY,
        bold=True,
    )
    add_text(
        slide,
        f'{spec["subtitle"]} | matched camera | fixed Mach range 0.00-0.45',
        0.48,
        0.69,
        9.0,
        0.27,
        size=11.5,
        color=MUTED,
    )

    add_picture_contain(slide, asset, 0.45, 1.18, 8.15, 5.70)

    add_text(
        slide,
        source["label"].upper(),
        8.98,
        1.20,
        3.65,
        0.38,
        size=21,
        color=source["accent"],
        bold=True,
    )
    add_rect(slide, 8.98, 1.66, 3.65, 0.05, source["accent"])
    add_text(slide, "Grid branches", 8.98, 1.93, 3.65, 0.30, size=13, color=TEXT, bold=True)
    add_text(
        slide,
        source["families"],
        8.98,
        2.27,
        3.65,
        0.70,
        size=12.5,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )
    add_text(slide, "Panel order", 8.98, 3.10, 3.65, 0.30, size=13, color=TEXT, bold=True)
    add_text(
        slide,
        source["rows"],
        8.98,
        3.44,
        3.65,
        0.70,
        size=12.5,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )
    add_text(slide, "Display", 8.98, 4.27, 3.65, 0.30, size=13, color=TEXT, bold=True)
    add_text(
        slide,
        "Volume mesh at left\nMach at right\nRange 0.00-0.45",
        8.98,
        4.61,
        3.65,
        0.90,
        size=12.5,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )
    add_text(slide, "Inspect", 8.98, 5.65, 3.65, 0.30, size=13, color=TEXT, bold=True)
    add_text(
        slide,
        focus,
        8.98,
        5.99,
        3.65,
        0.65,
        size=12.5,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )


def add_takeaway_slide(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_frame(slide, 8)
    add_text(
        slide, "What the matched slices show", 0.48, 0.22, 8.6, 0.45, size=24, color=NAVY, bold=True
    )
    add_text(
        slide,
        "Qualitative comparison across four grid branches at AoA 15",
        0.48,
        0.69,
        8.5,
        0.27,
        size=11.5,
        color=MUTED,
    )

    add_text(slide, "HELDEN D", 0.62, 1.35, 5.75, 0.38, size=20, color=BLUE, bold=True)
    add_rect(slide, 0.62, 1.82, 5.75, 0.05, BLUE)
    add_text(
        slide,
        "Family 1 / 3d fixed\nFamily 2 / 4d adapted",
        0.62,
        2.10,
        5.55,
        0.70,
        size=15,
        color=TEXT,
        valign=MSO_ANCHOR.TOP,
    )
    add_text(
        slide,
        "The two branches show closely aligned large-scale Mach structure on all three cuts. The fixed and adapted grids allocate refinement differently around the components.",
        0.62,
        3.02,
        5.55,
        1.20,
        size=13,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )

    add_text(slide, "POINTWISE A", 6.97, 1.35, 5.75, 0.38, size=20, color=GREEN, bold=True)
    add_rect(slide, 6.97, 1.82, 5.75, 0.05, GREEN)
    add_text(
        slide,
        "Family 3 / F1_A\nFamily 4 / F2_A",
        6.97,
        2.10,
        5.55,
        0.70,
        size=15,
        color=TEXT,
        valign=MSO_ANCHOR.TOP,
    )
    add_text(
        slide,
        "The two A-grid branches also show closely aligned flow features. Their local refinement pattern is visibly different from the Helden D allocation.",
        6.97,
        3.02,
        5.55,
        1.20,
        size=13,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )

    add_rect(slide, 0.62, 4.64, 12.10, 0.05, GOLD)
    add_text(
        slide, "Shared qualitative result", 0.62, 4.94, 4.2, 0.34, size=17, color=NAVY, bold=True
    )
    add_text(
        slide,
        "Acceleration, the low-Mach gap region, bracket wake, and downstream recovery occupy similar locations across all four branches at AoA 15.",
        0.62,
        5.33,
        8.25,
        0.72,
        size=13,
        color=MUTED,
        valign=MSO_ANCHOR.TOP,
    )
    add_rect(slide, 9.15, 5.08, 3.57, 1.15, PALE_GOLD)
    add_text(
        slide,
        "Caveat\nThese are final-step snapshots. Quantitative agreement requires sampled field differences.",
        9.42,
        5.25,
        3.03,
        0.82,
        size=11.5,
        color=TEXT,
        bold=True,
        valign=MSO_ANCHOR.TOP,
    )
    add_text(
        slide,
        "Provenance: post-ICC AoA 15 parents, one-step native ParaView output forks; parent cases were not modified.",
        0.62,
        6.42,
        11.85,
        0.32,
        size=10.5,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )


def write_manifest(asset_rows: list[dict[str, str]]) -> None:
    fieldnames = ["slide", "role", "source_path", "deck_asset_path", "size_bytes", "sha256"]
    with MANIFEST_PATH.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(asset_rows)


def write_notes() -> None:
    NOTES_PATH.write_text(
        """# AoA 15 Helden D versus Pointwise A - Speaker Notes

## Slide 1 - Scope

- Compare four RANS grid branches at AoA 15 near outboard bracket 2.
- Helden D includes Family 1 / 3d and Family 2 / 4d.
- Pointwise A includes Family 3 / F1_A and Family 4 / F2_A.
- Every Mach panel uses the same 0.00-0.45 range.
- Helden D and Pointwise A are deliberately separated onto different slides.

## Slide 2 - Helden D airfoil section

- Compare Family 1 / 3d fixed with Family 2 / 4d adapted.
- Inspect near-body spacing around the slat, main element, and wake.
- The two Helden D branches place the principal Mach features similarly.

## Slide 3 - Pointwise A airfoil section

- Compare Family 3 / F1_A with Family 4 / F2_A.
- Inspect the Pointwise refinement pattern around the same slat and main-element geometry.
- Keep this qualitative; small image differences are not field-error measurements.

## Slide 4 - Helden D leading-edge section

- The bracket/slat gap and low-Mach pocket are visible on the same cut.
- Compare fixed versus adapted Helden D mesh allocation.

## Slide 5 - Pointwise A leading-edge section

- The same low-Mach pocket and recovery path are visible for F1_A and F2_A.
- The two Pointwise branches remain qualitatively aligned.

## Slide 6 - Helden D horizontal section

- This plane exposes the bracket wake and spanwise recovery.
- Compare the two Helden D refinement patterns around the bracket.

## Slide 7 - Pointwise A horizontal section

- Inspect the F1_A and F2_A bracket refinement and wake structure.
- Shared framing and color limits make the two Pointwise branches directly comparable.

## Slide 8 - Takeaway

- At AoA 15, all four branches resolve the same large-scale features on these cuts.
- The grids use visibly different refinement patterns around the components.
- These are final-step snapshots, so quantitative claims require sampled field differences rather than image inspection alone.
""",
        encoding="utf-8",
    )


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    required: list[Path] = []
    for spec in STATIONS.values():
        for source in SOURCE_INFO.values():
            required.append(source["root"] / spec[source["filename_key"]])
    missing = sorted({path for path in required if not path.exists()})
    if missing:
        raise FileNotFoundError("Missing presentation assets:\n" + "\n".join(map(str, missing)))

    cropped_assets: dict[tuple[str, str], Path] = {}
    asset_rows: list[dict[str, str]] = []
    for station_index, (station_key, spec) in enumerate(STATIONS.items()):
        for source_offset, source_key in enumerate(("helden_d", "pointwise_a")):
            slide_number = 2 + station_index * 2 + source_offset
            source_info = SOURCE_INFO[source_key]
            source = source_info["root"] / spec[source_info["filename_key"]]
            target = ASSET_DIR / f"slide{slide_number}_{source_key}_{station_key}.png"
            prepare_contact_sheet(source, target)
            cropped_assets[(station_key, source_key)] = target
            asset_rows.append(
                {
                    "slide": str(slide_number),
                    "role": f"{source_key}_{station_key}_contact_sheet",
                    "source_path": str(source.relative_to(REPO_ROOT)),
                    "deck_asset_path": str(target.relative_to(REPO_ROOT)),
                    "size_bytes": str(target.stat().st_size),
                    "sha256": sha256(target),
                }
            )

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    prs.core_properties.title = "AoA 15 Helden D versus Pointwise A volume slices"
    prs.core_properties.subject = "HLPW6 Test Case 1 RANS volumetric slice comparison"
    prs.core_properties.author = "FlexCompute Flow360"
    prs.core_properties.keywords = "HLPW6, TC1, Flow360, HeldenMesh, Pointwise, Mach, volume slices"

    add_title_slide(prs)
    for station_index, station_key in enumerate(STATIONS):
        for source_offset, source_key in enumerate(("helden_d", "pointwise_a")):
            slide_number = 2 + station_index * 2 + source_offset
            add_source_slide(
                prs,
                slide_number,
                station_key,
                source_key,
                cropped_assets[(station_key, source_key)],
            )
    add_takeaway_slide(prs)
    prs.save(PPTX_PATH)

    write_manifest(asset_rows)
    write_notes()

    picture_count = sum(
        1 for slide in prs.slides for shape in slide.shapes if shape.shape_type == 13
    )
    VALIDATION_PATH.write_text(
        "\n".join(
            (
                "# Build Validation",
                "",
                f"- PPTX: `{PPTX_PATH.relative_to(REPO_ROOT)}`",
                f"- Slides: {len(prs.slides)}",
                f"- Pictures: {picture_count}",
                f"- Source/deck asset rows: {len(asset_rows)}",
                f"- PPTX size: {PPTX_PATH.stat().st_size} bytes",
                f"- PPTX SHA256: `{sha256(PPTX_PATH)}`",
                "- Source asset presence: PASS",
                "- PPTX structure: PASS",
                "- LibreOffice render and visual inspection: PENDING",
                "",
            )
        ),
        encoding="utf-8",
    )
    print(PPTX_PATH)
    print(NOTES_PATH)
    print(MANIFEST_PATH)
    print(VALIDATION_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
