#!/usr/bin/env python3
"""Download/find HRLES/DDES ParaView surfaces and render top-view CfVec images."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from typing import Iterable

import flow360 as fl
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont


REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "prj-28f73a2f-547a-4f1c-a9ae-b5391dd7c8a8"
CASES = {
    10: "case-088898d9-ccb0-4055-8514-06dba2e094fe",
    15: "case-59c32dd0-8ebb-4ac8-bcda-96d7b1c28452",
    20: "case-b43ac2d4-fbc6-47f8-ab12-7529fa2b0a42",
    25: "case-1a9f072b-0463-4352-bf54-d9158a08a43c",
    30: "case-35d83f26-179a-4a34-bf5d-96a82ed42c9c",
    35: "case-c583e097-7cd9-4e90-8b5c-278389f41ca3",
}
SURFACES = {3, 4, 5, 6}
SEARCH_ROOTS = ["results", "downloads", "outputs", "case_results"]
READABLE_SUFFIXES = {".vtu", ".vtp", ".pvtu", ".pvd"}
SZPLT_SUFFIXES = {".szplt"}
DEFAULT_OUT_DIR = REPO_ROOT / "results" / "plots" / "paraview_top_views"
DEFAULT_SURFACE_ROOT = REPO_ROOT / "results" / "paraview_surfaces"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render HRLES/DDES top-view CfVec images with ParaView."
    )
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--aoa", type=int, action="append", default=[])
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--surface-root", type=Path, default=DEFAULT_SURFACE_ROOT)
    parser.add_argument("--color-min", type=float, default=0.0)
    parser.add_argument("--color-max", type=float, default=0.008)
    parser.add_argument("--no-download", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def case_short(case_id: str) -> str:
    return case_id.replace("case-", "").split("-")[0]


def output_path(out_dir: Path, aoa: int, case_id: str) -> Path:
    return out_dir / f"case_{case_short(case_id)}_aoa{aoa}_CfVec_top.png"


def tile_output_path(out_dir: Path, aoa: int, case_id: str) -> Path:
    return out_dir / "no_scalarbar" / f"case_{case_short(case_id)}_aoa{aoa}_CfVec_top.png"


def surface_case_dir(surface_root: Path, aoa: int, case_id: str) -> Path:
    return surface_root / f"aoa_{aoa}_{case_id}"


def iter_candidate_roots(extra_case_dir: Path | None = None) -> Iterable[tuple[Path, bool]]:
    if extra_case_dir is not None:
        yield extra_case_dir, True
    for root in SEARCH_ROOTS:
        path = REPO_ROOT / root
        if path.exists():
            yield path, False


def surface_number(path: Path) -> int | None:
    match = re.search(r"(?:surface|surfaces?)[_-]?([0-9]+)", path.name, flags=re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def timestep(path: Path) -> float:
    patterns = [
        r"(?:time|step|physical_step|t)[_-]?([0-9]+(?:\.[0-9]+)?)",
        r"_([0-9]{3,})(?=\.[^.]+$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, path.name, flags=re.IGNORECASE)
        if match:
            return float(match.group(1))
    return -1.0


def is_relevant_surface_file(path: Path) -> bool:
    if path.suffix.lower() not in READABLE_SUFFIXES:
        return False
    number = surface_number(path)
    return number in SURFACES


def find_surface_files(
    aoa: int, case_id: str, case_dir: Path | None = None
) -> tuple[list[Path], float | None, list[Path]]:
    del aoa
    candidates: list[Path] = []
    szplt: list[Path] = []
    for root, is_case_specific in iter_candidate_roots(case_dir):
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            text = str(path)
            if not is_case_specific and case_id not in text and case_short(case_id) not in text:
                continue
            if path.suffix.lower() in SZPLT_SUFFIXES:
                szplt.append(path)
            if is_relevant_surface_file(path):
                candidates.append(path)
    if not candidates:
        return [], None, szplt

    by_surface: dict[int, list[Path]] = {}
    for path in candidates:
        number = surface_number(path)
        if number in SURFACES:
            by_surface.setdefault(number, []).append(path)

    selected: list[Path] = []
    final_time = None
    for number in sorted(by_surface):
        paths = by_surface[number]
        max_time = max(timestep(path) for path in paths)
        best = sorted([path for path in paths if timestep(path) == max_time])[0]
        selected.append(best)
        final_time = max(max_time, final_time if final_time is not None else max_time)
    return selected, final_time, szplt


def extract_selected_members(tar_path: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, "r:gz") as archive:
        candidates = []
        szplt_members = []
        for member in archive.getmembers():
            name = Path(member.name)
            suffix = name.suffix.lower()
            if suffix in SZPLT_SUFFIXES:
                szplt_members.append(member.name)
            if suffix in READABLE_SUFFIXES and surface_number(name) in SURFACES:
                candidates.append(member)
        if not candidates and szplt_members:
            sample = ", ".join(szplt_members[:6])
            raise RuntimeError(
                f"surfaces archive contains Tecplot/SZL files, not ParaView VTU/VTP/PVD files: {sample}"
            )
        if not candidates:
            raise RuntimeError("surfaces archive did not contain surface_3/4/5/6 ParaView files")

        max_time_by_surface: dict[int, float] = {}
        for member in candidates:
            number = surface_number(Path(member.name))
            if number is None:
                continue
            max_time_by_surface[number] = max(
                max_time_by_surface.get(number, -1.0), timestep(Path(member.name))
            )
        members = [
            member
            for member in candidates
            if surface_number(Path(member.name)) in max_time_by_surface
            and timestep(Path(member.name))
            == max_time_by_surface[surface_number(Path(member.name))]
        ]
        archive.extractall(dest_dir, members=members, filter="data")


def download_surfaces(aoa: int, case_id: str, case_dir: Path, overwrite: bool) -> None:
    case_dir.mkdir(parents=True, exist_ok=True)
    tar_path = case_dir / "surfaces.tar.gz"
    if overwrite or not tar_path.exists():
        case = fl.Case.from_cloud(case_id)
        status = str(getattr(case, "status", ""))
        if "COMPLETED" not in status.upper():
            raise RuntimeError(f"case is not completed: {status}")
        case.results.download_file_by_name(
            "results/surfaces.tar.gz", to_file=str(tar_path), overwrite=overwrite
        )
    extract_dir = case_dir / "extracted"
    if overwrite and extract_dir.exists():
        shutil.rmtree(extract_dir)
    if not extract_dir.exists() or not any(extract_dir.rglob("*")):
        extract_selected_members(tar_path, extract_dir)
    print(f"Downloaded/extracted surfaces for AoA {aoa}: {case_dir}")


def find_paraview_command() -> list[str]:
    for exe in ["pvpython", "pvbatch"]:
        path = shutil.which(exe)
        if path:
            return [path]
    paraview = shutil.which("paraview")
    if paraview:
        bundled_dir = Path(paraview).resolve().parent
        for exe in ["pvpython", "pvbatch"]:
            candidate = bundled_dir / exe
            if candidate.exists():
                return [str(candidate)]
        return [paraview, "--mesa", "--backend", "swr", "--script"]
    raise RuntimeError("No pvpython, pvbatch, or paraview executable found on PATH.")


def render_case(
    aoa: int,
    case_id: str,
    files: list[Path],
    out_png: Path,
    color_min: float,
    color_max: float,
    *,
    show_scalar_bar: bool = True,
) -> dict:
    manifest_path = out_png.with_suffix(".manifest.json")
    report_path = out_png.with_suffix(".render_report.json")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "aoa": aoa,
        "case_id": case_id,
        "files": [str(path) for path in files],
        "output": str(out_png),
        "report": str(report_path),
        "color_min": color_min,
        "color_max": color_max,
        "image_size": [2000, 1300],
        "show_scalar_bar": show_scalar_bar,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    render_script = REPO_ROOT / "scripts" / "pv_render_cfvec_top.py"
    command = find_paraview_command()
    if command[-1] == "--script":
        cmd = [*command, str(render_script), "--", "--manifest", str(manifest_path)]
    else:
        cmd = [*command, str(render_script), "--manifest", str(manifest_path)]
    env = os.environ.copy()
    if env.get("QT_QPA_PLATFORM") == "offscreen":
        env.pop("QT_QPA_PLATFORM")
    proc = subprocess.run(cmd, cwd=REPO_ROOT, env=env, text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(
            "ParaView render failed\nSTDOUT:\n" + proc.stdout + "\nSTDERR:\n" + proc.stderr
        )
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    return report


def build_contact_sheet(
    tile_entries: list[dict], out_path: Path, color_min: float, color_max: float
) -> None:
    if not tile_entries:
        return
    entries_by_aoa = {entry["aoa"]: entry for entry in tile_entries}
    ordered_entries = [entries_by_aoa[aoa] for aoa in sorted(entries_by_aoa)]
    field_labels = [entry.get("field", "") for entry in ordered_entries if entry.get("field")]
    colorbar_title = field_labels[0] if field_labels else "CfVec"

    thumbs = []
    for entry in ordered_entries:
        image = Image.open(entry["tile_path"]).convert("RGB")
        image.thumbnail((570, 371))
        thumbs.append((entry, image.copy()))
    cols = 3
    rows = 2
    cell_w, cell_h = 640, 450
    colorbar_h = 120
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h + colorbar_h), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for idx, (entry, image) in enumerate(thumbs):
        col = idx % cols
        row = idx // cols
        x = col * cell_w + (cell_w - image.width) // 2
        y = row * cell_h + 46
        sheet.paste(image, (x, y))
        label = f"AoA {entry['aoa']}"
        text_x = col * cell_w + cell_w // 2 - 22
        draw.text((text_x, row * cell_h + 18), label, fill="black", font=font)

    colorbar_path = out_path.with_suffix(".colorbar.png")
    fig, ax = plt.subplots(figsize=(10, 1.35), dpi=180)
    cmap = plt.get_cmap("turbo")
    norm = mpl.colors.Normalize(vmin=color_min, vmax=color_max)
    cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation="horizontal")
    ticks = [0.0, 0.002, 0.004, 0.006, 0.008]
    cbar.set_ticks(ticks)
    cbar.set_ticklabels([f"{tick:.3f}" for tick in ticks])
    cbar.ax.tick_params(labelsize=12)
    cbar.set_label(colorbar_title, fontsize=14, labelpad=6)
    fig.tight_layout()
    fig.savefig(colorbar_path, transparent=False, facecolor="white")
    plt.close(fig)
    colorbar = Image.open(colorbar_path).convert("RGB")
    colorbar.thumbnail((900, 95))
    sheet.paste(colorbar, ((sheet.width - colorbar.width) // 2, rows * cell_h + 10))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def make_colorbar_image(
    path: Path, title: str, color_min: float, color_max: float, *, width: int = 1100
) -> None:
    fig, ax = plt.subplots(figsize=(width / 180, 1.25), dpi=180)
    cmap = plt.get_cmap("turbo")
    norm = mpl.colors.Normalize(vmin=color_min, vmax=color_max)
    cbar = mpl.colorbar.ColorbarBase(ax, cmap=cmap, norm=norm, orientation="horizontal")
    ticks = [0.0, 0.002, 0.004, 0.006, 0.008]
    cbar.set_ticks(ticks)
    cbar.set_ticklabels([f"{tick:.3f}" for tick in ticks])
    cbar.ax.tick_params(labelsize=14, pad=4)
    cbar.set_label(title, fontsize=16, labelpad=8)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, transparent=False, facecolor="white")
    plt.close(fig)


def compose_individual_with_colorbar(
    tile_path: Path,
    out_path: Path,
    title: str,
    color_min: float,
    color_max: float,
) -> None:
    base = Image.open(tile_path).convert("RGB")
    colorbar_path = out_path.with_suffix(".colorbar.png")
    make_colorbar_image(colorbar_path, title, color_min, color_max, width=1200)
    colorbar = Image.open(colorbar_path).convert("RGB")
    target_bar_width = int(base.width * 0.58)
    colorbar.thumbnail((target_bar_width, 150))

    bottom_pad = 38
    sheet = Image.new("RGB", (base.width, base.height + colorbar.height + bottom_pad), "white")
    sheet.paste(base, (0, 0))
    sheet.paste(colorbar, ((base.width - colorbar.width) // 2, base.height + 8))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def selected_cases(args: argparse.Namespace) -> dict[int, str]:
    cases = CASES.copy()
    if args.case_id:
        wanted = set(args.case_id)
        cases = {aoa: case_id for aoa, case_id in cases.items() if case_id in wanted}
    if args.aoa:
        wanted_aoas = set(args.aoa)
        cases = {aoa: case_id for aoa, case_id in cases.items() if aoa in wanted_aoas}
    return cases


def main() -> None:
    args = parse_args()
    out_dir = args.out_dir.expanduser()
    if not out_dir.is_absolute():
        out_dir = REPO_ROOT / out_dir
    surface_root = args.surface_root.expanduser()
    if not surface_root.is_absolute():
        surface_root = REPO_ROOT / surface_root
    out_dir.mkdir(parents=True, exist_ok=True)
    surface_root.mkdir(parents=True, exist_ok=True)

    rendered: list[Path] = []
    tile_entries: list[dict] = []
    statuses: list[dict] = []
    for aoa, case_id in selected_cases(args).items():
        out_png = output_path(out_dir, aoa, case_id)
        tile_png = tile_output_path(out_dir, aoa, case_id)
        if out_png.exists() and not args.overwrite:
            statuses.append(
                {
                    "aoa": aoa,
                    "case_id": case_id,
                    "status": "skipped_existing",
                    "output": str(out_png),
                }
            )
            print(f"AoA {aoa}: exists, skipping without --overwrite: {out_png}")
            rendered.append(out_png)
            if tile_png.exists():
                tile_entries.append({"aoa": aoa, "tile_path": tile_png, "field": ""})
            continue

        case_dir = surface_case_dir(surface_root, aoa, case_id)
        files, final_time, szplt = find_surface_files(aoa, case_id, case_dir)
        if not files and not args.no_download:
            try:
                download_surfaces(aoa, case_id, case_dir, args.overwrite)
            except Exception as exc:
                message = str(exc)
                statuses.append(
                    {
                        "aoa": aoa,
                        "case_id": case_id,
                        "status": "download_failed",
                        "message": message,
                    }
                )
                print(f"AoA {aoa}: download/extract failed: {message}")
                continue
            files, final_time, szplt = find_surface_files(aoa, case_id, case_dir / "extracted")
        if not files:
            message = "no ParaView-readable surface files found"
            if szplt:
                message += "; found SZL/Tecplot files instead: " + ", ".join(
                    str(path) for path in szplt[:6]
                )
            statuses.append(
                {"aoa": aoa, "case_id": case_id, "status": "missing_surfaces", "message": message}
            )
            print(f"AoA {aoa}: {message}")
            continue

        try:
            tile_report = render_case(
                aoa,
                case_id,
                files,
                tile_png,
                args.color_min,
                args.color_max,
                show_scalar_bar=False,
            )
            compose_individual_with_colorbar(
                tile_png,
                out_png,
                tile_report.get("field", "CfVec"),
                args.color_min,
                args.color_max,
            )
            report = {
                **tile_report,
                "show_scalar_bar": "matplotlib_postprocess",
                "colorbar_label_format": "%.3f",
                "colorbar_custom_labels": [0.0, 0.002, 0.004, 0.006, 0.008],
            }
            rendered.append(out_png)
            tile_entries.append(
                {"aoa": aoa, "tile_path": tile_png, "field": report.get("field", "")}
            )
            statuses.append(
                {
                    "aoa": aoa,
                    "case_id": case_id,
                    "status": "rendered",
                    "field": report.get("field", ""),
                    "colormap": report.get("colormap", ""),
                    "final_timestep": final_time,
                    "output": str(out_png),
                    "tile_output": str(tile_png),
                    "files": ";".join(str(path) for path in files),
                    "warnings": ";".join(report.get("warnings", [])),
                    "colorbar_label_format": report.get("colorbar_label_format", ""),
                    "colorbar_custom_labels": ";".join(
                        f"{value:.3f}" for value in report.get("colorbar_custom_labels", [])
                    ),
                    "colorbar_properties_applied": ";".join(
                        report.get("colorbar_properties_applied", [])
                    ),
                    "colorbar_properties_failed": ";".join(
                        report.get("colorbar_properties_failed", [])
                    ),
                }
            )
            print(f"AoA {aoa}: case {case_id}")
            print(f"  files used: {len(files)}")
            for path in files:
                print(f"    {path}")
            print(f"  selected final timestep: {final_time}")
            print(f"  color field: {report.get('field')} | colormap: {report.get('colormap')}")
            print(
                "  colorbar label format: "
                f"{report.get('colorbar_label_format')} | labels: "
                f"{report.get('colorbar_custom_labels')}"
            )
            print(f"  output: {out_png}")
            print(f"  no-scalar-bar tile: {tile_png}")
        except Exception as exc:
            statuses.append(
                {"aoa": aoa, "case_id": case_id, "status": "render_failed", "message": str(exc)}
            )
            print(f"AoA {aoa}: render failed: {exc}")

    contact_sheet = out_dir / "hrles_ddes_CfVec_top_views_contact_sheet.png"
    build_contact_sheet(tile_entries, contact_sheet, args.color_min, args.color_max)
    status_csv = out_dir / "render_status.csv"
    import pandas as pd

    pd.DataFrame(statuses).to_csv(status_csv, index=False)
    print()
    print(
        f"Rendered AoAs: {[row['aoa'] for row in statuses if row.get('status') in {'rendered', 'skipped_existing'}]}"
    )
    print(f"Contact sheet: {contact_sheet if rendered else '(not created; no images)'}")
    print(f"Status CSV: {status_csv}")


if __name__ == "__main__":
    main()
