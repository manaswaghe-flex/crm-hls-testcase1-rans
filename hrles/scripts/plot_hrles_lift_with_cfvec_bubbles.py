#!/usr/bin/env python3
"""Plot HRLES/DDES CL-vs-AoA with skin-friction CfVec thumbnail bubbles."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
import numpy as np
import pandas as pd
from PIL import Image, ImageChops, ImageDraw


HRLES_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = HRLES_ROOT / "results"
OUTPUTS_DIR = HRLES_ROOT / "outputs"
AOAS = [10, 15, 20, 25, 30, 35]
OUT_BASENAME = "hrles_DDES_CL_vs_AoA_with_CfVec_bubbles"
DEFAULT_OUTPUT_DIR = OUTPUTS_DIR / "lift_coefficients" / "hrles_lift_with_flowviz"
STATS_CSV = RESULTS_DIR / "hrles_errorbar_stats_last3ct.csv"
SUMMARY_CSV = RESULTS_DIR / "unsteady_total_forces_summary.csv"
PLOT_DATA_CSV = RESULTS_DIR / "hrles_vs_rans_f4_mesh_d_plot_data.csv"
CFVEC_TOP_DIR = OUTPUTS_DIR / "skin_friction" / "hrles" / "cfvec_views" / "top"


@dataclass
class PointRecord:
    aoa_deg: int
    cl_value: float
    cl_min: float | None
    cl_max: float | None
    force_source_csv: Path
    case_id: str
    case_name: str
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
        return str(path.resolve().relative_to(HRLES_ROOT))
    except ValueError:
        return str(path)


def resolve_path(path_text: object) -> Path:
    path = Path(str(path_text))
    return path if path.is_absolute() else HRLES_ROOT / path


def load_lift_rows() -> tuple[list[dict[str, object]], str]:
    candidates = [
        (STATS_CSV, "last-3CT mean/min/max from hrles_errorbar_stats_last3ct.csv"),
        (SUMMARY_CSV, "summary mean/min/max from unsteady_total_forces_summary.csv"),
        (PLOT_DATA_CSV, "plot-data CL values from hrles_vs_rans_f4_mesh_d_plot_data.csv"),
    ]
    for path, note in candidates:
        if not path.exists():
            continue
        df = pd.read_csv(path)
        if "dataset" in df.columns:
            df = df[df["dataset"].astype(str).str.contains("HRLES", case=False, na=False)].copy()
        aoa_col = "aoa" if "aoa" in df.columns else "aoa_deg" if "aoa_deg" in df.columns else None
        cl_col = "CL_mean" if "CL_mean" in df.columns else "CL" if "CL" in df.columns else None
        if aoa_col is None or cl_col is None:
            continue
        rows: list[dict[str, object]] = []
        for aoa in AOAS:
            match = df[pd.to_numeric(df[aoa_col], errors="coerce").eq(float(aoa))]
            if match.empty:
                break
            row = match.iloc[0]
            rows.append(
                {
                    "aoa_deg": aoa,
                    "cl_value": float(row[cl_col]),
                    "cl_min": (
                        float(row["CL_min"])
                        if "CL_min" in row and pd.notna(row["CL_min"])
                        else None
                    ),
                    "cl_max": (
                        float(row["CL_max"])
                        if "CL_max" in row and pd.notna(row["CL_max"])
                        else None
                    ),
                    "source_file": resolve_path(row.get("source_file", path)),
                    "case_id": str(row.get("case_id", "")),
                    "case_name": str(row.get("case_name", "")),
                    "force_source_note": note,
                }
            )
        if len(rows) == len(AOAS):
            return rows, rel(path)
    raise RuntimeError("Could not find complete HRLES lift data for AoA 10,15,20,25,30,35")


def find_cfvec_image(aoa: int) -> tuple[Path, str]:
    preferred = CFVEC_TOP_DIR / f"tc1_hrles_aoa{aoa}_all_body_CfVec_top.png"
    if preferred.exists():
        return preferred, "preferred"
    matches = sorted(OUTPUTS_DIR.glob(f"**/*hrles*aoa{aoa}*CfVec*top*.png"))
    if matches:
        return matches[0], "fallback_search_match"
    matches = sorted(RESULTS_DIR.glob(f"**/*aoa{aoa}*CfVec*top*.png"))
    if matches:
        return matches[0], "fallback_results_search_match"
    raise FileNotFoundError(f"No HRLES top CfVec image found for AoA {aoa}")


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
    return rgb.crop(
        (
            max(0, left - pad_x),
            max(0, top - pad_y),
            min(rgb.size[0], right + pad_x),
            min(rgb.size[1], bottom + pad_y),
        )
    )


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


def build_records(args: argparse.Namespace) -> tuple[list[PointRecord], list[str], str]:
    lift_rows, lift_table = load_lift_rows()
    thumb_dir = args.output_dir / "thumbnails"
    warnings: list[str] = []
    bubble_offsets = {
        10: "offset=(18,92) points",
        15: "offset=(-42,86) points",
        20: "offset=(12,-82) points",
        25: "offset=(34,82) points",
        30: "offset=(68,42) points",
        35: "offset=(100,-20) points",
    }
    records: list[PointRecord] = []
    for row in lift_rows:
        aoa = int(row["aoa_deg"])
        image_path, image_note = find_cfvec_image(aoa)
        if "fallback" in image_note:
            warnings.append(f"AoA {aoa}: {image_note} -> {image_path}")
        thumb_path = thumb_dir / f"tc1_hrles_aoa{aoa}_CfVec_top_thumbnail.png"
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
                cl_min=row["cl_min"],
                cl_max=row["cl_max"],
                force_source_csv=Path(row["source_file"]),
                case_id=str(row["case_id"]),
                case_name=str(row["case_name"]),
                force_source_note=str(row["force_source_note"]),
                cfvec_image=image_path,
                cfvec_image_source_note=image_note,
                thumbnail_path=thumb_path,
                bubble_position=bubble_offsets[aoa],
            )
        )
    return records, warnings, lift_table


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

    if all(r.cl_min is not None and r.cl_max is not None for r in records):
        yerr = np.array(
            [
                [r.cl_value - float(r.cl_min) for r in records],
                [float(r.cl_max) - r.cl_value for r in records],
            ]
        )
        ax.errorbar(
            aoa,
            cl,
            yerr=yerr,
            color="#1764ab",
            linewidth=3.0,
            marker="o",
            markersize=9,
            markerfacecolor="white",
            markeredgewidth=2.5,
            capsize=4,
            label="Flow360 HRLES/DDES mean, min-max last 3 CT",
            zorder=5,
        )
    else:
        ax.plot(
            aoa,
            cl,
            color="#1764ab",
            linewidth=3.0,
            marker="o",
            markersize=9,
            markerfacecolor="white",
            markeredgewidth=2.5,
            label="Flow360 HRLES/DDES",
            zorder=5,
        )

    ax.axvline(30, color="0.55", linestyle=":", linewidth=1.5, alpha=0.8)
    ax.annotate(
        "Separated high-AoA state\npost-stall branch",
        xy=(35, cl[-1]),
        xytext=(30.55, cl[-1] - 0.23),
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
            zorder=6,
        )

    ax.set_title(
        "Flow360 HRLES/DDES lift curve with CfVec surface-flow states", fontsize=20, pad=25
    )
    ax.text(
        0.5,
        1.005,
        "CL is the mean over the last 3 convective times; error bars span min-max over that window.",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=12.5,
        color="0.30",
    )
    ax.set_xlabel("AoA [deg]", fontsize=14)
    ax.set_ylabel("CL", fontsize=14)
    ax.set_xlim(7.8, 38.2)
    ax.set_ylim(min(cl) - 0.22, max(cl) + 0.27)
    ax.set_xticks(AOAS)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="lower left", bbox_to_anchor=(0.015, 0.018), frameon=True, fontsize=11)
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.96))
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=260, facecolor="white")
    fig.savefig(pdf_path, facecolor="white")
    plt.close(fig)
    return png_path, pdf_path


def write_metadata(records: list[PointRecord], out_dir: Path, lift_table: str) -> Path:
    path = out_dir / f"{OUT_BASENAME}_metadata.csv"
    fieldnames = [
        "aoa_deg",
        "cl_mean",
        "cl_min",
        "cl_max",
        "force_source_csv",
        "case_id",
        "case_name",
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
                    "cl_mean": f"{rec.cl_value:.10g}",
                    "cl_min": "" if rec.cl_min is None else f"{rec.cl_min:.10g}",
                    "cl_max": "" if rec.cl_max is None else f"{rec.cl_max:.10g}",
                    "force_source_csv": rel(rec.force_source_csv),
                    "case_id": rec.case_id,
                    "case_name": rec.case_name,
                    "force_source_note": rec.force_source_note,
                    "cfvec_image": rel(rec.cfvec_image),
                    "cfvec_image_source_note": rec.cfvec_image_source_note,
                    "thumbnail_path": rel(rec.thumbnail_path),
                    "bubble_position": rec.bubble_position,
                    "notes": f"lift table: {lift_table}",
                }
            )
    return path


def write_summary(
    records: list[PointRecord],
    warnings: list[str],
    lift_table: str,
    png_path: Path,
    pdf_path: Path,
    metadata_path: Path,
    out_dir: Path,
) -> Path:
    path = out_dir / f"{OUT_BASENAME}_summary.md"
    lines = [
        "# Flow360 HRLES/DDES CL vs AoA with CfVec Bubbles",
        "",
        f"Repository: `{HRLES_ROOT}`",
        "",
        f"Lift source table: `{lift_table}`",
        "",
        "## Lift Values Used",
        "",
        "| AoA | CL mean | CL min | CL max | case | source CSV |",
        "| ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for rec in records:
        cl_min = "" if rec.cl_min is None else f"{rec.cl_min:.8g}"
        cl_max = "" if rec.cl_max is None else f"{rec.cl_max:.8g}"
        lines.append(
            f"| {rec.aoa_deg} | {rec.cl_value:.8g} | {cl_min} | {cl_max} | "
            f"`{rec.case_name}` | `{rel(rec.force_source_csv)}` |"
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
    lines.extend(f"- {warning}" for warning in warnings) if warnings else lines.append("- None")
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
            "The plot shows the HRLES/DDES lift increase through AoA 30 and the drop at AoA 35, while the skin-friction thumbnails show the corresponding surface-flow state at each angle.",
            "",
            "Note: the current HRLES top-view renders use the available scalar `Cf` field as a documented CfVec-style magnitude fallback because the selected surface files did not contain a `CfVec` vector array.",
            "",
        ]
    )
    path.write_text("\n".join(lines))
    return path


def main() -> int:
    args = parse_args()
    out_dir = args.output_dir if args.output_dir.is_absolute() else HRLES_ROOT / args.output_dir
    args.output_dir = out_dir
    records, warnings, lift_table = build_records(args)
    png_path, pdf_path = plot(records, out_dir, overwrite=args.overwrite)
    metadata_path = write_metadata(records, out_dir, lift_table)
    summary_path = write_summary(
        records, warnings, lift_table, png_path, pdf_path, metadata_path, out_dir
    )

    print(f"PNG output path: {png_path}")
    print(f"PDF output path: {pdf_path}")
    print(f"metadata CSV path: {metadata_path}")
    print(f"summary markdown path: {summary_path}")
    print(f"lift source table: {lift_table}")
    if warnings:
        print("warnings:")
        for warning in warnings:
            print(f"  {warning}")
    else:
        print("warnings: none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
