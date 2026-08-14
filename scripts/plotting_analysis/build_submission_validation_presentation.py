#!/usr/bin/env python3
"""Build and validate the HLPW6 TC1 RANS submission-validation deck."""

from __future__ import annotations

import csv
import hashlib
import math
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import zipfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = SCRIPT_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR, REPO_ROOT  # noqa: E402


VALIDATION_ROOT = OUTPUTS_DIR / "submission_validation"
PRESENTATION_DIR = VALIDATION_ROOT / "presentation"
ASSETS_DIR = PRESENTATION_DIR / "assets"
RENDER_DIR = PRESENTATION_DIR / "rendered_slides"

PPTX_PATH = PRESENTATION_DIR / "HLPW6_TC1_RANS_submission_validation.pptx"
PDF_PATH = PRESENTATION_DIR / "HLPW6_TC1_RANS_submission_validation.pdf"
ZIP_PATH = PRESENTATION_DIR / "HLPW6_TC1_RANS_submission_validation_assets.zip"
NOTES_PATH = PRESENTATION_DIR / "HLPW6_TC1_RANS_submission_validation_speaker_notes.md"
MONTAGE_PATH = PRESENTATION_DIR / "HLPW6_TC1_RANS_submission_validation_slide_montage.png"
MANIFEST_PATH = PRESENTATION_DIR / "presentation_asset_manifest.csv"
OUTLINE_PATH = PRESENTATION_DIR / "presentation_outline.md"
VALIDATION_PATH = PRESENTATION_DIR / "build_validation.md"

SELECTION_LOCK = "data/processed/final_submission_case_selection.csv"
PUBLIC_COMMIT = "566d364dc6d59091125c83ab20c58ded6f0c3a5b"
READINESS = "READY WITH DOCUMENTED CAVEATS"
EXPECTED_SLIDE_COUNT = 20
EXPECTED_PICTURE_COUNT = 16

SLIDE_W = 13.333333
SLIDE_H = 7.5
FONT = "Arial"

NAVY = "0B2A4A"
BLUE = "1676B7"
PALE_BLUE = "EAF2F8"
VERY_PALE_BLUE = "F5F9FC"
GREEN = "2E7D32"
PALE_GREEN = "EAF5EC"
GOLD = "C48A10"
PALE_GOLD = "FFF4D4"
RED = "B63A3A"
TEXT = "17212B"
MUTED = "536273"
LIGHT_LINE = "D8E1E8"
WHITE = "FFFFFF"


@dataclass(frozen=True)
class AssetSpec:
    slide_number: str
    slide_title: str
    asset_role: str
    source_path: str
    category: str
    source_manifest: str
    cmy_correction_applied: str
    audit_status: str
    notes: str

    @property
    def source(self) -> Path:
        return REPO_ROOT / self.source_path

    @property
    def copied(self) -> Path:
        return ASSETS_DIR / self.category / self.source.name

    @property
    def copied_relative(self) -> str:
        return str(self.copied.relative_to(REPO_ROOT))


SLIDE_TITLES = [
    "HLPW6 Test Case 1 RANS Submission Validation",
    "Validation scope",
    "One authoritative case selection",
    "Lift versus AoA: Pointwise F1/F2 and RANS references",
    "Drag versus AoA: Pointwise F1/F2 and RANS references",
    "Corrected pitching moment versus AoA",
    "Lift grid convergence across all AoA",
    "Drag grid convergence across all AoA",
    "Corrected CMy grid convergence across all AoA",
    "HLPW iterative convergence criteria",
    "Complete iterative history: AoA 10",
    "Complete iterative history: AoA 15",
    "Complete iterative history: AoA 20",
    "Complete iterative history: AoA 25",
    "Complete iterative history: AoA 30",
    "Complete iterative history: AoA 35",
    "Nominal F2_D pressure distributions: top and bottom",
    "Nominal F2_D scalar Cf distributions: top and bottom",
    "Submission package consistency",
    "Submission-validation conclusions",
]


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def rel(path: Path) -> str:
    return str(path.relative_to(REPO_ROOT))


def asset_specs() -> list[AssetSpec]:
    specs: list[AssetSpec] = []

    force_dir = "outputs/submission_validation/01_force_sweeps"
    force_manifest = f"{force_dir}/force_sweep_curve_manifest.csv"
    force_plots = [
        (
            4,
            "CL_vs_AoA_Pointwise_F1_F2_with_RANS_references",
            "No interpolation; exact lock-selected values.",
        ),
        (
            5,
            "CD_vs_AoA_Pointwise_F1_F2_with_RANS_references",
            "No interpolation; exact lock-selected values.",
        ),
        (
            6,
            "CMy_vs_AoA_Pointwise_F1_F2_with_RANS_references_corrected",
            "Flow360 CMy corrected once to the 30-inch MAC.",
        ),
    ]
    for slide_number, stem, notes in force_plots:
        for suffix in (".png", ".pdf"):
            specs.append(
                AssetSpec(
                    str(slide_number),
                    SLIDE_TITLES[slide_number - 1],
                    "plot_image" if suffix == ".png" else "plot_pdf",
                    f"{force_dir}/{stem}{suffix}",
                    "force_sweeps",
                    force_manifest,
                    "Yes" if "CMy" in stem else "No",
                    "PASS",
                    notes,
                )
            )
    specs.append(
        AssetSpec(
            "4-6",
            "Force-sweep provenance",
            "source_manifest",
            force_manifest,
            "force_sweeps",
            force_manifest,
            "Yes where CMy appears",
            "PASS",
            "Exact case, ID, source path, value, and public-data provenance for every plotted point.",
        )
    )

    grid_dir = "outputs/submission_validation/02_grid_convergence"
    grid_manifest = f"{grid_dir}/grid_convergence_curve_manifest.csv"
    grid_plots = [
        (
            7,
            "CL_grid_convergence_Pointwise_F1_F2_all_AoA",
            "Finer grids are left; AoA 35 is post-stall.",
        ),
        (
            8,
            "CD_grid_convergence_Pointwise_F1_F2_all_AoA",
            "Finer grids are left; AoA 35 is post-stall.",
        ),
        (
            9,
            "CMy_grid_convergence_Pointwise_F1_F2_all_AoA_corrected",
            "Flow360 CMy corrected once to the 30-inch MAC.",
        ),
    ]
    for slide_number, stem, notes in grid_plots:
        for suffix in (".png", ".pdf"):
            specs.append(
                AssetSpec(
                    str(slide_number),
                    SLIDE_TITLES[slide_number - 1],
                    "plot_image" if suffix == ".png" else "plot_pdf",
                    f"{grid_dir}/{stem}{suffix}",
                    "grid_convergence",
                    grid_manifest,
                    "Yes" if "CMy" in stem else "No",
                    "PASS",
                    notes,
                )
            )
    for filename, role, notes in [
        (
            "grid_convergence_curve_manifest.csv",
            "source_manifest",
            "Exact plotted grid points and provenance.",
        ),
        (
            "pointwise_grid_convergence_metrics.csv",
            "metrics_table",
            "Computed Pointwise F1/F2 grid metrics.",
        ),
        (
            "pointwise_grid_convergence_summary.md",
            "summary_report",
            "Validated interpretation and AoA 35 caveat.",
        ),
    ]:
        specs.append(
            AssetSpec(
                "7-9",
                "Grid-convergence provenance",
                role,
                f"{grid_dir}/{filename}",
                "grid_convergence",
                grid_manifest,
                "Yes where CMy appears",
                "PASS",
                notes,
            )
        )

    iterative_dir = "outputs/submission_validation/03_iterative_convergence"
    iterative_manifest = f"{iterative_dir}/stitching_source_manifest.csv"
    for aoa, slide_number in [(10, 11), (15, 12), (20, 13), (25, 14), (30, 15), (35, 16)]:
        stem = f"iterative_convergence_F1D_F2D_AoA{aoa}"
        notes = "Full cumulative force/residual history; residuals are monitored, not ICC gates."
        if aoa == 35:
            notes += " Post-stall and branch-sensitive."
        for suffix in (".png", ".pdf"):
            specs.append(
                AssetSpec(
                    str(slide_number),
                    SLIDE_TITLES[slide_number - 1],
                    "plot_image" if suffix == ".png" else "plot_pdf",
                    f"{iterative_dir}/{stem}{suffix}",
                    "iterative_convergence",
                    iterative_manifest,
                    "Yes",
                    "PASS",
                    notes,
                )
            )
    specs.append(
        AssetSpec(
            "11-16",
            "Iterative-convergence provenance",
            "source_manifest",
            iterative_manifest,
            "iterative_convergence",
            iterative_manifest,
            "Yes",
            "PASS",
            "Continuation ordering, case IDs, cumulative offsets, and source files.",
        )
    )

    icc_dir = "outputs/submission_validation/04_icc_audit"
    for filename, role, status, notes in [
        (
            "icc_summary.md",
            "summary_report",
            "PASS_WITH_CAVEAT",
            "ICC is provisional because the workshop gives no executable near-zero slope threshold.",
        ),
        ("icc_case_summary.csv", "status_table", "PASS", "12/12 cases covered."),
        (
            "icc_coefficient_status.csv",
            "status_table",
            "PASS",
            "36/36 coefficient analyses covered.",
        ),
        (
            "icc_window_metrics.csv",
            "metrics_table",
            "PASS",
            "W20/W10/W5 mean, slope, and standard-deviation arithmetic.",
        ),
        (
            "cmy_icc_scale_invariance.csv",
            "validation_table",
            "PASS",
            "CMy ICC decisions are invariant to the constant 2.4 correction.",
        ),
    ]:
        specs.append(
            AssetSpec(
                "10",
                SLIDE_TITLES[9],
                role,
                f"{icc_dir}/{filename}",
                "icc",
                f"{icc_dir}/icc_summary.md",
                "Yes where CMy appears",
                status,
                notes,
            )
        )

    flowviz_dir = "outputs/submission_validation/05_flowviz"
    flowviz_manifest = f"{flowviz_dir}/flowviz_source_manifest.csv"
    for slide_number, filename, notes in [
        (
            17,
            "F2_D_Cp_all_AoA_contact_sheet.png",
            "Top view with robust AoA/view-specific Cp limits recorded in each colorbar and manifest.",
        ),
        (
            17,
            "F2_D_Cp_bottom_all_AoA_contact_sheet.png",
            "Bottom view with robust AoA/view-specific Cp limits recorded in each colorbar and manifest.",
        ),
        (
            18,
            "F2_D_Cf_all_AoA_contact_sheet.png",
            "Top scalar-Cf view with common range [0, 0.008] across AoA 10-35.",
        ),
        (
            18,
            "F2_D_Cf_bottom_all_AoA_contact_sheet.png",
            "Bottom scalar-Cf view with common range [0, 0.008] across AoA 10-35.",
        ),
    ]:
        specs.append(
            AssetSpec(
                str(slide_number),
                SLIDE_TITLES[slide_number - 1],
                "plot_image",
                f"{flowviz_dir}/{filename}",
                "flowviz",
                flowviz_manifest,
                "No",
                "PASS_WITH_CAVEAT",
                notes + " Completed-ancestor surface fallback is documented in the manifest.",
            )
        )
    specs.append(
        AssetSpec(
            "17-18",
            "FlowViz provenance",
            "source_manifest",
            flowviz_manifest,
            "flowviz",
            flowviz_manifest,
            "No",
            "PASS_WITH_CAVEAT",
            "Exact surface archives, arrays, top/bottom cameras, ranges, selected force cases, and fallback reasons.",
        )
    )

    lock_sources = [
        (
            "final_submission_case_selection.csv",
            "selection_lock",
            "PASS",
            "120 rows; 48 primary Pointwise rows; four documented fallbacks; zero ambiguities.",
        ),
        (
            "final_submission_case_selection_metadata.json",
            "selection_metadata",
            "PASS",
            "Selection version and repository commits.",
        ),
    ]
    for filename, role, status, notes in lock_sources:
        specs.append(
            AssetSpec(
                "3;19;20",
                "Authoritative selection and package consistency",
                role,
                f"outputs/submission_validation/{filename}",
                "submission",
                "data/processed/final_submission_case_selection_metadata.json",
                "Yes where CMy appears",
                status,
                notes,
            )
        )

    submission_dir = "outputs/submission_validation/06_submission_files"
    dat_dir = f"{submission_dir}/relocked_staging/004_FlexCompute_Flow360/004_TC1_R_01"
    for filename in (
        "FM.dat",
        "gridconvergence_FM.dat",
        "nominalgrid_iterative.dat",
        "nominalgrid_cpcf.dat",
    ):
        specs.append(
            AssetSpec(
                "19",
                SLIDE_TITLES[18],
                "final_submission_file",
                f"{dat_dir}/{filename}",
                "submission",
                f"{submission_dir}/relocked_submission_manifest_sha256.txt",
                "Yes where CMy appears",
                "PASS",
                "Byte-identical to active and clean-package copies.",
            )
        )
    for filename, role, notes in [
        (
            "relocked_submission_manifest_sha256.txt",
            "checksum_manifest",
            "SHA-256 checksums for the four relocked files.",
        ),
        (
            "relocked_submission_row_manifest.csv",
            "reconciliation_manifest",
            "252 export rows with exact source selection.",
        ),
        (
            "relocked_submission_before_after.csv",
            "reconciliation_table",
            "252/252 reconciliation rows PASS.",
        ),
    ]:
        specs.append(
            AssetSpec(
                "19",
                SLIDE_TITLES[18],
                role,
                f"{submission_dir}/{filename}",
                "submission",
                f"{submission_dir}/relocked_submission_manifest_sha256.txt",
                "Yes where CMy appears",
                "PASS",
                notes,
            )
        )

    report_sources = [
        (
            "outputs/submission_validation/completeness_audit/audit_summary.md",
            "final_audit",
            "PASS_WITH_CAVEAT",
            "Overall readiness and documented caveats.",
        ),
        (
            "outputs/submission_validation/completeness_audit/requirements_matrix.csv",
            "requirements_matrix",
            "PASS_WITH_CAVEAT",
            "Product-level PASS/PASS_WITH_CAVEAT status used for asset selection.",
        ),
        (
            "outputs/submission_validation/completeness_audit/cmy_consistency_audit.csv",
            "validation_table",
            "PASS",
            "One-time factor-2.4 correction and no double scaling.",
        ),
        (
            "outputs/submission_validation/relock/relock_and_regeneration_summary.md",
            "relock_report",
            "PASS_WITH_CAVEAT",
            "Re-lock, regeneration, package reconciliation, and caveats.",
        ),
        (
            "outputs/submission_validation/relock/package_consistency_summary.md",
            "package_report",
            "PASS",
            "Active, clean, and relocked-staging consistency.",
        ),
        (
            "outputs/submission_validation/relock/active_clean_staging_selection_diff.csv",
            "reconciliation_table",
            "PASS",
            "Active/clean/staging selection comparison.",
        ),
    ]
    for source_path, role, status, notes in report_sources:
        specs.append(
            AssetSpec(
                "3;19;20",
                "Validation and readiness evidence",
                role,
                source_path,
                "reports",
                "outputs/submission_validation/completeness_audit/requirements_matrix.csv",
                "Yes where CMy appears",
                status,
                notes,
            )
        )
    return specs


def prepare_assets(specs: list[AssetSpec]) -> None:
    for category in (
        "force_sweeps",
        "grid_convergence",
        "iterative_convergence",
        "icc",
        "flowviz",
        "submission",
        "reports",
    ):
        (ASSETS_DIR / category).mkdir(parents=True, exist_ok=True)

    seen_destinations: dict[Path, Path] = {}
    for spec in specs:
        if not spec.source.is_file():
            raise FileNotFoundError(f"Missing required presentation asset: {spec.source}")
        prior = seen_destinations.get(spec.copied)
        if prior is not None and prior != spec.source:
            raise RuntimeError(
                f"Asset destination collision: {prior} and {spec.source} -> {spec.copied}"
            )
        shutil.copy2(spec.source, spec.copied)
        seen_destinations[spec.copied] = spec.source


def write_asset_manifest(specs: list[AssetSpec]) -> None:
    columns = [
        "slide_number",
        "slide_title",
        "asset_role",
        "source_path",
        "copied_asset_path",
        "source_manifest",
        "selection_lock",
        "public_repo_commit",
        "CMy_correction_applied",
        "audit_status",
        "notes",
    ]
    with MANIFEST_PATH.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for spec in specs:
            writer.writerow(
                {
                    "slide_number": spec.slide_number,
                    "slide_title": spec.slide_title,
                    "asset_role": spec.asset_role,
                    "source_path": spec.source_path,
                    "copied_asset_path": spec.copied_relative,
                    "source_manifest": spec.source_manifest,
                    "selection_lock": SELECTION_LOCK,
                    "public_repo_commit": (
                        PUBLIC_COMMIT
                        if spec.category in {"force_sweeps", "grid_convergence", "reports"}
                        else ""
                    ),
                    "CMy_correction_applied": spec.cmy_correction_applied,
                    "audit_status": spec.audit_status,
                    "notes": spec.notes,
                }
            )


def set_slide_background(slide, color: str = WHITE) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(color)


def add_text(
    slide,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: float = 20,
    color: str = TEXT,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    name: str = "TEXT",
    margin: float = 0.04,
    font: str = FONT,
) -> object:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.name = name
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.vertical_anchor = valign
    frame.margin_left = Inches(margin)
    frame.margin_right = Inches(margin)
    frame.margin_top = Inches(margin)
    frame.margin_bottom = Inches(margin)
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.alignment = align
    paragraph.space_after = Pt(0)
    paragraph.space_before = Pt(0)
    paragraph.font.name = font
    paragraph.font.size = Pt(size)
    paragraph.font.bold = bold
    paragraph.font.color.rgb = rgb(color)
    return box


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str = WHITE,
    line: str = LIGHT_LINE,
    line_width: float = 1.0,
    name: str = "PANEL",
) -> object:
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.name = name
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    shape.line.color.rgb = rgb(line)
    shape.line.width = Pt(line_width)
    return shape


def add_header(slide, title: str, slide_number: int, section: str) -> None:
    add_rect(slide, 0, 0, SLIDE_W, 0.07, fill=NAVY, line=NAVY, name="TOP_ACCENT")
    add_text(
        slide,
        section.upper(),
        0.48,
        0.17,
        2.7,
        0.25,
        size=10,
        color=BLUE,
        bold=True,
        name="SECTION_LABEL",
    )
    add_text(
        slide, title, 0.48, 0.38, 12.25, 0.44, size=30, color=NAVY, bold=True, name="SLIDE_TITLE"
    )
    add_rect(slide, 0.48, 7.18, 12.35, 0.012, fill=LIGHT_LINE, line=LIGHT_LINE, name="FOOTER_RULE")
    add_text(
        slide,
        "FlexCompute Flow360 | HLPW6 TC1 RANS | lock: relock-2026-08-10",
        0.48,
        7.22,
        8.7,
        0.18,
        size=8.5,
        color=MUTED,
        name="FOOTER_PROVENANCE",
    )
    add_text(
        slide,
        f"{slide_number:02d}",
        12.25,
        7.2,
        0.55,
        0.2,
        size=9,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
        name="SLIDE_NUMBER",
    )


def add_picture_contain(
    slide,
    image_path: Path,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    name: str | None = None,
) -> object:
    with Image.open(image_path) as image:
        image_w, image_h = image.size
    image_ratio = image_w / image_h
    box_ratio = w / h
    if image_ratio >= box_ratio:
        draw_w = w
        draw_h = w / image_ratio
        draw_x = x
        draw_y = y + (h - draw_h) / 2
    else:
        draw_h = h
        draw_w = h * image_ratio
        draw_x = x + (w - draw_w) / 2
        draw_y = y
    picture = slide.shapes.add_picture(
        str(image_path),
        Inches(draw_x),
        Inches(draw_y),
        width=Inches(draw_w),
        height=Inches(draw_h),
    )
    picture.name = name or f"PLOT::{image_path.name}"
    return picture


def add_status_chip(
    slide, text: str, x: float, y: float, w: float = 1.55, *, caveat: bool = False
) -> None:
    fill = PALE_GOLD if caveat else PALE_GREEN
    color = GOLD if caveat else GREEN
    add_rect(slide, x, y, w, 0.34, fill=fill, line=fill, name="STATUS_CHIP_BG")
    add_text(
        slide,
        text,
        x + 0.05,
        y + 0.045,
        w - 0.1,
        0.22,
        size=10,
        color=color,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="STATUS_CHIP",
    )


def add_takeaway_panel(
    slide,
    text: str,
    *,
    note: str | None = None,
    caveat: bool = False,
    text_size: float = 20,
    note_size: float = 15,
    note_height: float = 0.68,
) -> None:
    fill = PALE_GOLD if caveat else PALE_BLUE
    line = GOLD if caveat else BLUE
    add_rect(
        slide, 10.55, 1.25, 2.35, 4.75, fill=fill, line=line, line_width=1.2, name="TAKEAWAY_PANEL"
    )
    add_text(
        slide,
        "TAKEAWAY",
        10.78,
        1.52,
        1.9,
        0.25,
        size=11,
        color=line,
        bold=True,
        name="TAKEAWAY_LABEL",
    )
    note_rule_y = 5.05 - max(0.0, note_height - 0.68)
    takeaway_height = max(1.5, note_rule_y - 2.27) if note else 3.15
    add_text(
        slide,
        text,
        10.78,
        1.95,
        1.9,
        takeaway_height,
        size=text_size,
        color=NAVY,
        bold=True,
        name="TAKEAWAY_TEXT",
    )
    if note:
        add_rect(slide, 10.78, note_rule_y, 1.9, 0.012, fill=line, line=line, name="NOTE_RULE")
        add_text(
            slide,
            note,
            10.78,
            note_rule_y + 0.13,
            1.9,
            note_height,
            size=note_size,
            color=MUTED,
            name="NOTE_TEXT",
        )


def plot_asset(category: str, filename: str) -> Path:
    path = ASSETS_DIR / category / filename
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def build_presentation() -> None:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # Slide 1
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_rect(slide, 0, 0, 0.22, SLIDE_H, fill=NAVY, line=NAVY, name="TITLE_ACCENT")
    add_text(
        slide,
        "SUBMISSION VALIDATION | FINAL LOCKED PACKAGE",
        0.78,
        0.72,
        7.1,
        0.28,
        size=14,
        color=BLUE,
        bold=True,
        name="TITLE_EYEBROW",
    )
    add_text(
        slide,
        SLIDE_TITLES[0],
        0.76,
        1.28,
        11.3,
        1.22,
        size=34,
        color=NAVY,
        bold=True,
        name="SLIDE_TITLE",
    )
    add_text(
        slide,
        "Pointwise force sweeps, grid convergence, ICC, and surface-flow evidence",
        0.78,
        2.72,
        10.8,
        0.65,
        size=22,
        color=MUTED,
        name="TITLE_SUBTITLE",
    )
    labels = ["FORCES", "GRID", "ICC", "FLOWVIZ", "PACKAGE"]
    for index, label in enumerate(labels):
        x = 0.78 + index * 2.35
        add_rect(
            slide,
            x,
            4.62,
            2.05,
            0.08,
            fill=BLUE if index < 4 else GREEN,
            line=BLUE if index < 4 else GREEN,
            name="TITLE_PIPELINE_BAR",
        )
        add_text(
            slide,
            label,
            x,
            4.82,
            2.05,
            0.3,
            size=14,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="TITLE_PIPELINE_LABEL",
        )
    add_text(
        slide,
        "FlexCompute Flow360 | CRM-HLS",
        0.78,
        6.55,
        5.0,
        0.35,
        size=17,
        color=NAVY,
        bold=True,
        name="TITLE_FOOTER",
    )
    add_text(
        slide,
        "READY WITH DOCUMENTED CAVEATS",
        8.35,
        6.5,
        4.15,
        0.45,
        size=16,
        color=GREEN,
        bold=True,
        align=PP_ALIGN.RIGHT,
        name="TITLE_READINESS",
    )
    add_text(
        slide,
        "01",
        12.25,
        7.2,
        0.55,
        0.2,
        size=9,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
        name="SLIDE_NUMBER",
    )

    # Slide 2
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_header(slide, SLIDE_TITLES[1], 2, "Scope")
    scope_items = [
        ("01", "CL / CD / corrected CMy", "Force sweeps versus AoA"),
        ("02", "Pointwise F1 / F2", "Grid convergence at six AoA"),
        ("03", "Full cumulative histories", "Parent + continuation chains"),
        ("04", "Formal HLPW ICC", "W20 / W10 / W5 arithmetic"),
        ("05", "Top + bottom Cp / Cf", "Nominal F2_D surface evidence"),
        ("06", "Consistent final package", "Four reconciled submission files"),
    ]
    for index, (number, heading, detail) in enumerate(scope_items):
        row, col = divmod(index, 3)
        x = 0.48 + col * 4.2
        y = 1.18 + row * 2.03
        add_rect(slide, x, y, 3.85, 1.6, fill=VERY_PALE_BLUE, line=LIGHT_LINE, name="SCOPE_BLOCK")
        add_rect(slide, x, y, 0.55, 1.6, fill=NAVY, line=NAVY, name="SCOPE_NUMBER_BG")
        add_text(
            slide,
            number,
            x + 0.08,
            y + 0.56,
            0.39,
            0.32,
            size=14,
            color=WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="SCOPE_NUMBER",
        )
        add_text(
            slide,
            heading,
            x + 0.78,
            y + 0.3,
            2.78,
            0.56,
            size=20,
            color=NAVY,
            bold=True,
            name="SCOPE_HEADING",
        )
        add_text(
            slide, detail, x + 0.78, y + 0.95, 2.78, 0.34, size=16, color=MUTED, name="SCOPE_DETAIL"
        )
    add_rect(
        slide,
        0.48,
        5.45,
        12.35,
        1.18,
        fill=PALE_BLUE,
        line=BLUE,
        line_width=1.2,
        name="TAKEAWAY_PANEL",
    )
    add_text(
        slide,
        "The package must connect every displayed result to one authoritative case selection.",
        0.88,
        5.78,
        11.55,
        0.5,
        size=23,
        color=NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="TAKEAWAY_TEXT",
    )

    # Slide 3
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_header(slide, SLIDE_TITLES[2], 3, "Data lock")
    metrics = [
        ("120", "selected rows"),
        ("48", "primary Pointwise rows"),
        ("4", "documented fallbacks"),
        ("0", "ambiguous selections"),
    ]
    for index, (value, label) in enumerate(metrics):
        x = 0.48 + index * 3.08
        add_rect(
            slide, x, 1.2, 2.78, 1.35, fill=VERY_PALE_BLUE, line=LIGHT_LINE, name="METRIC_BLOCK"
        )
        add_text(
            slide,
            value,
            x + 0.2,
            1.38,
            2.38,
            0.55,
            size=32,
            color=BLUE if value != "0" else GREEN,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="METRIC_VALUE",
        )
        add_text(
            slide,
            label,
            x + 0.2,
            2.02,
            2.38,
            0.3,
            size=15,
            color=MUTED,
            align=PP_ALIGN.CENTER,
            name="METRIC_LABEL",
        )
    add_rect(
        slide, 0.48, 2.92, 12.35, 2.65, fill=WHITE, line=LIGHT_LINE, name="CMY_CORRECTION_PANEL"
    )
    add_text(
        slide,
        "CMY NORMALIZATION CORRECTION",
        0.78,
        3.17,
        4.3,
        0.3,
        size=13,
        color=BLUE,
        bold=True,
        name="CMY_CORRECTION_LABEL",
    )
    add_text(
        slide,
        "72 in / 30 in",
        0.78,
        3.7,
        3.8,
        0.46,
        size=26,
        color=NAVY,
        bold=True,
        name="CMY_RATIO",
    )
    add_text(
        slide, "= 2.4", 0.78, 4.28, 3.8, 0.58, size=32, color=GREEN, bold=True, name="CMY_FACTOR"
    )
    add_text(
        slide,
        "historical reference length",
        4.75,
        3.42,
        2.6,
        0.3,
        size=15,
        color=MUTED,
        name="CMY_REFERENCE_LABEL",
    )
    add_text(
        slide,
        "72 in",
        4.75,
        3.82,
        2.6,
        0.42,
        size=24,
        color=NAVY,
        bold=True,
        name="CMY_REFERENCE_VALUE",
    )
    add_text(
        slide,
        "HLPW6 mean aerodynamic chord",
        7.48,
        3.42,
        2.85,
        0.3,
        size=15,
        color=MUTED,
        name="CMY_MAC_LABEL",
    )
    add_text(
        slide, "30 in", 7.48, 3.82, 2.6, 0.42, size=24, color=NAVY, bold=True, name="CMY_MAC_VALUE"
    )
    add_text(
        slide,
        "CFD cases rerun",
        10.45,
        3.42,
        1.8,
        0.3,
        size=15,
        color=MUTED,
        name="CMY_RERUN_LABEL",
    )
    add_text(
        slide, "0", 10.45, 3.82, 1.8, 0.42, size=24, color=GREEN, bold=True, name="CMY_RERUN_VALUE"
    )
    add_text(
        slide,
        "Raw histories modified",
        10.45,
        4.42,
        1.8,
        0.3,
        size=15,
        color=MUTED,
        name="CMY_RAW_LABEL",
    )
    add_text(
        slide, "0", 10.45, 4.82, 1.8, 0.42, size=24, color=GREEN, bold=True, name="CMY_RAW_VALUE"
    )
    add_rect(slide, 0.48, 5.83, 12.35, 0.82, fill=PALE_BLUE, line=BLUE, name="TAKEAWAY_PANEL")
    add_text(
        slide,
        "Plots, ICC results, and submission exports now use the same lock.",
        0.82,
        6.08,
        11.65,
        0.33,
        size=22,
        color=NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="TAKEAWAY_TEXT",
    )

    # Slides 4-6: force sweeps
    force_slide_data = [
        (
            4,
            "CL_vs_AoA_Pointwise_F1_F2_with_RANS_references.png",
            "Agreement is strongest through the pre-stall sweep; AoA 35 shows the largest branch and solver spread.",
            None,
        ),
        (
            5,
            "CD_vs_AoA_Pointwise_F1_F2_with_RANS_references.png",
            "Drag separates more clearly between methods as the flow enters the post-stall regime.",
            None,
        ),
        (
            6,
            "CMy_vs_AoA_Pointwise_F1_F2_with_RANS_references_corrected.png",
            "The corrected moment magnitude aligns with the reference normalization while preserving the original trend.",
            "Flow360 CMy uses the HLPW6 30-inch MAC.",
        ),
    ]
    for slide_number, filename, takeaway, note in force_slide_data:
        slide = prs.slides.add_slide(blank)
        set_slide_background(slide)
        add_header(slide, SLIDE_TITLES[slide_number - 1], slide_number, "Force sweeps")
        add_picture_contain(slide, plot_asset("force_sweeps", filename), 0.35, 0.92, 9.95, 6.12)
        add_takeaway_panel(slide, takeaway, note=note, text_size=18 if slide_number == 6 else 20)
        add_status_chip(slide, "VALIDATED", 11.02, 6.27, 1.45)

    # Slides 7-9: grid convergence
    grid_slide_data = [
        (
            7,
            "CL_grid_convergence_Pointwise_F1_F2_all_AoA.png",
            "Pre-stall trends are easier to assess; AoA 35 remains branch-sensitive.",
            "Finer grids are left: N^(-1/3) decreases with refinement.",
        ),
        (
            8,
            "CD_grid_convergence_Pointwise_F1_F2_all_AoA.png",
            "CD is more sensitive than CL to near-wall, wake, and off-body resolution.",
            "Finer grids are left: N^(-1/3) decreases with refinement.",
        ),
        (
            9,
            "CMy_grid_convergence_Pointwise_F1_F2_all_AoA_corrected.png",
            "Moment trends are consistently normalized across the full grid sequence.",
            "Flow360 CMy uses the HLPW6 30-inch MAC.",
        ),
    ]
    for slide_number, filename, takeaway, note in grid_slide_data:
        slide = prs.slides.add_slide(blank)
        set_slide_background(slide)
        add_header(slide, SLIDE_TITLES[slide_number - 1], slide_number, "Grid convergence")
        add_picture_contain(slide, plot_asset("grid_convergence", filename), 0.28, 0.96, 10.1, 6.04)
        add_takeaway_panel(slide, takeaway, note=note, caveat=slide_number == 7)
        add_status_chip(slide, "VALIDATED", 11.02, 6.27, 1.45)

    # Slide 10: ICC method
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_header(slide, SLIDE_TITLES[9], 10, "Iterative convergence")
    add_text(
        slide,
        "All solver iterations are mapped to a normalized [0, 1] interval. CLF = convergence limiting factor.",
        0.5,
        0.98,
        11.8,
        0.32,
        size=16.5,
        color=MUTED,
        name="ICC_METHOD_NOTE",
    )
    windows = [
        ("FINAL 20%", "W20", "baseline interval"),
        ("FINAL 10%", "W10", "late interval"),
        ("FINAL 5%", "W5", "terminal interval"),
    ]
    for index, (heading, short, detail) in enumerate(windows):
        x = 0.55 + index * 4.23
        add_rect(
            slide,
            x,
            1.48,
            3.82,
            2.18,
            fill=VERY_PALE_BLUE,
            line=BLUE,
            line_width=1.2,
            name="ICC_WINDOW_BLOCK",
        )
        add_text(
            slide,
            short,
            x + 0.2,
            1.72,
            3.42,
            0.42,
            size=28,
            color=BLUE,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="ICC_WINDOW_SHORT",
        )
        add_text(
            slide,
            heading,
            x + 0.2,
            2.25,
            3.42,
            0.3,
            size=17,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="ICC_WINDOW_HEADING",
        )
        add_text(
            slide,
            "mean  |  slope  |  standard deviation",
            x + 0.26,
            2.76,
            3.3,
            0.32,
            size=15,
            color=TEXT,
            align=PP_ALIGN.CENTER,
            name="ICC_WINDOW_METRICS",
        )
        add_text(
            slide,
            detail,
            x + 0.2,
            3.2,
            3.42,
            0.25,
            size=13,
            color=MUTED,
            align=PP_ALIGN.CENTER,
            name="ICC_WINDOW_DETAIL",
        )
    add_rect(slide, 0.55, 4.0, 7.25, 2.35, fill=WHITE, line=LIGHT_LINE, name="ICC_RULES_PANEL")
    add_text(
        slide,
        "ICC evaluates",
        0.83,
        4.25,
        2.1,
        0.3,
        size=13,
        color=BLUE,
        bold=True,
        name="ICC_RULES_LABEL",
    )
    rules = "Mean consistency\nSlope convergence\nStandard deviation\nCL, CD, and CMy determine ICC\nResiduals are monitored, not graded"
    add_text(slide, rules, 0.83, 4.62, 6.55, 1.52, size=18, color=TEXT, name="ICC_RULES_TEXT")
    add_rect(
        slide,
        8.15,
        4.0,
        4.63,
        2.35,
        fill=PALE_GREEN,
        line=GREEN,
        line_width=1.2,
        name="ICC_COVERAGE_PANEL",
    )
    add_text(
        slide,
        "VALIDATED COVERAGE",
        8.45,
        4.25,
        4.03,
        0.3,
        size=13,
        color=GREEN,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="ICC_COVERAGE_LABEL",
    )
    add_text(
        slide,
        "12 / 12",
        8.45,
        4.75,
        1.85,
        0.55,
        size=31,
        color=NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="ICC_CASE_VALUE",
    )
    add_text(
        slide,
        "cases",
        8.45,
        5.35,
        1.85,
        0.26,
        size=15,
        color=MUTED,
        align=PP_ALIGN.CENTER,
        name="ICC_CASE_LABEL",
    )
    add_text(
        slide,
        "36 / 36",
        10.45,
        4.75,
        2.0,
        0.55,
        size=31,
        color=NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="ICC_COEFF_VALUE",
    )
    add_text(
        slide,
        "coefficients",
        10.45,
        5.35,
        2.0,
        0.26,
        size=15,
        color=MUTED,
        align=PP_ALIGN.CENTER,
        name="ICC_COEFF_LABEL",
    )
    add_status_chip(slide, "PROVISIONAL ICC", 10.0, 5.82, 2.45, caveat=True)

    # Slides 11-16: one complete iterative history per slide
    iterative_slide_data = [(11, 10), (12, 15), (13, 20), (14, 25), (15, 30), (16, 35)]
    iterative_takeaways = {
        10: "Low-AoA force histories settle cleanly over the complete cumulative range.",
        15: "AoA 15 remains stable across the full cumulative continuation history.",
        20: "The histories remain controlled as separation and wake interactions strengthen.",
        25: "The cumulative histories preserve stronger wake interactions without hiding continuation boundaries.",
        30: "High-AoA histories remain traceable across the complete continuation chain.",
        35: "AoA 35 is post-stall and branch-sensitive; ICC assesses iterative stability, not uniqueness of the physical branch.",
    }
    iterative_lineage_notes = {
        10: "Initial AoA case; no prior-AoA parent.\nBaseline CLF 0.25.\nICC extension changes to CLF 0.5.",
        15: "Base fork: AoA 10 -> 15.\nBaseline CLF 0.25.\nICC extension changes to CLF 0.5.",
        20: "Base fork: AoA 15 -> 20.\nBaseline CLF 0.25.\nICC extension changes to CLF 0.5.",
        25: "Base fork: AoA 20 -> 25.\nBaseline CLF 0.25.\nICC extension changes to CLF 0.5.",
        30: "Base fork: AoA 25 -> 30.\nBaseline CLF 0.25.\nICC extension changes to CLF 0.5.",
        35: "Base fork: AoA 30 -> 35.\nBaseline CLF 0.25.\nCLF 0.5 extension shown for F2_D only.",
    }
    for slide_number, aoa in iterative_slide_data:
        slide = prs.slides.add_slide(blank)
        set_slide_background(slide)
        add_header(slide, SLIDE_TITLES[slide_number - 1], slide_number, "Iterative convergence")
        image = plot_asset("iterative_convergence", f"iterative_convergence_F1D_F2D_AoA{aoa}.png")
        add_picture_contain(slide, image, 0.28, 0.96, 10.0, 6.08)
        add_takeaway_panel(
            slide,
            iterative_takeaways[aoa],
            note=iterative_lineage_notes[aoa],
            caveat=aoa == 35,
            text_size=16 if aoa == 35 else 17,
            note_size=11.5,
            note_height=1.12,
        )
        add_status_chip(slide, "FULL HISTORY", 10.92, 6.28, 1.55, caveat=aoa == 35)

    # Slide 17: Cp FlowViz
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_header(slide, SLIDE_TITLES[16], 17, "Flow visualization")
    add_text(
        slide,
        "TOP VIEW",
        0.45,
        0.91,
        6.2,
        0.25,
        size=12,
        color=BLUE,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="FLOWVIZ_VIEW_LABEL",
    )
    add_text(
        slide,
        "BOTTOM VIEW",
        6.73,
        0.91,
        6.2,
        0.25,
        size=12,
        color=BLUE,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="FLOWVIZ_VIEW_LABEL",
    )
    add_picture_contain(
        slide, plot_asset("flowviz", "F2_D_Cp_all_AoA_contact_sheet.png"), 0.18, 1.15, 6.48, 5.62
    )
    add_picture_contain(
        slide,
        plot_asset("flowviz", "F2_D_Cp_bottom_all_AoA_contact_sheet.png"),
        6.72,
        1.15,
        6.43,
        5.62,
    )
    add_text(
        slide,
        "Cp limits adapt by AoA and view using visible 2nd-98th percentiles; exact limits appear on each colorbar",
        0.62,
        6.82,
        12.0,
        0.22,
        size=11.5,
        color=MUTED,
        align=PP_ALIGN.CENTER,
        name="NOTE_TEXT",
    )

    # Slide 18: Cf FlowViz
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_header(slide, SLIDE_TITLES[17], 18, "Flow visualization")
    add_text(
        slide,
        "TOP VIEW",
        0.45,
        0.91,
        6.2,
        0.25,
        size=12,
        color=BLUE,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="FLOWVIZ_VIEW_LABEL",
    )
    add_text(
        slide,
        "BOTTOM VIEW",
        6.73,
        0.91,
        6.2,
        0.25,
        size=12,
        color=BLUE,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="FLOWVIZ_VIEW_LABEL",
    )
    add_picture_contain(
        slide, plot_asset("flowviz", "F2_D_Cf_all_AoA_contact_sheet.png"), 0.18, 1.15, 6.48, 5.62
    )
    add_picture_contain(
        slide,
        plot_asset("flowviz", "F2_D_Cf_bottom_all_AoA_contact_sheet.png"),
        6.72,
        1.15,
        6.43,
        5.62,
    )
    add_text(
        slide,
        "Common scalar-Cf range: 0 to 0.008 | matched framing across AoA 10-35",
        0.62,
        6.82,
        12.0,
        0.22,
        size=11.5,
        color=MUTED,
        align=PP_ALIGN.CENTER,
        name="NOTE_TEXT",
    )

    # Slide 19: package consistency
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_header(slide, SLIDE_TITLES[18], 19, "Readiness")
    package_metrics = [
        ("4", ".dat files regenerated"),
        ("252 / 252", "reconciliation rows PASS"),
        ("MATCH", "active = clean = staging"),
        ("VALID", "CMy correction"),
        ("0", "blocking requirements"),
    ]
    for index, (value, label) in enumerate(package_metrics):
        x = 0.48 + index * 2.48
        add_rect(
            slide,
            x,
            1.16,
            2.22,
            1.32,
            fill=PALE_GREEN,
            line=LIGHT_LINE,
            name="PACKAGE_METRIC_BLOCK",
        )
        add_text(
            slide,
            value,
            x + 0.1,
            1.39,
            2.02,
            0.42,
            size=24 if len(value) < 8 else 20,
            color=GREEN,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="PACKAGE_METRIC_VALUE",
        )
        add_text(
            slide,
            label,
            x + 0.13,
            1.92,
            1.96,
            0.34,
            size=13.5,
            color=MUTED,
            align=PP_ALIGN.CENTER,
            name="PACKAGE_METRIC_LABEL",
        )
    add_rect(slide, 0.48, 2.88, 6.0, 2.78, fill=WHITE, line=LIGHT_LINE, name="PACKAGE_FILES_PANEL")
    add_text(
        slide,
        "FINAL SUBMISSION FILES",
        0.78,
        3.18,
        3.2,
        0.3,
        size=13,
        color=BLUE,
        bold=True,
        name="PACKAGE_FILES_LABEL",
    )
    files = "FM.dat\ngridconvergence_FM.dat\nnominalgrid_iterative.dat\nnominalgrid_cpcf.dat"
    add_text(
        slide,
        files,
        0.92,
        3.78,
        5.1,
        1.55,
        size=18,
        color=NAVY,
        bold=True,
        name="PACKAGE_FILE_NAME",
    )
    add_rect(
        slide,
        6.82,
        2.88,
        6.0,
        2.78,
        fill=VERY_PALE_BLUE,
        line=LIGHT_LINE,
        name="PACKAGE_CHAIN_PANEL",
    )
    add_text(
        slide,
        "ONE PROVENANCE CHAIN",
        7.12,
        3.18,
        5.4,
        0.3,
        size=13,
        color=BLUE,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="PACKAGE_CHAIN_LABEL",
    )
    chain = ["LOCK", "PLOTS", "ICC", "EXPORTS"]
    for index, label in enumerate(chain):
        x = 7.22 + index * 1.38
        add_rect(
            slide,
            x,
            3.92,
            1.05,
            0.68,
            fill=NAVY if index < 3 else GREEN,
            line=NAVY if index < 3 else GREEN,
            name="PACKAGE_CHAIN_STEP",
        )
        add_text(
            slide,
            label,
            x + 0.04,
            4.12,
            0.97,
            0.25,
            size=12.5,
            color=WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="PACKAGE_CHAIN_TEXT",
        )
        if index < len(chain) - 1:
            add_text(
                slide,
                ">",
                x + 1.08,
                4.05,
                0.2,
                0.3,
                size=18,
                color=MUTED,
                bold=True,
                align=PP_ALIGN.CENTER,
                name="PACKAGE_CHAIN_ARROW",
            )
    add_text(
        slide,
        "Active, clean, and relocked staging are byte-identical.",
        7.2,
        4.95,
        5.25,
        0.38,
        size=17,
        color=MUTED,
        align=PP_ALIGN.CENTER,
        name="PACKAGE_CHAIN_NOTE",
    )
    add_rect(
        slide,
        0.48,
        5.94,
        12.35,
        0.7,
        fill=PALE_GREEN,
        line=GREEN,
        line_width=1.2,
        name="READINESS_PANEL",
    )
    add_text(
        slide,
        READINESS,
        0.8,
        6.13,
        11.72,
        0.32,
        size=22,
        color=GREEN,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="READINESS_LABEL",
    )

    # Slide 20: conclusions
    slide = prs.slides.add_slide(blank)
    set_slide_background(slide)
    add_header(slide, SLIDE_TITLES[19], 20, "Conclusions")
    conclusions = [
        "Pointwise F1 and F2 force sweeps are complete.",
        "All-AoA grid-convergence products are complete.",
        "Full cumulative histories and ICC are complete.",
        "Nominal F2_D top/bottom Cp/Cf coverage is complete.",
        "Final plots and submission files use one authoritative selection lock.",
    ]
    for index, statement in enumerate(conclusions, start=1):
        y = 1.15 + (index - 1) * 1.05
        add_rect(
            slide,
            0.55,
            y,
            0.58,
            0.58,
            fill=NAVY if index < 5 else GREEN,
            line=NAVY if index < 5 else GREEN,
            name="CONCLUSION_NUMBER_BG",
        )
        add_text(
            slide,
            str(index),
            0.65,
            y + 0.13,
            0.38,
            0.25,
            size=14,
            color=WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
            name="CONCLUSION_NUMBER",
        )
        add_text(
            slide,
            statement,
            1.35,
            y + 0.06,
            6.65,
            0.6,
            size=20,
            color=NAVY,
            bold=True,
            valign=MSO_ANCHOR.MIDDLE,
            name="CONCLUSION_TEXT",
        )
    add_rect(
        slide,
        8.35,
        1.15,
        4.48,
        5.1,
        fill=PALE_GOLD,
        line=GOLD,
        line_width=1.2,
        name="CAVEATS_PANEL",
    )
    add_text(
        slide,
        "DOCUMENTED CAVEATS",
        8.7,
        1.52,
        3.78,
        0.3,
        size=13,
        color=GOLD,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="CAVEATS_LABEL",
    )
    caveats = (
        "Four selected fallback cases remain traceable.\n\n"
        "F1_D FlowViz is not in the minimum package.\n\n"
        "No optional HeldenMesh family is recommended.\n\n"
        "AoA 35 is post-stall and branch-sensitive; do not overstate formal grid convergence."
    )
    add_text(slide, caveats, 8.75, 2.12, 3.68, 3.55, size=18, color=TEXT, name="CAVEATS_TEXT")
    add_rect(
        slide,
        0.55,
        6.5,
        12.28,
        0.42,
        fill=PALE_GREEN,
        line=PALE_GREEN,
        name="FINAL_READINESS_PANEL",
    )
    add_text(
        slide,
        READINESS,
        0.75,
        6.59,
        11.88,
        0.22,
        size=15,
        color=GREEN,
        bold=True,
        align=PP_ALIGN.CENTER,
        name="READINESS_LABEL",
    )

    if len(prs.slides) != EXPECTED_SLIDE_COUNT:
        raise RuntimeError(f"Expected {EXPECTED_SLIDE_COUNT} slides, built {len(prs.slides)}")
    PRESENTATION_DIR.mkdir(parents=True, exist_ok=True)
    prs.save(PPTX_PATH)


def write_outline() -> None:
    purposes = [
        "Open with the validation objective and final package status.",
        "Define the six evidence streams included in the package.",
        "Establish the authoritative selection lock and the CMy correction.",
        "Present the validated CL sweep.",
        "Present the validated CD sweep.",
        "Present the validated corrected-CMy sweep.",
        "Present all-AoA CL grid convergence.",
        "Present all-AoA CD grid convergence.",
        "Present all-AoA corrected-CMy grid convergence.",
        "Summarize the workshop ICC method and validated coverage.",
        "Show the complete AoA 10 cumulative history.",
        "Show the complete AoA 15 cumulative history.",
        "Show the complete AoA 20 cumulative history.",
        "Show the complete AoA 25 cumulative history.",
        "Show the complete AoA 30 cumulative history.",
        "Show the complete AoA 35 cumulative history and post-stall caveat.",
        "Show nominal F2_D top/bottom Cp progression.",
        "Show nominal F2_D top/bottom scalar-Cf progression.",
        "Demonstrate final package consistency and reconciliation.",
        "Close with conclusions and documented caveats.",
    ]
    durations = [
        0.8,
        1.2,
        1.3,
        1.1,
        1.1,
        1.1,
        1.1,
        1.1,
        1.1,
        1.2,
        1.1,
        1.1,
        1.1,
        1.1,
        1.1,
        1.1,
        1.1,
        1.1,
        1.2,
        1.1,
    ]
    lines = [
        "# HLPW6 TC1 RANS Submission-Validation Presentation Outline",
        "",
        "Format: 16:9 technical deck",
        f"Slides: {len(SLIDE_TITLES)}",
        f"Planned speaking time: {sum(durations):.1f} minutes",
        f"Selection lock: `{SELECTION_LOCK}`",
        f"Public reference commit: `{PUBLIC_COMMIT}`",
        f"Readiness: **{READINESS}**",
        "",
    ]
    for index, (title, purpose, duration) in enumerate(
        zip(SLIDE_TITLES, purposes, durations), start=1
    ):
        lines.extend(
            [
                f"## Slide {index}: {title}",
                "",
                f"- Purpose: {purpose}",
                f"- Planned time: {duration:.1f} min",
                "",
            ]
        )
    OUTLINE_PATH.write_text("\n".join(lines), encoding="utf-8")


def write_speaker_notes() -> None:
    notes: list[dict[str, object]] = [
        {
            "purpose": "Frame the deck as a package-validation review, not a new CFD study.",
            "points": [
                "The data are already locked and reconciled.",
                "The presentation follows force, grid, ICC, FlowViz, and package evidence.",
            ],
            "transition": "Start with the evidence streams that define completeness.",
            "caution": "Use the readiness wording exactly: ready with documented caveats.",
        },
        {
            "purpose": "Show the six validation streams and their common provenance requirement.",
            "points": [
                "Every display is tied to the same selection lock.",
                "The scope covers both aerodynamic outputs and package mechanics.",
            ],
            "transition": "The common data lock is the organizing principle for the rest of the deck.",
            "caution": "Do not introduce optional HeldenMesh evidence into the minimum package.",
        },
        {
            "purpose": "Quantify the lock and explain the corrected moment normalization.",
            "points": [
                "The lock has 120 selected rows and 48 primary Pointwise rows.",
                "Four fallbacks are explicit and zero selections are ambiguous.",
                "CMy is rescaled once by 72/30 = 2.4; no CFD case was rerun and no raw history was edited.",
            ],
            "transition": "With one lock and one normalization, the force sweeps can be read consistently.",
            "caution": "The correction changes normalization, not the underlying aerodynamic trend.",
        },
        {
            "purpose": "Review the validated lift sweep.",
            "points": [
                "Pointwise F1/F2 branches agree closely through the pre-stall sweep.",
                "AoA 35 produces the largest branch and solver spread.",
            ],
            "transition": "Drag shows the same regime change more strongly.",
            "caution": "AoA 35 is post-stall and branch-sensitive; ICC assesses iterative stability, not uniqueness of the physical branch.",
        },
        {
            "purpose": "Review the validated drag sweep.",
            "points": [
                "CD separates more clearly across grids and reference solvers at high AoA.",
                "The displayed points are exact lock-selected values with no interpolation.",
            ],
            "transition": "The corrected moment sweep tests the normalization change directly.",
            "caution": "AoA 35 is post-stall and branch-sensitive; do not interpret spread as a single convergence error.",
        },
        {
            "purpose": "Show corrected pitching moment on the HLPW6 MAC basis.",
            "points": [
                "Flow360 CMy uses the 30-inch MAC normalization.",
                "The trend is preserved while the magnitude is placed on the workshop reference basis.",
            ],
            "transition": "The next three slides examine the same coefficients across grid refinement.",
            "caution": "AoA 35 is post-stall and branch-sensitive; compare trends without claiming branch uniqueness.",
        },
        {
            "purpose": "Assess CL behavior over the F1/F2 grid sequences.",
            "points": [
                "Finer grids are on the left because N^(-1/3) decreases with refinement.",
                "Pre-stall behavior is easier to assess than the high-AoA branch.",
            ],
            "transition": "CD reveals stronger grid sensitivity in the wall and wake problem.",
            "caution": "At AoA 35, grid flattening is harder to judge because the flow is post-stall and branch-sensitive.",
        },
        {
            "purpose": "Assess CD behavior over the F1/F2 grid sequences.",
            "points": [
                "Drag is more sensitive than lift to near-wall, wake, and off-body resolution.",
                "External TC1_R sequences provide context but are not used to claim formal asymptotic convergence.",
            ],
            "transition": "Corrected CMy completes the coefficient-level grid review.",
            "caution": "AoA 35 remains post-stall; flattening and branch consistency must be interpreted cautiously.",
        },
        {
            "purpose": "Assess corrected moment behavior over the F1/F2 grid sequences.",
            "points": [
                "The 30-inch MAC normalization is applied consistently to all Flow360 grid points.",
                "External public CMy is not rescaled.",
            ],
            "transition": "Grid behavior and iterative convergence answer different questions; ICC addresses the latter.",
            "caution": "AoA 35 is post-stall and branch-sensitive; ICC cannot establish a unique physical branch.",
        },
        {
            "purpose": "Explain the arithmetic used for the workshop ICC review.",
            "points": [
                "Mean, slope, and standard deviation are evaluated over W20, W10, and W5.",
                "CL, CD, and CMy determine ICC; residuals are supporting monitoring evidence.",
                "CLF denotes convergence limiting factor; the baseline AoA chain used 0.25 and later ICC extensions used 0.5.",
                "Coverage is complete for 12 cases and 36 coefficient rows.",
            ],
            "transition": "The next slides show the complete histories behind those window statistics.",
            "caution": "The near-zero W20 slope threshold remains provisional because no official executable value was supplied.",
        },
        {
            "purpose": "Show the complete AoA 10 cumulative force and residual history.",
            "points": [
                "AoA 10 is the initial AoA case, with no prior-AoA parent.",
                "The baseline used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.",
                "The initial transient and residual drop are retained on one cumulative pseudo-step axis.",
            ],
            "transition": "AoA 15 provides the next low-AoA convergence check.",
            "caution": "Residual convergence is monitored but is not an ICC gate.",
        },
        {
            "purpose": "Show the complete AoA 15 cumulative force and residual history.",
            "points": [
                "The base AoA 15 cases were forked from the corresponding AoA 10 cases.",
                "The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.",
                "Continuation boundaries and late-iteration behavior remain visible.",
            ],
            "transition": "AoA 20 begins the moderate-AoA progression.",
            "caution": "Residual convergence is monitored but is not an ICC gate.",
        },
        {
            "purpose": "Show the complete AoA 20 cumulative force and residual history.",
            "points": [
                "The base AoA 20 cases were forked from the corresponding AoA 15 cases.",
                "The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.",
                "The full cumulative axis avoids hiding early transients or continuation boundaries.",
            ],
            "transition": "AoA 25 shows the next increase in wake interaction.",
            "caution": "ICC describes iterative behavior on the selected branch; it does not grade the solution.",
        },
        {
            "purpose": "Show the complete AoA 25 cumulative force and residual history.",
            "points": [
                "The base AoA 25 cases were forked from the corresponding AoA 20 cases.",
                "The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.",
                "Both F1_D and F2_D remain traceable across continuation boundaries.",
            ],
            "transition": "AoA 30 moves into the high-AoA regime.",
            "caution": "ICC describes iterative behavior on the selected branch; it does not grade the solution.",
        },
        {
            "purpose": "Show the complete AoA 30 cumulative force and residual history.",
            "points": [
                "The base AoA 30 cases were forked from the corresponding AoA 25 cases.",
                "The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.",
                "High-AoA behavior remains traceable over the complete continuation chain.",
            ],
            "transition": "AoA 35 is the most demanding post-stall history.",
            "caution": "ICC assesses iterative behavior on the selected branch, not uniqueness of the physical branch.",
        },
        {
            "purpose": "Show the complete AoA 35 cumulative force and residual history.",
            "points": [
                "The base AoA 35 cases were forked from the corresponding AoA 30 cases at CLF 0.25.",
                "The plotted F2_D history includes the later CLF 0.5 ICC extension; F1_D retains its valid baseline/10k/20k chain because the newer extension was rejected by source validation.",
                "Both families remain traceable across continuation boundaries.",
            ],
            "transition": "Surface fields provide physical context for the post-stall force behavior.",
            "caution": "AoA 35 is post-stall and branch-sensitive; ICC assesses iterative stability, not uniqueness, and grid flattening is harder to judge.",
        },
        {
            "purpose": "Show nominal-grid top and bottom pressure evolution across AoA.",
            "points": [
                "All twelve views use matched cameras and robust AoA/view-specific Cp limits.",
                "Each colorbar records its exact range; compare values through the scale rather than assuming identical colors.",
            ],
            "transition": "Skin friction reveals the corresponding surface-flow progression.",
            "caution": "The surface archives use documented completed-ancestor fallbacks where selected-leaf outputs are unavailable.",
        },
        {
            "purpose": "Show nominal-grid top and bottom scalar-Cf evolution across AoA.",
            "points": [
                "The displayed variable is scalar Cf, not an ambiguously labeled vector quantity.",
                "Matched top/bottom cameras and a common scale expose separation and reattachment changes.",
            ],
            "transition": "The final evidence is package-level reconciliation.",
            "caution": "The same documented completed-ancestor surface fallback applies.",
        },
        {
            "purpose": "Demonstrate that the plots and exports are one consistent package.",
            "points": [
                "All four .dat files were regenerated from the lock.",
                "All 252 reconciliation rows pass.",
                "Active, clean, and relocked staging copies are byte-identical.",
            ],
            "transition": "Close by separating completed requirements from nonblocking caveats.",
            "caution": "The old staging package is provenance only and is not the current package.",
        },
        {
            "purpose": "Summarize completion and preserve the documented caveats.",
            "points": [
                "Force sweeps, grid products, histories, ICC, top/bottom F2_D FlowViz, and submission files are complete.",
                "Four fallbacks remain explicit and traceable.",
                "The minimum package does not rely on optional HeldenMesh or F1_D FlowViz.",
            ],
            "transition": "End on the readiness label and move to questions.",
            "caution": "AoA 35 is post-stall and branch-sensitive; do not overstate formal grid convergence or physical-branch uniqueness.",
        },
    ]
    lines = [
        "# HLPW6 TC1 RANS Submission-Validation Speaker Notes",
        "",
        f"Selection lock: `{SELECTION_LOCK}`",
        f"Readiness: **{READINESS}**",
        "",
    ]
    for index, (title, entry) in enumerate(zip(SLIDE_TITLES, notes), start=1):
        lines.extend(
            [
                f"## Slide {index}: {title}",
                "",
                f"**Purpose:** {entry['purpose']}",
                "",
                "**Talking points:**",
            ]
        )
        for point in entry["points"]:
            lines.append(f"- {point}")
        lines.extend(
            [
                "",
                f"**Transition:** {entry['transition']}",
                "",
                f"**Interpretation caution:** {entry['caution']}",
                "",
            ]
        )
    NOTES_PATH.write_text("\n".join(lines), encoding="utf-8")


def run_command(
    command: list[str],
    *,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )


def render_presentation() -> list[Path]:
    profile_dir = Path(tempfile.mkdtemp(prefix="codex_hlpw6_soffice_", dir="/tmp"))
    xdg_config = profile_dir / "xdg-config"
    xdg_cache = profile_dir / "xdg-cache"
    xdg_runtime = profile_dir / "xdg-runtime"
    for path in (xdg_config, xdg_cache, xdg_runtime):
        path.mkdir(parents=True, exist_ok=True)
    soffice_env = os.environ.copy()
    soffice_env.update(
        {
            "HOME": str(profile_dir),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_RUNTIME_DIR": str(xdg_runtime),
        }
    )
    process = run_command(
        [
            "soffice",
            "--headless",
            "--nodefault",
            "--nolockcheck",
            "--nologo",
            "--nofirststartwizard",
            f"-env:UserInstallation=file://{profile_dir}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(PRESENTATION_DIR),
            str(PPTX_PATH),
        ],
        env=soffice_env,
    )
    if process.returncode != 0 or not PDF_PATH.is_file():
        raise RuntimeError(
            f"LibreOffice PDF conversion failed:\n{process.stdout}\n{process.stderr}"
        )

    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    prefix = RENDER_DIR / "slide"
    process = run_command(["pdftoppm", "-png", "-r", "110", str(PDF_PATH), str(prefix)])
    if process.returncode != 0:
        raise RuntimeError(f"pdftoppm failed:\n{process.stdout}\n{process.stderr}")
    pages = sorted(RENDER_DIR.glob("slide-*.png"))
    if len(pages) != EXPECTED_SLIDE_COUNT:
        raise RuntimeError(f"Expected {EXPECTED_SLIDE_COUNT} rendered pages, found {len(pages)}")
    return pages


def create_montage(pages: list[Path]) -> None:
    columns = 4
    thumb_w = 480
    thumb_h = 270
    label_h = 28
    rows = math.ceil(len(pages) / columns)
    canvas = Image.new("RGB", (columns * thumb_w, rows * (thumb_h + label_h)), "white")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=18)
    for index, page_path in enumerate(pages):
        with Image.open(page_path) as page:
            thumb = page.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        col = index % columns
        row = index // columns
        x = col * thumb_w
        y = row * (thumb_h + label_h)
        canvas.paste(thumb, (x, y + label_h))
        draw.rectangle((x, y, x + thumb_w, y + label_h), fill=rgb_tuple(NAVY))
        draw.text(
            (x + 10, y + 4), f"Slide {index + 1}: {SLIDE_TITLES[index]}", fill="white", font=font
        )
    canvas.save(MONTAGE_PATH)


def rgb_tuple(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color[index : index + 2], 16) for index in (0, 2, 4))


def pdf_page_count() -> int:
    process = run_command(["pdfinfo", str(PDF_PATH)])
    if process.returncode != 0:
        raise RuntimeError(process.stderr)
    for line in process.stdout.splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":", 1)[1].strip())
    raise RuntimeError("Could not determine PDF page count")


def validate_presentation(pages: list[Path], specs: list[AssetSpec]) -> dict[str, object]:
    prs = Presentation(PPTX_PATH)
    slide_w = int(prs.slide_width)
    slide_h = int(prs.slide_height)
    bound_violations: list[str] = []
    title_failures: list[str] = []
    editable_failures: list[str] = []
    cropped_pictures: list[str] = []
    aspect_failures: list[str] = []
    flattened_slides: list[str] = []
    picture_count = 0

    image_ratios: dict[str, float] = {}
    for spec in specs:
        if spec.asset_role == "plot_image":
            with Image.open(spec.copied) as image:
                image_ratios[spec.copied.name] = image.width / image.height

    for slide_index, slide in enumerate(prs.slides, start=1):
        titles = [
            shape
            for shape in slide.shapes
            if shape.name == "SLIDE_TITLE" and getattr(shape, "has_text_frame", False)
        ]
        if len(titles) != 1 or titles[0].text.strip() != SLIDE_TITLES[slide_index - 1]:
            title_failures.append(
                f"slide {slide_index}: expected one editable title matching outline"
            )
        for shape in slide.shapes:
            if (
                shape.left < 0
                or shape.top < 0
                or shape.left + shape.width > slide_w
                or shape.top + shape.height > slide_h
            ):
                bound_violations.append(f"slide {slide_index}: {shape.name}")
            if shape.name.startswith(("TAKEAWAY", "NOTE", "CAPTION")) and not getattr(
                shape, "has_text_frame", False
            ):
                editable_failures.append(f"slide {slide_index}: {shape.name}")
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                picture_count += 1
                if any(
                    abs(value) > 1e-7
                    for value in (
                        shape.crop_left,
                        shape.crop_right,
                        shape.crop_top,
                        shape.crop_bottom,
                    )
                ):
                    cropped_pictures.append(f"slide {slide_index}: {shape.name}")
                if shape.name.startswith("PLOT::"):
                    filename = shape.name.split("::", 1)[1]
                    source_ratio = image_ratios.get(filename)
                    if source_ratio is None:
                        aspect_failures.append(f"slide {slide_index}: missing ratio for {filename}")
                    else:
                        displayed_ratio = shape.width / shape.height
                        if abs(displayed_ratio / source_ratio - 1.0) > 0.005:
                            aspect_failures.append(f"slide {slide_index}: {filename}")
                if (shape.width * shape.height) / (slide_w * slide_h) > 0.90:
                    flattened_slides.append(f"slide {slide_index}: {shape.name}")

    nonblank_failures: list[str] = []
    for index, page_path in enumerate(pages, start=1):
        with Image.open(page_path) as page:
            stats = ImageStat.Stat(page.convert("L"))
        if stats.stddev[0] < 4.0:
            nonblank_failures.append(
                f"slide {index}: pixel standard deviation {stats.stddev[0]:.3f}"
            )

    statuses = {spec.audit_status for spec in specs}
    invalid_statuses = sorted(statuses - {"PASS", "PASS_WITH_CAVEAT"})
    png_count = sum(spec.asset_role == "plot_image" for spec in specs)
    pdf_count = sum(spec.asset_role == "plot_pdf" for spec in specs)
    support_count = len(specs) - png_count - pdf_count
    return {
        "slide_count": len(prs.slides),
        "pdf_page_count": pdf_page_count(),
        "picture_count": picture_count,
        "plot_png_count": png_count,
        "plot_pdf_count": pdf_count,
        "support_count": support_count,
        "bound_violations": bound_violations,
        "title_failures": title_failures,
        "editable_failures": editable_failures,
        "cropped_pictures": cropped_pictures,
        "aspect_failures": aspect_failures,
        "flattened_slides": flattened_slides,
        "nonblank_failures": nonblank_failures,
        "invalid_statuses": invalid_statuses,
        "stale_count": sum(spec.audit_status == "STALE" for spec in specs),
        "invalid_count": sum(spec.audit_status == "INVALID" for spec in specs),
    }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_build_validation(specs: list[AssetSpec], results: dict[str, object]) -> None:
    failures = []
    for key in (
        "bound_violations",
        "title_failures",
        "editable_failures",
        "cropped_pictures",
        "aspect_failures",
        "flattened_slides",
        "nonblank_failures",
        "invalid_statuses",
    ):
        failures.extend(results[key])
    if (
        results["slide_count"] != EXPECTED_SLIDE_COUNT
        or results["pdf_page_count"] != EXPECTED_SLIDE_COUNT
        or results["picture_count"] != EXPECTED_PICTURE_COUNT
    ):
        failures.append("slide, PDF-page, or plot-picture count mismatch")
    final_status = "PASS_WITH_CAVEATS" if not failures else "FAIL"

    selected_by_category: dict[str, list[AssetSpec]] = {}
    for spec in specs:
        if spec.asset_role in {"plot_image", "plot_pdf"}:
            selected_by_category.setdefault(spec.category, []).append(spec)

    lines = [
        "# Presentation Build Validation",
        "",
        f"- Presentation: `{rel(PPTX_PATH)}`",
        f"- PDF: `{rel(PDF_PATH)}`",
        f"- Slide count: **{results['slide_count']}**",
        f"- PDF page count: **{results['pdf_page_count']}**",
        f"- Asset ZIP: `{rel(ZIP_PATH)}`",
        f"- Independent plot picture objects: **{results['picture_count']}**",
        f"- Copied plot PNGs: **{results['plot_png_count']}**",
        f"- Copied plot PDFs: **{results['plot_pdf_count']}**",
        f"- Copied tables/manifests/reports/submission files: **{results['support_count']}**",
        f"- Selection lock: `{SELECTION_LOCK}`",
        f"- Public repository commit: `{PUBLIC_COMMIT}`",
        f"- Readiness label: **{READINESS}**",
        "",
        "## Selected force-sweep plots",
        "",
    ]
    for spec in selected_by_category.get("force_sweeps", []):
        lines.append(f"- `{spec.copied_relative}` - {spec.audit_status}")
    lines.extend(["", "## Selected grid-convergence plots", ""])
    for spec in selected_by_category.get("grid_convergence", []):
        lines.append(f"- `{spec.copied_relative}` - {spec.audit_status}")
    lines.extend(["", "## Selected iterative-convergence plots", ""])
    for spec in selected_by_category.get("iterative_convergence", []):
        lines.append(f"- `{spec.copied_relative}` - {spec.audit_status}")
    lines.extend(["", "## Selected FlowViz plots", ""])
    for spec in selected_by_category.get("flowviz", []):
        lines.append(f"- `{spec.copied_relative}` - {spec.audit_status}")

    lines.extend(
        [
            "",
            "## Source validation status",
            "",
            f"- Assets marked PASS: **{sum(spec.audit_status == 'PASS' for spec in specs)}**",
            f"- Assets marked PASS_WITH_CAVEAT: **{sum(spec.audit_status == 'PASS_WITH_CAVEAT' for spec in specs)}**",
            f"- Stale assets included: **{results['stale_count']}**",
            f"- Invalid assets included: **{results['invalid_count']}**",
            "- Missing expected assets: **0**",
            "",
            "## PowerPoint checks",
            "",
            f"- Slide-bound violations: **{len(results['bound_violations'])}**",
            f"- Missing/non-editable titles: **{len(results['title_failures'])}**",
            f"- Non-editable caption/takeaway findings: **{len(results['editable_failures'])}**",
            f"- Cropped plot pictures: **{len(results['cropped_pictures'])}**",
            f"- Aspect-ratio findings: **{len(results['aspect_failures'])}**",
            f"- Flattened full-slide images: **{len(results['flattened_slides'])}**",
            f"- Blank rendered pages: **{len(results['nonblank_failures'])}**",
            "- Every plot is an independent picture object; titles, notes, captions, and takeaways are editable text.",
            "- LibreOffice was used only to render the completed PPTX to PDF for validation.",
            "",
            "## Validation corrections made",
            "",
            "- Plot boxes use contain-fit sizing, preserving full source images and aspect ratios.",
            "- The 16:9 layout reserves dedicated title, footer, and takeaway regions so plots are not obscured.",
            "- Iterative-history slides retain the complete initial transient and cumulative continuation axes.",
            "- FlowViz titles distinguish scalar Cf from vector or magnitude labels.",
            "- A full-resolution visual pass corrected the slide 6 takeaway, the ICC rules panel, and package filename/arrow wrapping.",
            "",
            "## Remaining source caveats",
            "",
            "- ICC remains provisional because the workshop provides no executable numeric threshold for an essentially-zero W20 slope.",
            "- F2_D FlowViz uses documented completed-ancestor surface archives where exact selected-leaf archives are unavailable.",
            "- F1_D FlowViz and optional HeldenMesh support are outside the minimum validated package.",
            "- AoA 35 is post-stall and branch-sensitive; no formal asymptotic-convergence or branch-uniqueness claim is made.",
            "",
        ]
    )
    if failures:
        lines.extend(["## Failures", ""] + [f"- {failure}" for failure in failures] + [""])
    lines.extend(["## Final validation status", "", f"**{final_status}**", ""])
    VALIDATION_PATH.write_text("\n".join(lines), encoding="utf-8")
    if final_status == "FAIL":
        raise RuntimeError("Presentation validation failed; see build_validation.md")


def create_asset_zip() -> None:
    include_roots = [MANIFEST_PATH, OUTLINE_PATH, NOTES_PATH, VALIDATION_PATH]
    with zipfile.ZipFile(
        ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as archive:
        for path in sorted(ASSETS_DIR.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(PRESENTATION_DIR))
        for path in include_roots:
            archive.write(path, path.relative_to(PRESENTATION_DIR))


def print_summary(specs: list[AssetSpec], results: dict[str, object]) -> None:
    plot_png_count = sum(spec.asset_role == "plot_image" for spec in specs)
    plot_pdf_count = sum(spec.asset_role == "plot_pdf" for spec in specs)
    support_count = len(specs) - plot_png_count - plot_pdf_count
    print(f"PPTX path: {PPTX_PATH}")
    print(f"PDF path: {PDF_PATH}")
    print(f"ZIP path: {ZIP_PATH}")
    print(f"Slide count: {results['slide_count']}")
    print(f"Plots copied: {plot_png_count} PNG + {plot_pdf_count} PDF")
    print(f"Tables/manifests/reports/submission files copied: {support_count}")
    print(f"Stale plots included: {results['stale_count']}")
    print(f"Invalid plots included: {results['invalid_count']}")
    print(f"Slide-bound violations: {len(results['bound_violations'])}")
    print(f"Flattened full-slide images: {len(results['flattened_slides'])}")
    print(f"Readiness label used: {READINESS}")
    print(f"Build-validation path: {VALIDATION_PATH}")
    print(f"Montage path: {MONTAGE_PATH}")
    print("\n--- build_validation.md ---")
    print(VALIDATION_PATH.read_text(encoding="utf-8"))


def main() -> int:
    PRESENTATION_DIR.mkdir(parents=True, exist_ok=True)
    specs = asset_specs()
    prepare_assets(specs)
    write_asset_manifest(specs)
    write_outline()
    write_speaker_notes()
    build_presentation()
    pages = render_presentation()
    create_montage(pages)
    results = validate_presentation(pages, specs)
    write_build_validation(specs, results)
    create_asset_zip()
    print_summary(specs, results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
