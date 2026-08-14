#!/usr/bin/env python3
"""Pull, validate, stitch, and plot best-available HRLES residual histories."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESULTS_DIR = REPO_ROOT / "results"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "outputs" / "hrles_residual_histories_best_available"
PROJECT_ID = "prj-28f73a2f-547a-4f1c-a9ae-b5391dd7c8a8"
AOAS = (10, 15, 20, 25, 30, 35)
STEPS_PER_CT = 400
FINAL_WINDOW_CT = 3.0

RESIDUALS = (
    ("0_cont", "continuity", "#0072B2"),
    ("1_momx", "x-momentum", "#D55E00"),
    ("2_momy", "y-momentum", "#009E73"),
    ("3_momz", "z-momentum", "#CC79A7"),
    ("4_energ", "energy", "#E69F00"),
    ("5_nuHat", "nuHat", "#6F4E7C"),
)


@dataclass(frozen=True)
class Segment:
    case_id: str
    expected_first_step: int
    expected_last_step: int
    relation: str


# These are the completed production chains used by the best-available force plots.
CASE_CHAINS: dict[int, tuple[Segment, ...]] = {
    10: (
        Segment("case-c86e7a6d-ef7f-4ab2-be63-80112449db5d", 0, 3499, "base"),
        Segment("case-a32c1629-8ef5-4240-95e3-0af9b7978ec1", 3500, 6999, "continuation"),
    ),
    15: (
        Segment("case-98b75fdf-f507-4b53-9efb-f626845458cf", 0, 3499, "base"),
        Segment("case-5d0216aa-ba18-49b5-b88e-ed061362aa1a", 3500, 6999, "continuation"),
    ),
    20: (
        Segment("case-fb985faf-696f-4c98-833b-6c771864760f", 0, 3499, "base"),
        Segment("case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8", 3500, 6999, "continuation"),
    ),
    25: (
        Segment("case-7c0813fb-8490-469a-a78e-f3cb4058b349", 0, 3499, "base"),
        Segment("case-e5835a3b-269f-4af2-91f2-e8daa320c253", 3500, 6999, "continuation"),
    ),
    30: (
        Segment("case-649f918f-11e0-459f-8ffb-e680662e68ce", 0, 3499, "base"),
        Segment("case-de1205d9-1f15-433c-a150-4d459e2e6c1e", 3500, 6999, "continuation"),
    ),
    35: (
        Segment("case-c458eba8-a86d-4861-acc9-8f7b95ae61c0", 0, 3499, "base"),
        Segment("case-93a84659-26fa-4d3b-9491-d563ab938598", 3500, 7999, "continuation"),
        Segment("case-8431ae18-88d3-45f3-a8c9-4672cae8a513", 8000, 12499, "continuation"),
    ),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--pull-missing",
        action="store_true",
        help="Read missing completed-case nonlinear residual tables from Flow360.",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Overwrite generated plots and tables."
    )
    parser.add_argument("--dpi", type=int, default=300)
    return parser.parse_args()


def result_path(results_dir: Path, aoa: int, case_id: str) -> Path:
    return results_dir / f"nonlinear_residuals_aoa_{aoa}_{case_id}.csv"


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    renamed = {column: str(column).strip().replace(" ", "_") for column in frame.columns}
    return frame.rename(columns=renamed)


def status_text(case: object) -> str:
    status = getattr(case, "status", "")
    return getattr(status, "name", str(status)).upper()


def pull_residuals(aoa: int, segment: Segment, path: Path) -> tuple[pd.DataFrame, str, str]:
    import flow360 as fl

    case = fl.Case.from_cloud(segment.case_id)
    status = status_text(case)
    if "COMPLETED" not in status:
        raise RuntimeError(f"{segment.case_id} is not completed (status={status})")
    cloud_project = str(getattr(case, "project_id", "") or "")
    if cloud_project and cloud_project != PROJECT_ID:
        raise RuntimeError(
            f"{segment.case_id} belongs to {cloud_project}, expected meter project {PROJECT_ID}"
        )
    frame = case.results.nonlinear_residuals.as_dataframe()
    if frame is None or frame.empty:
        raise RuntimeError(f"nonlinear residual table is empty for {segment.case_id}")
    frame = normalize_columns(frame.copy()).dropna(how="all")
    for column in ("aoa", "case_id", "case_name"):
        if column in frame:
            frame = frame.drop(columns=column)
    case_name = str(getattr(case, "name", ""))
    frame.insert(0, "aoa", aoa)
    frame.insert(1, "case_id", segment.case_id)
    frame.insert(2, "case_name", case_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return frame, status, case_name


def validate_segment(frame: pd.DataFrame, aoa: int, segment: Segment, path: Path) -> pd.DataFrame:
    frame = normalize_columns(frame.copy()).dropna(how="all")
    required = {"physical_step", "pseudo_step", *(column for column, _, _ in RESIDUALS)}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")
    for column in ("physical_step", "pseudo_step", *(column for column, _, _ in RESIDUALS)):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=list(required)).copy()
    frame["physical_step"] = frame["physical_step"].astype(int)
    frame["pseudo_step"] = frame["pseudo_step"].astype(int)
    if frame.empty:
        raise ValueError(f"No finite residual rows in {path}")
    if (frame[[column for column, _, _ in RESIDUALS]] <= 0).any().any():
        raise ValueError(
            f"Non-positive residual encountered in {path}; semilog plot would be invalid"
        )

    actual_steps = np.sort(frame["physical_step"].unique())
    expected_steps = np.arange(segment.expected_first_step, segment.expected_last_step + 1)
    if not np.array_equal(actual_steps, expected_steps):
        absent = np.setdiff1d(expected_steps, actual_steps)
        unexpected = np.setdiff1d(actual_steps, expected_steps)
        raise ValueError(
            f"{path} does not match expected steps {segment.expected_first_step}-"
            f"{segment.expected_last_step}; missing={absent[:8].tolist()}, "
            f"unexpected={unexpected[:8].tolist()}"
        )
    if frame.duplicated(["physical_step", "pseudo_step"]).any():
        raise ValueError(f"Duplicate physical_step/pseudo_step records in {path}")
    if "aoa" not in frame:
        frame.insert(0, "aoa", aoa)
    if "case_id" not in frame:
        frame.insert(1, "case_id", segment.case_id)
    if "case_name" not in frame:
        frame.insert(2, "case_name", "")
    return frame.sort_values(["physical_step", "pseudo_step"]).reset_index(drop=True)


def ranges(values: Iterable[int]) -> list[tuple[int, int]]:
    ordered = sorted(set(int(value) for value in values))
    if not ordered:
        return []
    result: list[tuple[int, int]] = []
    start = previous = ordered[0]
    for value in ordered[1:]:
        if value != previous + 1:
            result.append((start, previous))
            start = value
        previous = value
    result.append((start, previous))
    return result


def format_ranges(items: Iterable[tuple[int, int]]) -> str:
    return ";".join(str(start) if start == end else f"{start}-{end}" for start, end in items)


def build_endpoints(stitched: pd.DataFrame) -> pd.DataFrame:
    ordered = stitched.sort_values(["physical_step", "pseudo_step"])
    grouped = ordered.groupby("physical_step", sort=True)
    first = grouped.first()
    final = grouped.last()
    endpoints = pd.DataFrame(index=first.index)
    endpoints["physical_step"] = endpoints.index.astype(int)
    endpoints["convective_time_CT"] = endpoints["physical_step"] / STEPS_PER_CT
    endpoints["segment_index"] = final["segment_index"].astype(int)
    endpoints["case_id"] = final["case_id"].astype(str)
    endpoints["final_pseudo_step"] = final["pseudo_step"].astype(int)
    endpoints["exported_checkpoint_count"] = grouped.size().astype(int)
    for column, _, _ in RESIDUALS:
        initial_values = first[column].to_numpy(dtype=float)
        final_values = final[column].to_numpy(dtype=float)
        endpoints[f"{column}_initial"] = initial_values
        endpoints[f"{column}_final"] = final_values
        endpoints[f"{column}_reduction_orders"] = np.log10(initial_values / final_values)
    return endpoints.reset_index(drop=True)


def contiguous_blocks(frame: pd.DataFrame) -> list[pd.DataFrame]:
    if frame.empty:
        return []
    block_id = frame["physical_step"].diff().fillna(1).ne(1).cumsum()
    return [block for _, block in frame.groupby(block_id)]


def add_ct_axis(ax: plt.Axes) -> None:
    secondary = ax.secondary_xaxis(
        "top",
        functions=(lambda steps: steps / STEPS_PER_CT, lambda ct: ct * STEPS_PER_CT),
    )
    secondary.set_xlabel("Convective time [CT]")


def plot_aoa(
    endpoints: pd.DataFrame,
    aoa: int,
    expected_last_step: int,
    missing_ranges: list[tuple[int, int]],
    boundaries: list[int],
    output_path: Path,
    dpi: int,
) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(13.2, 8.6), sharex=True)
    final_window_start = max(0, expected_last_step + 1 - int(FINAL_WINDOW_CT * STEPS_PER_CT))

    for column, label, color in RESIDUALS:
        for block_index, block in enumerate(contiguous_blocks(endpoints)):
            line_label = label if block_index == 0 else "_nolegend_"
            axes[0].semilogy(
                block["physical_step"],
                block[f"{column}_final"],
                color=color,
                lw=0.8,
                alpha=0.88,
                label=line_label,
                rasterized=True,
            )
            axes[1].plot(
                block["physical_step"],
                block[f"{column}_reduction_orders"],
                color=color,
                lw=0.65,
                alpha=0.76,
                rasterized=True,
            )

    for ax in axes:
        ax.axvspan(0, STEPS_PER_CT - 1, color="#B8B8B8", alpha=0.16, zorder=0)
        ax.axvspan(final_window_start, expected_last_step, color="#F0C96A", alpha=0.20, zorder=0)
        for boundary in boundaries:
            ax.axvline(boundary, color="#444444", lw=1.0, ls=":")
        for first, last in missing_ranges:
            ax.axvspan(first, last, color="#D62728", alpha=0.14, hatch="//", zorder=0)
        ax.grid(True, alpha=0.24)

    axes[0].set_ylabel("Final exported nonlinear residual")
    axes[1].set_ylabel(r"Residual reduction, $\log_{10}(R_0/R_f)$")
    axes[1].set_xlabel("Cumulative physical time step")
    axes[1].axhline(0.0, color="#333333", lw=0.8, ls="--")
    axes[1].set_xlim(0, expected_last_step)
    add_ct_axis(axes[0])

    handles, labels = axes[0].get_legend_handles_labels()
    handles.extend(
        [
            Patch(facecolor="#B8B8B8", alpha=0.30, label="initialization (first 1 CT)"),
            Patch(facecolor="#F0C96A", alpha=0.35, label="final 3 CT"),
            Line2D([0], [0], color="#444444", lw=1.0, ls=":", label="continuation boundary"),
        ]
    )
    labels.extend(["initialization (first 1 CT)", "final 3 CT", "continuation boundary"])
    if missing_ranges:
        handles.append(
            Patch(facecolor="#D62728", alpha=0.20, hatch="//", label="missing residual data")
        )
        labels.append("missing residual data")
    fig.legend(handles, labels, loc="center left", bbox_to_anchor=(0.805, 0.56), fontsize=9)

    coverage_text = (
        "complete from step 0" if not missing_ranges else f"missing {format_ranges(missing_ranges)}"
    )
    fig.suptitle(
        f"CRM-HLS HRLES/DDES AoA {aoa}: nonlinear residual history\n"
        f"Physical steps 0-{expected_last_step} ({(expected_last_step + 1) / STEPS_PER_CT:.2f} CT); {coverage_text}",
        fontsize=15,
        y=0.985,
    )
    fig.text(
        0.5,
        0.012,
        "Each physical step resets the nonlinear solve. The upper panel uses the final exported checkpoint; "
        "the lower panel compares the initial and final exported checkpoints.\n"
        "Flow360 exports sparse checkpoints, not every inner pseudo-iteration.",
        ha="center",
        fontsize=9.2,
        color="#333333",
    )
    fig.tight_layout(rect=(0.04, 0.065, 0.80, 0.92))
    fig.savefig(output_path, dpi=dpi, facecolor="white")
    fig.savefig(output_path.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)


def plot_contact_sheet(
    all_endpoints: dict[int, pd.DataFrame],
    coverage_rows: list[dict[str, object]],
    output_path: Path,
    dpi: int,
) -> None:
    coverage = {int(row["aoa_deg"]): row for row in coverage_rows}
    fig, axes = plt.subplots(2, 3, figsize=(17.0, 9.2), sharey=False)
    for ax, aoa in zip(axes.flat, AOAS):
        endpoints = all_endpoints.get(aoa, pd.DataFrame())
        for column, label, color in RESIDUALS:
            for block_index, block in enumerate(contiguous_blocks(endpoints)):
                ax.semilogy(
                    block["physical_step"],
                    block[f"{column}_final"],
                    color=color,
                    lw=0.65,
                    alpha=0.85,
                    label=label if aoa == 10 and block_index == 0 else "_nolegend_",
                    rasterized=True,
                )
        row = coverage[aoa]
        expected_last = int(row["expected_last_step"])
        for boundary in CASE_CHAINS[aoa][1:]:
            ax.axvline(boundary.expected_first_step, color="#555555", lw=0.8, ls=":")
        for first, last in ranges(
            set(range(expected_last + 1))
            - set(endpoints.get("physical_step", pd.Series(dtype=int)).astype(int))
        ):
            ax.axvspan(first, last, color="#D62728", alpha=0.12, hatch="//")
        ax.set_xlim(0, expected_last)
        ax.set_title(f"AoA {aoa} deg")
        ax.set_xlabel("Physical step")
        ax.set_ylabel("Final residual")
        ax.grid(True, alpha=0.22)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="center left", bbox_to_anchor=(0.84, 0.5), fontsize=10)
    fig.suptitle("CRM-HLS HRLES/DDES nonlinear residual endpoints: all AoA", fontsize=17)
    fig.text(
        0.5,
        0.015,
        "Final exported nonlinear residual at each physical step; dotted lines mark verified continuation boundaries.",
        ha="center",
        fontsize=9.5,
    )
    fig.tight_layout(rect=(0.035, 0.045, 0.83, 0.94))
    fig.savefig(output_path, dpi=dpi, facecolor="white")
    fig.savefig(output_path.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_readme(output_dir: Path, coverage_rows: list[dict[str, object]]) -> None:
    lines = [
        "# Best-Available HRLES Residual Histories",
        "",
        "These figures use the same completed production case chains as the best-available HRLES force-history plots.",
        "Residual rows are stitched by their cumulative `physical_step`; every segment is checked against its exact",
        "expected step range before it is accepted. No pending production extension or time-step-study branch is used.",
        "",
        "For a time-accurate calculation, the nonlinear solve restarts at each physical step. The upper panel therefore",
        "shows the final exported residual checkpoint at each physical step, while the lower panel shows the residual",
        "reduction from the initial to final exported checkpoint. These exports contain sparse checkpoints rather than",
        "every inner pseudo-iteration, so they support an endpoint-convergence assessment but not a complete inner trace.",
        "",
        "| AoA | Expected steps | Observed steps | Starts at 0 | Continuous | Missing ranges | Cases |",
        "| ---: | ---: | ---: | :---: | :---: | --- | --- |",
    ]
    for row in coverage_rows:
        cases = str(row["selected_case_ids"]).replace(";", "<br>")
        lines.append(
            f"| {row['aoa_deg']} | {row['expected_physical_steps']} | {row['observed_physical_steps']} | "
            f"{row['starts_at_zero']} | {row['continuous_coverage']} | {row['missing_ranges'] or 'none'} | `{cases}` |"
        )
    lines.extend(
        [
            "",
            "`coverage.csv` is the machine-readable answer to whether every AoA begins at iteration 0.",
            "`segment_manifest.csv` records every source case, local CSV, row count, and validation result.",
            "",
        ]
    )
    (output_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    args = parse_args()
    results_dir = args.results_dir.resolve()
    output_dir = args.output_dir.resolve()
    csv_dir = output_dir / "csv"
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_dir.mkdir(parents=True, exist_ok=True)

    segment_rows: list[dict[str, object]] = []
    coverage_rows: list[dict[str, object]] = []
    all_endpoints: dict[int, pd.DataFrame] = {}

    for aoa in AOAS:
        valid_segments: list[pd.DataFrame] = []
        chain = CASE_CHAINS[aoa]
        for segment_index, segment in enumerate(chain):
            path = result_path(results_dir, aoa, segment.case_id)
            pulled_now = False
            cloud_status = "not_queried"
            case_name = ""
            error = ""
            try:
                if path.is_file():
                    raw = pd.read_csv(path)
                    case_name = str(raw.get("case_name", pd.Series([""])).iloc[0])
                elif args.pull_missing:
                    print(f"Pulling AoA {aoa} residuals: {segment.case_id}")
                    raw, cloud_status, case_name = pull_residuals(aoa, segment, path)
                    pulled_now = True
                else:
                    raise FileNotFoundError(f"missing local file: {path}")
                frame = validate_segment(raw, aoa, segment, path)
                frame["segment_index"] = segment_index
                frame["segment_relation"] = segment.relation
                valid_segments.append(frame)
                validation_status = "PASS"
                print(
                    f"AoA {aoa}: {segment.case_id} rows={len(frame):,}, "
                    f"steps={frame['physical_step'].min()}-{frame['physical_step'].max()} PASS"
                )
            except Exception as exc:
                validation_status = "UNAVAILABLE"
                error = str(exc)
                print(f"WARNING AoA {aoa} {segment.case_id}: {error}")

            segment_rows.append(
                {
                    "aoa_deg": aoa,
                    "segment_index": segment_index,
                    "relation": segment.relation,
                    "case_id": segment.case_id,
                    "case_name": case_name,
                    "cloud_status": cloud_status,
                    "expected_first_step": segment.expected_first_step,
                    "expected_last_step": segment.expected_last_step,
                    "source_csv": str(path.relative_to(REPO_ROOT)),
                    "source_exists": path.is_file(),
                    "pulled_now": pulled_now,
                    "validation_status": validation_status,
                    "message": error,
                }
            )

        if valid_segments:
            stitched = pd.concat(valid_segments, ignore_index=True).sort_values(
                ["physical_step", "pseudo_step", "segment_index"]
            )
            if stitched.duplicated(["physical_step", "pseudo_step"]).any():
                raise ValueError(f"AoA {aoa}: overlapping case segments after stitching")
        else:
            stitched = pd.DataFrame(columns=["physical_step", "pseudo_step"])

        expected_last = chain[-1].expected_last_step
        expected_steps = set(range(expected_last + 1))
        observed_steps = set(stitched["physical_step"].astype(int)) if not stitched.empty else set()
        missing = ranges(expected_steps - observed_steps)
        starts_at_zero = 0 in observed_steps
        continuous = not missing and len(observed_steps) == expected_last + 1
        selected_ids = ";".join(
            segment.case_id
            for segment, row in zip(chain, segment_rows[-len(chain) :])
            if row["validation_status"] == "PASS"
        )

        if not stitched.empty:
            stitched_path = csv_dir / f"hrles_aoa{aoa}_stitched_nonlinear_residuals.csv"
            stitched.to_csv(stitched_path, index=False)
            endpoints = build_endpoints(stitched)
            endpoint_path = csv_dir / f"hrles_aoa{aoa}_residual_endpoints.csv"
            endpoints.to_csv(endpoint_path, index=False)
        else:
            endpoints = pd.DataFrame()
            stitched_path = csv_dir / f"hrles_aoa{aoa}_stitched_nonlinear_residuals.csv"
            endpoint_path = csv_dir / f"hrles_aoa{aoa}_residual_endpoints.csv"
        all_endpoints[aoa] = endpoints

        output_path = output_dir / f"tc1_hrles_aoa{aoa}_nonlinear_residuals_vs_physical_step.png"
        if output_path.exists() and not args.overwrite:
            raise FileExistsError(f"Output exists; pass --overwrite: {output_path}")
        if not endpoints.empty:
            plot_aoa(
                endpoints,
                aoa,
                expected_last,
                missing,
                [segment.expected_first_step for segment in chain[1:]],
                output_path,
                args.dpi,
            )

        coverage_rows.append(
            {
                "aoa_deg": aoa,
                "expected_first_step": 0,
                "expected_last_step": expected_last,
                "expected_physical_steps": expected_last + 1,
                "observed_first_step": int(min(observed_steps)) if observed_steps else "",
                "observed_last_step": int(max(observed_steps)) if observed_steps else "",
                "observed_physical_steps": len(observed_steps),
                "starts_at_zero": starts_at_zero,
                "continuous_coverage": continuous,
                "missing_ranges": format_ranges(missing),
                "continuation_boundaries": ";".join(
                    str(segment.expected_first_step) for segment in chain[1:]
                ),
                "selected_case_ids": selected_ids,
                "stitched_csv": (
                    str(stitched_path.relative_to(REPO_ROOT)) if not stitched.empty else ""
                ),
                "endpoint_csv": (
                    str(endpoint_path.relative_to(REPO_ROOT)) if not endpoints.empty else ""
                ),
                "output_png": (
                    str(output_path.relative_to(REPO_ROOT)) if not endpoints.empty else ""
                ),
            }
        )

    coverage_path = output_dir / "coverage.csv"
    segment_path = output_dir / "segment_manifest.csv"
    write_csv(coverage_path, coverage_rows)
    write_csv(segment_path, segment_rows)
    write_readme(output_dir, coverage_rows)

    contact_path = output_dir / "tc1_hrles_all_aoa_nonlinear_residual_endpoints.png"
    if contact_path.exists() and not args.overwrite:
        raise FileExistsError(f"Output exists; pass --overwrite: {contact_path}")
    if any(not frame.empty for frame in all_endpoints.values()):
        plot_contact_sheet(all_endpoints, coverage_rows, contact_path, args.dpi)

    complete_aoas = [int(row["aoa_deg"]) for row in coverage_rows if row["continuous_coverage"]]
    incomplete_aoas = [
        int(row["aoa_deg"]) for row in coverage_rows if not row["continuous_coverage"]
    ]
    print(f"Complete step-0 coverage: {complete_aoas}")
    print(f"Missing or gapped coverage: {incomplete_aoas}")
    print(f"Coverage manifest: {coverage_path}")
    print(f"Segment manifest: {segment_path}")
    print(f"Output directory: {output_dir}")


if __name__ == "__main__":
    main()
