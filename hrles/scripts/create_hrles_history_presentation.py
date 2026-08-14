#!/usr/bin/env python3
"""Create a presentation of best-available HRLES force and residual histories."""

from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


REPO_ROOT = Path(__file__).resolve().parents[1]
FORCE_DIR = REPO_ROOT / "outputs" / "hrles_force_histories_best_available"
RESIDUAL_DIR = REPO_ROOT / "outputs" / "hrles_residual_histories_best_available"
DEFAULT_OUTPUT = (
    REPO_ROOT / "outputs" / "presentation" / "CRM_HLS_HRLES_force_and_residual_histories.pptx"
)
AOAS = (10, 15, 20, 25, 30, 35)

SLIDE_WIDTH = 13.333333
SLIDE_HEIGHT = 7.5
FONT = "Liberation Sans"

NAVY = "082B4C"
BLUE = "0072B2"
CYAN = "2AA7D6"
TEAL = "009E73"
ORANGE = "D55E00"
GOLD = "E8B949"
INK = "172B3A"
MID = "5D6C78"
LIGHT = "F2F5F7"
PALE_BLUE = "EAF4F9"
WHITE = "FFFFFF"
GREEN = "2E8B57"
LINE = "D4DCE2"


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def read_index(path: Path) -> dict[int, dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return {int(row["aoa_deg"]): row for row in csv.DictReader(stream)}


def set_background(slide, color: str) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(color)


def add_rect(
    slide,
    x: float,
    y: float,
    width: float,
    height: float,
    fill: str,
    line: str | None = None,
    radius: bool = False,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = rgb(line)
        shape.line.width = Pt(0.8)
    return shape


def add_text(
    slide,
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    size: float = 18,
    color: str = INK,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    margin: float = 0.03,
    font: str = FONT,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    frame.margin_left = Inches(margin)
    frame.margin_right = Inches(margin)
    frame.margin_top = Inches(margin)
    frame.margin_bottom = Inches(margin)
    frame.vertical_anchor = valign
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.space_after = Pt(0)
    run = paragraph.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    return box


def add_paragraphs(
    slide,
    paragraphs: list[tuple[str, float, str, bool]],
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    fill: str | None = None,
    line: str | None = None,
    margin: float = 0.18,
):
    if fill is not None:
        add_rect(slide, x, y, width, height, fill, line, radius=True)
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    frame.margin_left = Inches(margin)
    frame.margin_right = Inches(margin)
    frame.margin_top = Inches(margin)
    frame.margin_bottom = Inches(margin)
    frame.word_wrap = True
    for index, (text, size, color, bold) in enumerate(paragraphs):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(8 if size >= 18 else 5)
        run = paragraph.add_run()
        run.text = text
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = rgb(color)
    return box


def add_picture_contain(slide, path: Path, x: float, y: float, width: float, height: float):
    with Image.open(path) as image:
        image_width, image_height = image.size
    image_ratio = image_width / image_height
    box_ratio = width / height
    if image_ratio >= box_ratio:
        rendered_width = width
        rendered_height = width / image_ratio
    else:
        rendered_height = height
        rendered_width = height * image_ratio
    rendered_x = x + (width - rendered_width) / 2
    rendered_y = y + (height - rendered_height) / 2
    add_rect(
        slide, rendered_x + 0.035, rendered_y + 0.045, rendered_width, rendered_height, "D8E0E5"
    )
    picture = slide.shapes.add_picture(
        str(path),
        Inches(rendered_x),
        Inches(rendered_y),
        width=Inches(rendered_width),
        height=Inches(rendered_height),
    )
    picture.line.color.rgb = rgb(LINE)
    picture.line.width = Pt(0.7)
    return picture


def add_slide_number(slide, number: int, color: str = MID) -> None:
    add_text(
        slide,
        f"{number:02d}",
        12.62,
        7.12,
        0.42,
        0.24,
        size=9,
        color=color,
        bold=True,
        align=PP_ALIGN.RIGHT,
        valign=MSO_ANCHOR.MIDDLE,
    )


def add_section_header(slide, eyebrow: str, title: str, subtitle: str, slide_number: int) -> None:
    add_rect(slide, 0.0, 0.0, SLIDE_WIDTH, 0.12, CYAN)
    add_text(slide, eyebrow.upper(), 0.55, 0.35, 3.2, 0.3, size=11, color=BLUE, bold=True)
    add_text(slide, title, 0.55, 0.72, 12.1, 0.56, size=28, color=NAVY, bold=True)
    add_text(slide, subtitle, 0.55, 1.28, 12.1, 0.42, size=14, color=MID)
    add_slide_number(slide, slide_number)


def add_metric_block(slide, x: float, y: float, width: float, label: str, value: str) -> None:
    add_rect(slide, x, y, width, 0.92, WHITE, "C5D3DD", radius=True)
    add_text(
        slide, label.upper(), x + 0.14, y + 0.10, width - 0.28, 0.20, size=9, color=BLUE, bold=True
    )
    add_text(slide, value, x + 0.14, y + 0.34, width - 0.28, 0.42, size=18, color=NAVY, bold=True)


def add_title_slide(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, NAVY)
    add_rect(slide, 0.0, 0.0, 0.15, SLIDE_HEIGHT, CYAN)
    add_rect(slide, 0.15, 6.98, SLIDE_WIDTH - 0.15, 0.52, GOLD)
    add_text(slide, "HLPW6 TEST CASE 1", 0.72, 0.72, 4.5, 0.32, size=12, color=CYAN, bold=True)
    add_text(slide, "CRM-HLS HRLES/DDES", 0.72, 1.35, 11.8, 0.72, size=34, color=WHITE, bold=True)
    add_text(
        slide,
        "Force and nonlinear residual histories",
        0.72,
        2.10,
        11.8,
        0.64,
        size=28,
        color=WHITE,
    )
    add_text(
        slide,
        "Best completed production chains | AoA 10–35° | 400 physical steps per convective time",
        0.75,
        2.94,
        11.45,
        0.48,
        size=15,
        color="C8DCE8",
    )

    metrics = (
        ("6", "AoA conditions"),
        ("7,000–12,500", "physical steps"),
        ("6 / 6", "residual histories complete from step 0"),
    )
    x_positions = (0.75, 4.55, 8.35)
    for x, (value, label) in zip(x_positions, metrics):
        add_rect(slide, x, 4.16, 3.35, 1.32, "103B61", "2E5877", radius=True)
        add_text(slide, value, x + 0.18, 4.36, 3.0, 0.42, size=24, color=WHITE, bold=True)
        add_text(slide, label, x + 0.18, 4.86, 3.0, 0.34, size=11, color="C8DCE8")
    add_text(slide, date.today().strftime("%B %Y"), 0.75, 6.42, 3.0, 0.26, size=10, color="C8DCE8")
    add_text(
        slide,
        "FlexCompute Flow360",
        9.55,
        6.42,
        2.75,
        0.26,
        size=10,
        color="C8DCE8",
        align=PP_ALIGN.RIGHT,
    )


def add_force_guide_slide(
    prs: Presentation, force_rows: dict[int, dict[str, str]], slide_number: int
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, LIGHT)
    add_section_header(
        slide,
        "Force histories",
        "How to read the time-accurate coefficient histories",
        "One slide per AoA; final reporting statistics are calculated over the last 3 convective times.",
        slide_number,
    )

    items = [
        (
            BLUE,
            "Instantaneous and averaged response",
            "Thin traces are instantaneous coefficients; thick traces are trailing 0.5 CT means.",
        ),
        (
            GOLD,
            "Reporting window",
            "Gold shading marks the final 3 CT; the dashed line and in-panel box report its mean and standard deviation.",
        ),
        (
            MID,
            "Case stitching",
            "Gray shading marks the first 1 CT; dotted vertical lines mark continuation boundaries.",
        ),
        (
            TEAL,
            "Physical interpretation",
            "Oscillation is expected physical unsteadiness in HRLES/DDES, not steady-solver nonconvergence.",
        ),
    ]
    y = 2.02
    for color, heading, body in items:
        add_rect(slide, 0.62, y + 0.05, 0.10, 0.76, color)
        add_text(slide, heading, 0.88, y, 5.25, 0.30, size=16, color=NAVY, bold=True)
        add_text(slide, body, 0.88, y + 0.34, 5.4, 0.58, size=12, color=MID)
        y += 1.03

    add_paragraphs(
        slide,
        [
            ("REPORTING DEFINITIONS", 12, BLUE, True),
            ("400 physical steps = 1 CT", 20, NAVY, True),
            ("Trailing mean: 0.5 CT = 200 steps", 13, INK, False),
            ("Final statistics: 3 CT = 1,200 steps", 13, INK, False),
            ("CMy values use the documented 2.4 normalization correction.", 12, MID, False),
        ],
        7.10,
        2.03,
        5.50,
        2.60,
        fill=WHITE,
        line="C5D3DD",
    )

    total_conditions = len(force_rows)
    min_ct = min(float(row["total_CT"]) for row in force_rows.values())
    max_ct = max(float(row["total_CT"]) for row in force_rows.values())
    add_metric_block(slide, 7.10, 4.92, 1.55, "Conditions", str(total_conditions))
    add_metric_block(slide, 8.85, 4.92, 1.75, "History range", f"{min_ct:.1f}–{max_ct:.1f} CT")
    add_metric_block(slide, 10.80, 4.92, 1.80, "Coefficients", "CL / CD / CMy")
    add_text(
        slide,
        "Pending production extensions and matched time-step-study branches are excluded; each slide uses the longest completed local history.",
        7.10,
        6.08,
        5.50,
        0.62,
        size=11,
        color=MID,
    )


def format_stat(mean_value: str, std_value: str, digits: int) -> str:
    return f"{float(mean_value):.{digits}f} ± {float(std_value):.{digits}f}"


def add_force_slide(prs: Presentation, aoa: int, row: dict[str, str], slide_number: int) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, LIGHT)
    image_path = FORCE_DIR / f"tc1_hrles_aoa{aoa}_CL_CD_CMy_vs_physical_step.png"
    add_picture_contain(slide, image_path, 0.18, 0.20, 8.83, 7.08)

    add_rect(slide, 9.18, 0.20, 3.93, 7.08, NAVY, None, radius=True)
    add_text(slide, "FORCE HISTORY", 9.48, 0.50, 3.20, 0.26, size=10, color=CYAN, bold=True)
    add_text(slide, f"AoA {aoa}°", 9.45, 0.84, 3.24, 0.48, size=27, color=WHITE, bold=True)
    add_text(
        slide,
        f"{int(row['total_physical_steps']):,} steps  |  {float(row['total_CT']):.2f} CT",
        9.46,
        1.38,
        3.24,
        0.30,
        size=12,
        color="C8DCE8",
    )
    add_text(slide, "FINAL 3 CT", 9.47, 2.02, 3.20, 0.24, size=10, color=GOLD, bold=True)

    stats = (
        ("CL", format_stat(row["CL_final3CT_mean"], row["CL_final3CT_std"], 4), BLUE),
        ("CD", format_stat(row["CD_final3CT_mean"], row["CD_final3CT_std"], 4), ORANGE),
        (
            "CMy",
            format_stat(row["CMy_corrected_final3CT_mean"], row["CMy_corrected_final3CT_std"], 4),
            TEAL,
        ),
    )
    y = 2.38
    for label, value, color in stats:
        add_rect(slide, 9.46, y, 0.09, 0.69, color)
        add_text(slide, label, 9.70, y + 0.02, 0.56, 0.24, size=11, color="C8DCE8", bold=True)
        add_text(slide, value, 9.70, y + 0.27, 2.93, 0.33, size=16, color=WHITE, bold=True)
        y += 0.88

    boundaries = row["continuation_boundaries"].replace(";", ", ") or "none"
    add_text(slide, "STITCHING", 9.47, 5.23, 3.18, 0.23, size=10, color=CYAN, bold=True)
    add_text(
        slide,
        f"{row['segment_count']} completed segment(s)\nBoundary step(s): {boundaries}",
        9.47,
        5.54,
        3.16,
        0.70,
        size=12,
        color=WHITE,
    )
    add_text(
        slide,
        "Thin = instantaneous\nThick = trailing 0.5 CT mean",
        9.47,
        6.40,
        3.16,
        0.48,
        size=10,
        color="C8DCE8",
    )
    add_slide_number(slide, slide_number, "C8DCE8")


def add_residual_guide_slide(
    prs: Presentation,
    residual_rows: dict[int, dict[str, str]],
    slide_number: int,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, LIGHT)
    add_section_header(
        slide,
        "Residual histories",
        "How to read the nonlinear-solver endpoint histories",
        "Residual exports are stitched by physical step and validated against exact expected ranges.",
        slide_number,
    )

    add_paragraphs(
        slide,
        [
            ("UPPER PANEL", 11, BLUE, True),
            ("Final exported nonlinear residual", 20, NAVY, True),
            (
                "Each physical step restarts the nonlinear solve. The upper panel tracks the final exported checkpoint for continuity, momentum, energy, and nuHat.",
                12,
                MID,
                False,
            ),
        ],
        0.62,
        2.02,
        5.78,
        1.82,
        fill=WHITE,
        line="C5D3DD",
    )
    add_paragraphs(
        slide,
        [
            ("LOWER PANEL", 11, TEAL, True),
            ("Checkpoint residual reduction", 20, NAVY, True),
            (
                "The lower panel reports log10(R0/Rf), comparing the initial and final exported checkpoints for each physical step.",
                12,
                MID,
                False,
            ),
        ],
        0.62,
        4.08,
        5.78,
        1.66,
        fill=WHITE,
        line="C5D3DD",
    )

    add_paragraphs(
        slide,
        [
            ("SCOPE AND LIMITATION", 11, GOLD, True),
            ("Sparse checkpoints, not every inner iteration", 20, NAVY, True),
            (
                "These histories support endpoint-convergence assessment. They do not reconstruct a complete inner pseudo-iteration trace, and they are distinct from force-coefficient reporting criteria.",
                12,
                MID,
                False,
            ),
        ],
        6.78,
        2.02,
        5.82,
        2.08,
        fill=WHITE,
        line="C5D3DD",
    )

    starts_at_zero = sum(row["starts_at_zero"].lower() == "true" for row in residual_rows.values())
    continuous = sum(row["continuous_coverage"].lower() == "true" for row in residual_rows.values())
    add_metric_block(slide, 6.78, 4.45, 1.76, "Starts at zero", f"{starts_at_zero} / 6")
    add_metric_block(slide, 8.76, 4.45, 1.76, "Continuous", f"{continuous} / 6")
    add_metric_block(slide, 10.74, 4.45, 1.86, "Missing ranges", "none")
    add_text(
        slide,
        "The force and residual slides use the same completed production case chains. Dotted lines mark continuation boundaries; gray and gold shading retain the same time-window convention.",
        6.78,
        5.70,
        5.82,
        0.78,
        size=11,
        color=MID,
    )


def add_residual_slide(prs: Presentation, aoa: int, row: dict[str, str], slide_number: int) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, LIGHT)
    image_path = RESIDUAL_DIR / f"tc1_hrles_aoa{aoa}_nonlinear_residuals_vs_physical_step.png"
    add_picture_contain(slide, image_path, 0.16, 0.38, 9.72, 6.74)

    add_rect(slide, 10.02, 0.38, 3.08, 6.74, NAVY, None, radius=True)
    add_text(slide, "RESIDUAL HISTORY", 10.28, 0.68, 2.54, 0.26, size=10, color=CYAN, bold=True)
    add_text(slide, f"AoA {aoa}°", 10.26, 1.02, 2.56, 0.48, size=25, color=WHITE, bold=True)
    add_text(
        slide, "PHYSICAL-STEP COVERAGE", 10.27, 1.80, 2.54, 0.23, size=9, color=GOLD, bold=True
    )
    add_text(
        slide,
        f"{int(row['observed_first_step']):,}–{int(row['observed_last_step']):,}",
        10.27,
        2.12,
        2.54,
        0.38,
        size=20,
        color=WHITE,
        bold=True,
    )
    total_ct = int(row["observed_physical_steps"]) / 400.0
    add_text(slide, f"{total_ct:.2f} CT", 10.27, 2.52, 2.54, 0.30, size=12, color="C8DCE8")

    add_rect(slide, 10.27, 3.05, 2.52, 0.72, "103B61", "2E5877", radius=True)
    add_text(
        slide, "COMPLETE FROM STEP 0", 10.43, 3.17, 2.20, 0.22, size=9, color="C8DCE8", bold=True
    )
    add_text(slide, "PASS", 10.43, 3.42, 2.20, 0.22, size=12, color="73D6A4", bold=True)

    boundaries = row["continuation_boundaries"].replace(";", ", ") or "none"
    add_text(slide, "CONTINUATION", 10.27, 4.14, 2.54, 0.23, size=9, color=CYAN, bold=True)
    add_text(
        slide, f"Boundary step(s)\n{boundaries}", 10.27, 4.45, 2.54, 0.58, size=12, color=WHITE
    )
    add_text(slide, "PANELS", 10.27, 5.30, 2.54, 0.23, size=9, color=CYAN, bold=True)
    add_text(
        slide,
        "Upper: final checkpoint\nLower: log10(R0/Rf)",
        10.27,
        5.60,
        2.54,
        0.58,
        size=11,
        color=WHITE,
    )
    add_text(
        slide,
        "Sparse exported checkpoints; not every inner pseudo-iteration.",
        10.27,
        6.38,
        2.54,
        0.46,
        size=9,
        color="C8DCE8",
    )
    add_slide_number(slide, slide_number, "C8DCE8")


def add_summary_slide(
    prs: Presentation,
    force_rows: dict[int, dict[str, str]],
    residual_rows: dict[int, dict[str, str]],
    slide_number: int,
) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, LIGHT)
    add_section_header(
        slide,
        "Coverage and provenance",
        "Matched force and residual coverage",
        "Every plotted residual chain starts at physical step 0 and is continuous through the longest completed production segment.",
        slide_number,
    )

    rows = len(AOAS) + 1
    cols = 6
    table_shape = slide.shapes.add_table(
        rows, cols, Inches(0.58), Inches(2.00), Inches(12.18), Inches(3.38)
    )
    table = table_shape.table
    widths = (0.85, 1.72, 1.35, 2.35, 2.10, 3.81)
    for index, width in enumerate(widths):
        table.columns[index].width = Inches(width)
    headers = ("AoA", "Steps", "CT", "Segments", "Residual coverage", "Continuation boundaries")
    for column, header in enumerate(headers):
        cell = table.cell(0, column)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(NAVY)
        for paragraph in cell.text_frame.paragraphs:
            paragraph.alignment = PP_ALIGN.CENTER
            for run in paragraph.runs:
                run.font.name = FONT
                run.font.size = Pt(10)
                run.font.bold = True
                run.font.color.rgb = rgb(WHITE)

    for row_index, aoa in enumerate(AOAS, start=1):
        force = force_rows[aoa]
        residual = residual_rows[aoa]
        values = (
            f"{aoa}°",
            f"{int(force['total_physical_steps']):,}",
            f"{float(force['total_CT']):.2f}",
            force["segment_count"],
            "step 0; continuous",
            force["continuation_boundaries"].replace(";", ", ") or "none",
        )
        for column, value in enumerate(values):
            cell = table.cell(row_index, column)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(WHITE if row_index % 2 else PALE_BLUE)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.05)
            cell.margin_bottom = Inches(0.05)
            for paragraph in cell.text_frame.paragraphs:
                paragraph.alignment = PP_ALIGN.CENTER
                for run in paragraph.runs:
                    run.font.name = FONT
                    run.font.size = Pt(10)
                    run.font.color.rgb = rgb(GREEN if column == 4 else INK)
                    run.font.bold = column in (0, 4)
        assert residual["starts_at_zero"].lower() == "true"
        assert residual["continuous_coverage"].lower() == "true"

    add_paragraphs(
        slide,
        [
            ("KEY VALIDATION", 10, BLUE, True),
            (
                "6/6 histories start at step 0; 6/6 are continuous with no missing ranges.",
                15,
                NAVY,
                True,
            ),
            (
                "Force statistics use the final 3 CT. Residual plots use exported endpoint checkpoints and checkpoint reduction. Pending extensions and matched time-step branches remain excluded.",
                11,
                MID,
                False,
            ),
        ],
        0.58,
        5.70,
        12.18,
        1.03,
        fill=WHITE,
        line="C5D3DD",
        margin=0.14,
    )
    add_text(
        slide,
        "Sources: outputs/hrles_force_histories_best_available/selection.csv and outputs/hrles_residual_histories_best_available/coverage.csv",
        0.62,
        6.92,
        11.6,
        0.22,
        size=8,
        color=MID,
    )


def validate_presentation(path: Path) -> list[str]:
    presentation = Presentation(path)
    expected_slides = 16
    if len(presentation.slides) != expected_slides:
        raise RuntimeError(f"Expected {expected_slides} slides, found {len(presentation.slides)}")
    picture_count = sum(
        1
        for slide in presentation.slides
        for shape in slide.shapes
        if shape.shape_type == 13  # MSO_SHAPE_TYPE.PICTURE
    )
    if picture_count != 12:
        raise RuntimeError(f"Expected 12 plot pictures, found {picture_count}")
    out_of_bounds: list[str] = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        for shape in slide.shapes:
            if shape.left < 0 or shape.top < 0:
                out_of_bounds.append(f"slide {slide_number}: negative shape position")
            if shape.left + shape.width > presentation.slide_width + 1000:
                out_of_bounds.append(f"slide {slide_number}: shape extends past right edge")
            if shape.top + shape.height > presentation.slide_height + 1000:
                out_of_bounds.append(f"slide {slide_number}: shape extends past bottom edge")
    if out_of_bounds:
        raise RuntimeError("; ".join(out_of_bounds))
    return [
        f"slides={len(presentation.slides)}",
        f"plot_pictures={picture_count}",
        "shape_bounds=PASS",
    ]


def write_validation_summary(output_path: Path, checks: list[str]) -> None:
    summary = output_path.with_name("validation_summary.txt")
    lines = [
        "CRM-HLS HRLES force/residual presentation validation",
        f"presentation: {output_path}",
        *checks,
        "",
        "Slide order:",
        "01 title",
        "02 force-history interpretation",
        "03-08 force histories: AoA 10, 15, 20, 25, 30, 35",
        "09 residual-history interpretation",
        "10-15 residual histories: AoA 10, 15, 20, 25, 30, 35",
        "16 coverage and provenance",
        "",
        "All source figures and CSVs remain unchanged.",
    ]
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    output_path = args.output.resolve()
    if output_path.exists() and not args.overwrite:
        raise FileExistsError(f"Output exists; pass --overwrite: {output_path}")

    force_rows = read_index(FORCE_DIR / "selection.csv")
    residual_rows = read_index(RESIDUAL_DIR / "coverage.csv")
    if set(force_rows) != set(AOAS) or set(residual_rows) != set(AOAS):
        raise RuntimeError(
            "Force/residual indexes do not contain exactly AoA 10, 15, 20, 25, 30, and 35"
        )
    for aoa in AOAS:
        force_image = FORCE_DIR / f"tc1_hrles_aoa{aoa}_CL_CD_CMy_vs_physical_step.png"
        residual_image = (
            RESIDUAL_DIR / f"tc1_hrles_aoa{aoa}_nonlinear_residuals_vs_physical_step.png"
        )
        if not force_image.is_file() or not residual_image.is_file():
            raise FileNotFoundError(f"Missing source plot for AoA {aoa}")

    presentation = Presentation()
    presentation.slide_width = Inches(SLIDE_WIDTH)
    presentation.slide_height = Inches(SLIDE_HEIGHT)
    presentation.core_properties.title = "CRM-HLS HRLES/DDES Force and Residual Histories"
    presentation.core_properties.subject = "HLPW6 Test Case 1 time-accurate history review"
    presentation.core_properties.author = "FlexCompute Flow360"
    presentation.core_properties.keywords = (
        "HLPW6, CRM-HLS, HRLES, DDES, force history, residual history"
    )

    add_title_slide(presentation)
    add_force_guide_slide(presentation, force_rows, 2)
    slide_number = 3
    for aoa in AOAS:
        add_force_slide(presentation, aoa, force_rows[aoa], slide_number)
        slide_number += 1
    add_residual_guide_slide(presentation, residual_rows, slide_number)
    slide_number += 1
    for aoa in AOAS:
        add_residual_slide(presentation, aoa, residual_rows[aoa], slide_number)
        slide_number += 1
    add_summary_slide(presentation, force_rows, residual_rows, slide_number)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(output_path)
    checks = validate_presentation(output_path)
    write_validation_summary(output_path, checks)
    print(f"Presentation: {output_path}")
    print(f"Validation: {output_path.with_name('validation_summary.txt')}")
    for check in checks:
        print(check)


if __name__ == "__main__":
    main()
