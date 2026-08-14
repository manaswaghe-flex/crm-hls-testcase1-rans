#!/usr/bin/env python3
"""Plot Family 4 / F2_D CL-vs-AoA with CfVec thumbnail bubbles."""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
import numpy as np
import pandas as pd
from PIL import Image, ImageChops, ImageDraw


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import OUTPUTS_DIR, REPO_ROOT  # noqa: E402


AOAS = [10, 15, 20, 25, 30, 35]
FAMILY_LABEL = "Family 4 / F2_D"
OUT_BASENAME = "family4_F2_D_CL_vs_AoA_with_CfVec_bubbles"
DEFAULT_OUTPUT_DIR = OUTPUTS_DIR / "lift_coefficients" / "family4_lift_with_flowviz"
FORCE_SELECTION_CANDIDATES = [
    OUTPUTS_DIR / "lift_coefficients" / "force_vs_aoa_finest_meshes_best_available_selection.csv",
    OUTPUTS_DIR / "lift_coefficients" / "cl_vs_aoa_finest_meshes_best_available_selection.csv",
    OUTPUTS_DIR / "lift_coefficients" / "cl_vs_aoa_family4_best_available_selection.csv",
]
FORCE_CSV_DIR = OUTPUTS_DIR / "convergence" / "csv" / "forces"
CFVEC_TOP_DIR = OUTPUTS_DIR / "skin_friction" / "largest_meshes" / "cfvec_views" / "top"


@dataclass
class PointRecord:
    aoa_deg: int
    cl_value: float
    force_csv: Path
    force_case_name: str
    force_source_note: str
    cfvec_image: Path
    cfvec_image_source_note: str
    thumbnail_path: Path
    bubble_position: str
    notes: str = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory. Default: {DEFAULT_OUTPUT_DIR}",
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing outputs.")
    parser.add_argument(
        "--use-rounded-bubbles",
        action="store_true",
        default=True,
        help="Use rounded-rectangle thumbnail bubbles. This is the default.",
    )
    parser.add_argument(
        "--keep-colorbar-in-thumbnails",
        action="store_true",
        help="Keep the source image colorbar in the cropped thumbnail.",
    )
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def resolve_repo_path(path_text: str) -> Path:
    path = Path(str(path_text))
    return path if path.is_absolute() else REPO_ROOT / path


def read_force_csv_final(case_name: str) -> tuple[float, Path]:
    path = FORCE_CSV_DIR / f"{case_name}_total_forces.csv"
    if not path.exists():
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    if "CL" not in df.columns:
        raise ValueError(f"{path} is missing CL")
    return float(pd.to_numeric(df["CL"], errors="coerce").dropna().iloc[-1]), path


def load_lift_records() -> list[dict[str, object]]:
    for candidate in FORCE_SELECTION_CANDIDATES:
        if not candidate.exists():
            continue
        df = pd.read_csv(candidate)
        if "aoa_deg" not in df.columns or "selected_case_name" not in df.columns:
            continue

        selected = pd.DataFrame()
        if "family_label" in df.columns:
            selected = df[df["family_label"].astype(str).eq(FAMILY_LABEL)].copy()
        elif {"family", "grid_id"}.issubset(df.columns):
            selected = df[
                df["family"].astype(str).eq("4") & df["grid_id"].astype(str).eq("F2_D")
            ].copy()
        if selected.empty:
            continue

        rows: list[dict[str, object]] = []
        for aoa in AOAS:
            match = selected[pd.to_numeric(selected["aoa_deg"], errors="coerce").eq(float(aoa))]
            if match.empty:
                break
            row = match.iloc[0]
            case_name = str(row["selected_case_name"])
            source_csv = (
                resolve_repo_path(str(row.get("source_csv", "")))
                if "source_csv" in row
                else FORCE_CSV_DIR / f"{case_name}_total_forces.csv"
            )
            cl_value = (
                float(row["CL_final"])
                if "CL_final" in row and pd.notna(row["CL_final"])
                else read_force_csv_final(case_name)[0]
            )
            rows.append(
                {
                    "aoa_deg": aoa,
                    "cl_value": cl_value,
                    "force_csv": source_csv,
                    "force_case_name": case_name,
                    "force_source_note": f"from {rel(candidate)}",
                }
            )
        if len(rows) == len(AOAS):
            return rows

    rows = []
    for aoa in AOAS:
        case_name = f"tc1_f4_F2_D_aoa{aoa}"
        note = "reconstructed_from_force_csv"
        if aoa == 35 and (FORCE_CSV_DIR / "tc1_f4_F2_D_aoa35_20k_total_forces.csv").exists():
            case_name = "tc1_f4_F2_D_aoa35_20k"
            note = "reconstructed_from_force_csv_20k_best_available"
        elif aoa == 35:
            note = "fallback_to_2k_force_csv"
        cl_value, force_csv = read_force_csv_final(case_name)
        rows.append(
            {
                "aoa_deg": aoa,
                "cl_value": cl_value,
                "force_csv": force_csv,
                "force_case_name": case_name,
                "force_source_note": note,
            }
        )
    return rows


def find_cfvec_image(aoa: int) -> tuple[Path, str]:
    if aoa == 35:
        preferred = CFVEC_TOP_DIR / "tc1_f4_F2_D_aoa35_20k_all_body_CfVec_top.png"
        fallback_note = "fallback_to_2k_image"
    else:
        preferred = CFVEC_TOP_DIR / f"tc1_f4_F2_D_aoa{aoa}_all_body_CfVec_top.png"
        fallback_note = "preferred"
    if preferred.exists():
        return preferred, "preferred"

    matches = sorted(OUTPUTS_DIR.glob(f"**/*tc1_f4_F2_D_aoa{aoa}*CfVec*top*.png"))
    if matches:
        note = fallback_note if aoa == 35 else "fallback_search_match"
        return matches[0], note
    raise FileNotFoundError(f"No Family 4 / F2_D top CfVec image found for AoA {aoa}")


def crop_nonwhite(image: Image.Image, keep_colorbar: bool) -> Image.Image:
    rgb = image.convert("RGB")
    if not keep_colorbar:
        width, height = rgb.size
        rgb = rgb.crop((0, 0, width, int(height * 0.88)))
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bg).convert("L")
    mask = diff.point(lambda value: 255 if value > 12 else 0)
    bbox = mask.getbbox()
    if not bbox:
        return rgb
    left, top, right, bottom = bbox
    pad_x = int((right - left) * 0.08)
    pad_y = int((bottom - top) * 0.08)
    left = max(0, left - pad_x)
    top = max(0, top - pad_y)
    right = min(rgb.size[0], right + pad_x)
    bottom = min(rgb.size[1], bottom + pad_y)
    return rgb.crop((left, top, right, bottom))


def rounded_thumbnail(
    image_path: Path, out_path: Path, keep_colorbar: bool, use_rounded: bool
) -> Path:
    image = Image.open(image_path)
    cropped = crop_nonwhite(image, keep_colorbar=keep_colorbar)
    canvas_size = (560, 360)
    cropped.thumbnail((canvas_size[0] - 28, canvas_size[1] - 28), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", canvas_size, (255, 255, 255, 0))
    x = (canvas_size[0] - cropped.size[0]) // 2
    y = (canvas_size[1] - cropped.size[1]) // 2
    canvas.alpha_composite(cropped.convert("RGBA"), (x, y))

    if use_rounded:
        mask = Image.new("L", canvas_size, 0)
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle((2, 2, canvas_size[0] - 3, canvas_size[1] - 3), radius=34, fill=255)
        canvas.putalpha(ImageChops.multiply(canvas.getchannel("A"), mask))
        border = Image.new("RGBA", canvas_size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(border)
        draw.rounded_rectangle(
            (3, 3, canvas_size[0] - 4, canvas_size[1] - 4),
            radius=34,
            outline=(45, 55, 70, 210),
            width=4,
        )
        canvas = Image.alpha_composite(canvas, border)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def build_records(args: argparse.Namespace) -> tuple[list[PointRecord], list[str]]:
    out_dir = args.output_dir
    thumb_dir = out_dir / "thumbnails"
    warnings: list[str] = []
    force_rows = load_lift_records()
    records: list[PointRecord] = []
    bubble_offsets = {
        10: "offset=(18,92) points",
        15: "offset=(-42,86) points",
        20: "offset=(12,-82) points",
        25: "offset=(34,82) points",
        30: "offset=(68,42) points",
        35: "offset=(100,-20) points",
    }
    for row in force_rows:
        aoa = int(row["aoa_deg"])
        image_path, image_note = find_cfvec_image(aoa)
        if "fallback" in image_note:
            warnings.append(f"AoA {aoa}: {image_note} -> {image_path}")
        thumb_path = thumb_dir / f"tc1_f4_F2_D_aoa{aoa}_CfVec_top_thumbnail.png"
        rounded_thumbnail(
            image_path,
            thumb_path,
            keep_colorbar=args.keep_colorbar_in_thumbnails,
            use_rounded=args.use_rounded_bubbles,
        )
        records.append(
            PointRecord(
                aoa_deg=aoa,
                cl_value=float(row["cl_value"]),
                force_csv=Path(row["force_csv"]),
                force_case_name=str(row["force_case_name"]),
                force_source_note=str(row["force_source_note"]),
                cfvec_image=image_path,
                cfvec_image_source_note=image_note,
                thumbnail_path=thumb_path,
                bubble_position=bubble_offsets[aoa],
            )
        )
    return records, warnings


def plot(records: list[PointRecord], out_dir: Path, overwrite: bool) -> tuple[Path, Path]:
    png_path = out_dir / f"{OUT_BASENAME}.png"
    pdf_path = out_dir / f"{OUT_BASENAME}.pdf"
    for path in [png_path, pdf_path]:
        if path.exists() and not overwrite:
            raise FileExistsError(f"{path} exists; pass --overwrite")

    aoa = np.array([r.aoa_deg for r in records], dtype=float)
    cl = np.array([r.cl_value for r in records], dtype=float)
    fig, ax = plt.subplots(figsize=(16, 9), dpi=260)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    ax.plot(
        aoa,
        cl,
        color="#b41424",
        linewidth=3.2,
        marker="o",
        markersize=9,
        markerfacecolor="white",
        markeredgewidth=2.6,
        markeredgecolor="#b41424",
        label="Family 4 / F2_D best available",
        zorder=4,
    )
    ax.axvline(30, color="0.55", linestyle=":", linewidth=1.5, alpha=0.8)
    ax.annotate(
        "Separated high-AoA state\npost-stall branch",
        xy=(35, cl[-1]),
        xytext=(30.6, cl[-1] - 0.23),
        arrowprops=dict(arrowstyle="->", color="0.25", linewidth=1.2),
        fontsize=12,
        color="0.20",
        ha="left",
        va="top",
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="0.75", alpha=0.9),
    )

    offsets = {
        10: (18, 92),
        15: (-42, 86),
        20: (12, -82),
        25: (34, 82),
        30: (68, 42),
        35: (100, -20),
    }
    for rec in records:
        img = plt.imread(rec.thumbnail_path)
        box = OffsetImage(img, zoom=0.29)
        dx, dy = offsets[rec.aoa_deg]
        ann = AnnotationBbox(
            box,
            (rec.aoa_deg, rec.cl_value),
            xybox=(dx, dy),
            xycoords="data",
            boxcoords="offset points",
            pad=0.0,
            frameon=False,
            arrowprops=dict(arrowstyle="-", color="0.35", linewidth=1.0, alpha=0.85),
            zorder=3,
        )
        ax.add_artist(ann)
        ax.annotate(
            f"{rec.aoa_deg}°",
            xy=(rec.aoa_deg, rec.cl_value),
            xytext=(dx, dy - 39),
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=11,
            fontweight="bold",
            color="0.10",
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="0.72", alpha=0.9),
            zorder=5,
        )

    ax.set_title("Family 4 / F2_D lift curve with CfVec surface-flow states", fontsize=20, pad=25)
    ax.text(
        0.5,
        1.005,
        "AoA 35 uses best-available long-run result.",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=12.5,
        color="0.30",
    )
    ax.set_xlabel("AoA [deg]", fontsize=14)
    ax.set_ylabel("CL", fontsize=14)
    ax.set_xlim(7.8, 38.2)
    ymin = min(cl) - 0.22
    ymax = max(cl) + 0.22
    ax.set_ylim(ymin, ymax + 0.05)
    ax.set_xticks(AOAS)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="lower left", bbox_to_anchor=(0.015, 0.018), frameon=True, fontsize=11)
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.96))
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=260, facecolor="white")
    fig.savefig(pdf_path, facecolor="white")
    plt.close(fig)
    return png_path, pdf_path


def write_metadata(records: list[PointRecord], out_dir: Path) -> Path:
    path = out_dir / f"{OUT_BASENAME}_metadata.csv"
    fieldnames = [
        "aoa_deg",
        "cl_value",
        "force_csv",
        "force_case_name",
        "force_source_note",
        "cfvec_image",
        "cfvec_image_source_note",
        "thumbnail_path",
        "bubble_position",
        "notes",
    ]
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow(
                {
                    "aoa_deg": rec.aoa_deg,
                    "cl_value": f"{rec.cl_value:.10g}",
                    "force_csv": rel(rec.force_csv),
                    "force_case_name": rec.force_case_name,
                    "force_source_note": rec.force_source_note,
                    "cfvec_image": rel(rec.cfvec_image),
                    "cfvec_image_source_note": rec.cfvec_image_source_note,
                    "thumbnail_path": rel(rec.thumbnail_path),
                    "bubble_position": rec.bubble_position,
                    "notes": rec.notes,
                }
            )
    return path


def write_summary(
    records: list[PointRecord],
    warnings: list[str],
    png_path: Path,
    pdf_path: Path,
    metadata_path: Path,
    out_dir: Path,
) -> Path:
    path = out_dir / f"{OUT_BASENAME}_summary.md"
    lines = [
        "# Family 4 / F2_D CL vs AoA with CfVec Bubbles",
        "",
        f"Repository: `{REPO_ROOT}`",
        "",
        "## Lift Values Used",
        "",
        "| AoA | CL | force case | force CSV |",
        "| ---: | ---: | --- | --- |",
    ]
    for rec in records:
        lines.append(
            f"| {rec.aoa_deg} | {rec.cl_value:.8g} | `{rec.force_case_name}` | `{rel(rec.force_csv)}` |"
        )
    lines.extend(
        [
            "",
            "## CfVec Images Used",
            "",
            "| AoA | image | note | thumbnail |",
            "| ---: | --- | --- | --- |",
        ]
    )
    for rec in records:
        lines.append(
            f"| {rec.aoa_deg} | `{rel(rec.cfvec_image)}` | {rec.cfvec_image_source_note} | `{rel(rec.thumbnail_path)}` |"
        )
    lines.extend(["", "## Fallbacks / Warnings", ""])
    if warnings:
        lines.extend(f"- {warning}" for warning in warnings)
    else:
        lines.append("- None")
    lines.extend(
        [
            "",
            "## Outputs",
            "",
            f"- PNG: `{rel(png_path)}`",
            f"- PDF: `{rel(pdf_path)}`",
            f"- Metadata: `{rel(metadata_path)}`",
            "",
            "## Interpretation",
            "",
            "The plot shows the lift increase through AoA 30 and the drop at AoA 35, while the CfVec thumbnails show the corresponding development of surface-flow separation.",
            "",
        ]
    )
    path.write_text("\n".join(lines))
    return path


def main() -> int:
    args = parse_args()
    out_dir = args.output_dir if args.output_dir.is_absolute() else REPO_ROOT / args.output_dir
    records, warnings = build_records(args)
    png_path, pdf_path = plot(records, out_dir, overwrite=args.overwrite)
    metadata_path = write_metadata(records, out_dir)
    summary_path = write_summary(records, warnings, png_path, pdf_path, metadata_path, out_dir)

    print(f"PNG output path: {png_path}")
    print(f"PDF output path: {pdf_path}")
    print(f"metadata CSV path: {metadata_path}")
    print(f"summary markdown path: {summary_path}")
    if warnings:
        print("warnings:")
        for warning in warnings:
            print(f"  {warning}")
    else:
        print("warnings: none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
