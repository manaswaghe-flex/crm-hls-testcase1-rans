from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT


ROOT = REPO_ROOT
CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
DEFAULT_PLAN_PATH = OUTPUTS_DIR / "run_submission" / "icc_failed_case_continuation_plan.csv"

FIELDNAMES = [
    "case_name",
    "family",
    "grid_id",
    "aoa_deg",
    "mesh_path",
    "volume_mesh_id",
    "project_id",
    "case_id",
    "parent_case_id",
    "status",
]

BATCH_SUMMARY_FIELDS = [
    "source_plan_row",
    "family",
    "grid_id",
    "aoa_deg",
    "parent_case_name",
    "parent_case_id",
    "child_case_name",
    "child_case_id",
    "mesh_path",
    "volume_mesh_id",
    "project_id",
    "max_steps",
    "convergence_limiting_factor",
    "expected_force_csv",
    "expected_residual_csv",
    "status",
    "message",
]

BATCH_PLAN_REQUIRED_FIELDS = {
    "family",
    "grid_id",
    "aoa_deg",
    "current_best_case_name",
    "current_best_case_id",
    "action",
    "proposed_child_case_name",
    "proposed_child_run_steps",
    "convergence_limiting_factor",
    "mesh_path",
    "volume_mesh_id",
    "project_id",
}


@dataclass(frozen=True)
class ForkSpec:
    case_name: str
    family: int
    grid_id: str
    aoa: float
    mesh_path: str
    volume_mesh_id: str
    project_id: str
    parent_case_name: str
    parent_case_id: str
    convergence_limiting_factor: float
    max_steps: int
    volume_output: bool = False
    volume_output_name: str = "volume_outputs"
    slice_output_preset: str | None = None
    slice_output_name: str = "slice_outputs"
    force_new_case: bool = False
    source_plan_row: int | None = None


def format_number(value: float) -> int | float:
    return int(value) if value.is_integer() else value


def resolve_repo_path(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def load_registry() -> list[dict[str, str]]:
    if not CASE_REGISTRY_PATH.exists():
        return []

    with CASE_REGISTRY_PATH.open(newline="") as f:
        return list(csv.DictReader(f))


def append_registry(row: dict[str, Any]) -> bool:
    CASE_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)

    existing_rows = load_registry()
    if any(existing["case_id"] == row["case_id"] for existing in existing_rows):
        print(f"Registry already contains case_id {row['case_id']}. Skipping registry write.")
        return False

    if any(existing["case_name"] == row["case_name"] for existing in existing_rows):
        print(
            f"WARNING: Registry already contains case_name {row['case_name']}. Skipping registry write."
        )
        return False

    file_exists = CASE_REGISTRY_PATH.exists()
    with CASE_REGISTRY_PATH.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists:
            writer.writeheader()
        writer.writerow({field: row.get(field, "") for field in FIELDNAMES})

    return True


def print_submission_plan(spec: ForkSpec) -> None:
    print("Forked Flow360 case submission:")
    print(f"case_name: {spec.case_name}")
    print(f"family: {spec.family}")
    print(f"grid_id: {spec.grid_id}")
    print(f"aoa_deg: {format_number(spec.aoa)}")
    print(f"mesh_path: {spec.mesh_path}")
    print(f"volume_mesh_id: {spec.volume_mesh_id}")
    print(f"project_id: {spec.project_id}")
    print(f"parent_case_name: {spec.parent_case_name}")
    print(f"parent_case_id: {spec.parent_case_id}")
    print(f"convergence_limiting_factor: {spec.convergence_limiting_factor}")
    print(f"max_steps: {spec.max_steps}")
    print(f"volume_output: {spec.volume_output}")
    print(f"volume_output_name: {spec.volume_output_name}")
    print(f"slice_output_preset: {spec.slice_output_preset}")
    print(f"slice_output_name: {spec.slice_output_name}")
    print(f"force_new_case: {spec.force_new_case}")
    print(f"registry_path: {CASE_REGISTRY_PATH}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Submit one Flow360 continuation fork, or submit one family's independent "
            "continuations from a reviewed plan CSV. Cloud submission is disabled unless "
            "--submit is explicitly provided."
        )
    )
    parser.add_argument(
        "--plan-csv",
        type=Path,
        help=(
            "Batch mode: reviewed continuation plan CSV. Use with --family. "
            f"Current ICC plan: {DEFAULT_PLAN_PATH}"
        ),
    )
    parser.add_argument("--case-name")
    parser.add_argument("--family", type=int, required=True)
    parser.add_argument("--grid-id", dest="grid_id")
    parser.add_argument("--aoa", type=float)
    parser.add_argument("--mesh-path")
    parser.add_argument("--volume-mesh-id")
    parser.add_argument("--project-id")
    parser.add_argument("--parent-case-id")
    parser.add_argument(
        "--convergence-limiting-factor",
        type=float,
        help="Single-case mode setting. Batch mode reads this value from the plan CSV.",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        help="Single-case mode setting. Batch mode reads this value from the plan CSV.",
    )
    visualization_output = parser.add_mutually_exclusive_group()
    visualization_output.add_argument(
        "--volume-output",
        action="store_true",
        help=(
            "Single-case mode: clone the parent parameters and append final-step "
            "ParaView volume output containing Mach. Intended for short visualization forks."
        ),
    )
    parser.add_argument(
        "--volume-output-name",
        default="volume_outputs",
        help="Single-case VolumeOutput object name; useful for a controlled cloud retry.",
    )
    visualization_output.add_argument(
        "--slice-output-preset",
        choices=("aoa15-outboard-bracket2",),
        help=(
            "Single-case mode: clone the parent parameters and append final-step "
            "ParaView Mach slices at the three AoA 15 outboard-bracket-2 stations."
        ),
    )
    parser.add_argument(
        "--slice-output-name",
        default="slice_outputs",
        help="Single-case SliceOutput object name; useful for a controlled cloud retry.",
    )
    parser.add_argument(
        "--force-new-case",
        action="store_true",
        help="Single-case mode: force creation of a fresh Case resource after a cloud error.",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--submit", action="store_true")
    action.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--summary-csv",
        type=Path,
        help="Batch summary path. A family-specific default is used when omitted.",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Batch mode: stop after the first failed cloud submission. Default is to continue.",
    )
    return parser


def parse_args() -> argparse.Namespace:
    parser = build_parser()
    args = parser.parse_args()
    single_fields = {
        "--case-name": args.case_name,
        "--grid-id": args.grid_id,
        "--aoa": args.aoa,
        "--mesh-path": args.mesh_path,
        "--volume-mesh-id": args.volume_mesh_id,
        "--project-id": args.project_id,
        "--parent-case-id": args.parent_case_id,
        "--max-steps": args.max_steps,
    }

    if args.plan_csv is not None:
        conflicts = [name for name, value in single_fields.items() if value is not None]
        if args.convergence_limiting_factor is not None:
            conflicts.append("--convergence-limiting-factor")
        if args.volume_output:
            conflicts.append("--volume-output")
        if args.volume_output_name != "volume_outputs":
            conflicts.append("--volume-output-name")
        if args.slice_output_preset is not None:
            conflicts.append("--slice-output-preset")
        if args.slice_output_name != "slice_outputs":
            conflicts.append("--slice-output-name")
        if args.force_new_case:
            conflicts.append("--force-new-case")
        if conflicts:
            parser.error(
                "--plan-csv batch mode reads per-case settings from the plan; remove "
                + ", ".join(conflicts)
            )
    else:
        missing = [name for name, value in single_fields.items() if value is None]
        if missing:
            parser.error("single-case mode requires " + ", ".join(missing) + "; or use --plan-csv")
        if args.summary_csv is not None or args.stop_on_error:
            parser.error("--summary-csv and --stop-on-error are batch-mode options")

    return args


def single_spec_from_args(args: argparse.Namespace) -> ForkSpec:
    return ForkSpec(
        case_name=str(args.case_name),
        family=int(args.family),
        grid_id=str(args.grid_id),
        aoa=float(args.aoa),
        mesh_path=str(args.mesh_path),
        volume_mesh_id=str(args.volume_mesh_id),
        project_id=str(args.project_id),
        parent_case_name="",
        parent_case_id=str(args.parent_case_id),
        convergence_limiting_factor=(
            float(args.convergence_limiting_factor)
            if args.convergence_limiting_factor is not None
            else 0.25
        ),
        max_steps=int(args.max_steps),
        volume_output=bool(args.volume_output),
        volume_output_name=str(args.volume_output_name),
        slice_output_preset=args.slice_output_preset,
        slice_output_name=str(args.slice_output_name),
        force_new_case=bool(args.force_new_case),
    )


def same_number(left: object, right: object) -> bool:
    try:
        return abs(float(left) - float(right)) < 1.0e-9
    except (TypeError, ValueError):
        return False


def skipped_summary_row(
    source_plan_row: int,
    plan_row: dict[str, str],
    status: str,
    message: str,
) -> dict[str, object]:
    return {
        "source_plan_row": source_plan_row,
        "family": plan_row.get("family", ""),
        "grid_id": plan_row.get("grid_id", ""),
        "aoa_deg": plan_row.get("aoa_deg", ""),
        "parent_case_name": plan_row.get("current_best_case_name", ""),
        "parent_case_id": plan_row.get("current_best_case_id", ""),
        "child_case_name": plan_row.get("proposed_child_case_name", ""),
        "child_case_id": "",
        "mesh_path": plan_row.get("mesh_path", ""),
        "volume_mesh_id": plan_row.get("volume_mesh_id", ""),
        "project_id": plan_row.get("project_id", ""),
        "max_steps": plan_row.get("proposed_child_run_steps", ""),
        "convergence_limiting_factor": plan_row.get("convergence_limiting_factor", ""),
        "expected_force_csv": plan_row.get("expected_child_force_csv", ""),
        "expected_residual_csv": (
            f"outputs/convergence/csv/residuals/"
            f"{plan_row.get('proposed_child_case_name', '')}_nonlinear_residuals.csv"
        ),
        "status": status,
        "message": message,
    }


def load_batch_specs(
    plan_path: Path,
    family: int,
    registry_rows: list[dict[str, str]],
) -> tuple[list[ForkSpec], list[dict[str, object]]]:
    if not plan_path.exists():
        raise FileNotFoundError(f"Missing continuation plan: {plan_path}")
    with plan_path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        missing_fields = BATCH_PLAN_REQUIRED_FIELDS.difference(reader.fieldnames or [])
        if missing_fields:
            raise ValueError(f"{plan_path} is missing columns: {sorted(missing_fields)}")
        plan_rows = list(reader)

    registry_by_name = {row.get("case_name", ""): row for row in registry_rows}
    existing_names = set(registry_by_name)
    selected = [
        (row_number, row)
        for row_number, row in enumerate(plan_rows, start=2)
        if str(row.get("family", "")) == str(family)
        and str(row.get("action", "")).startswith("EXTEND")
    ]
    if not selected:
        raise ValueError(f"No EXTEND rows found for family {family} in {plan_path}")

    child_names = [row.get("proposed_child_case_name", "").strip() for _, row in selected]
    duplicates = sorted({name for name in child_names if name and child_names.count(name) > 1})
    if duplicates:
        raise ValueError("Duplicate child names in selected plan rows: " + ", ".join(duplicates))

    specs: list[ForkSpec] = []
    skipped: list[dict[str, object]] = []
    validation_errors: list[str] = []
    for row_number, row in selected:
        parent_name = row.get("current_best_case_name", "").strip()
        child_name = row.get("proposed_child_case_name", "").strip()
        parent = registry_by_name.get(parent_name)
        errors: list[str] = []
        if not child_name:
            errors.append("proposed child name is blank")
        if parent is None:
            errors.append(f"parent {parent_name!r} is missing from active registry")
        else:
            comparisons = [
                ("case_id", parent.get("case_id", ""), row.get("current_best_case_id", "")),
                ("family", parent.get("family", ""), row.get("family", "")),
                ("grid_id", parent.get("grid_id", ""), row.get("grid_id", "")),
                ("mesh_path", parent.get("mesh_path", ""), row.get("mesh_path", "")),
                ("volume_mesh_id", parent.get("volume_mesh_id", ""), row.get("volume_mesh_id", "")),
                ("project_id", parent.get("project_id", ""), row.get("project_id", "")),
            ]
            for field, registry_value, plan_value in comparisons:
                if str(registry_value) != str(plan_value):
                    errors.append(
                        f"{field} mismatch: registry={registry_value!r}, plan={plan_value!r}"
                    )
            if not same_number(parent.get("aoa_deg"), row.get("aoa_deg")):
                errors.append(
                    f"aoa_deg mismatch: registry={parent.get('aoa_deg')!r}, "
                    f"plan={row.get('aoa_deg')!r}"
                )
        try:
            max_steps = int(float(row.get("proposed_child_run_steps", "")))
            if max_steps <= 0:
                raise ValueError
        except (TypeError, ValueError):
            max_steps = 0
            errors.append("proposed_child_run_steps must be a positive integer")
        try:
            convergence_limiting_factor = float(row.get("convergence_limiting_factor", ""))
            if convergence_limiting_factor <= 0.0:
                raise ValueError
        except (TypeError, ValueError):
            convergence_limiting_factor = 0.0
            errors.append("convergence_limiting_factor must be positive")

        if errors:
            validation_errors.append(
                f"plan row {row_number} ({child_name or 'unnamed'}): " + "; ".join(errors)
            )
            continue
        if child_name in existing_names:
            skipped.append(
                skipped_summary_row(
                    row_number,
                    row,
                    "skipped-existing",
                    "child case name already exists in active registry",
                )
            )
            continue

        specs.append(
            ForkSpec(
                case_name=child_name,
                family=int(row["family"]),
                grid_id=row["grid_id"],
                aoa=float(row["aoa_deg"]),
                mesh_path=row["mesh_path"],
                volume_mesh_id=row["volume_mesh_id"],
                project_id=row["project_id"],
                parent_case_name=parent_name,
                parent_case_id=row["current_best_case_id"],
                convergence_limiting_factor=convergence_limiting_factor,
                max_steps=max_steps,
                volume_output=False,
                source_plan_row=row_number,
            )
        )

    if validation_errors:
        raise ValueError("Batch preflight failed:\n- " + "\n- ".join(validation_errors))
    return specs, skipped


def summary_row(
    spec: ForkSpec,
    status: str,
    message: str,
    child_case_id: str = "",
) -> dict[str, object]:
    return {
        "source_plan_row": spec.source_plan_row or "",
        "family": spec.family,
        "grid_id": spec.grid_id,
        "aoa_deg": format_number(spec.aoa),
        "parent_case_name": spec.parent_case_name,
        "parent_case_id": spec.parent_case_id,
        "child_case_name": spec.case_name,
        "child_case_id": child_case_id,
        "mesh_path": spec.mesh_path,
        "volume_mesh_id": spec.volume_mesh_id,
        "project_id": spec.project_id,
        "max_steps": spec.max_steps,
        "convergence_limiting_factor": spec.convergence_limiting_factor,
        "expected_force_csv": (f"outputs/convergence/csv/forces/{spec.case_name}_total_forces.csv"),
        "expected_residual_csv": (
            f"outputs/convergence/csv/residuals/" f"{spec.case_name}_nonlinear_residuals.csv"
        ),
        "status": status,
        "message": message,
    }


def default_batch_summary_path(family: int, submit: bool) -> Path:
    mode = "submission" if submit else "preflight"
    return OUTPUTS_DIR / "run_submission" / f"icc_failed_case_batch_{mode}_family{family}.csv"


def write_batch_summary(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=BATCH_SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerows(
            {field: row.get(field, "") for field in BATCH_SUMMARY_FIELDS} for row in rows
        )


def registry_row_for_case(spec: ForkSpec, case_id: str) -> dict[str, object]:
    return {
        "case_name": spec.case_name,
        "family": spec.family,
        "grid_id": spec.grid_id,
        "aoa_deg": format_number(spec.aoa),
        "mesh_path": spec.mesh_path,
        "volume_mesh_id": spec.volume_mesh_id,
        "project_id": spec.project_id,
        "case_id": case_id,
        "parent_case_id": spec.parent_case_id,
        "status": "submitted",
    }


def build_slice_output(spec: ForkSpec, fl: Any):
    if spec.slice_output_preset != "aoa15-outboard-bracket2":
        raise ValueError(f"Unsupported slice output preset: {spec.slice_output_preset!r}")
    slices = [
        fl.Slice(
            name="airfoil_section",
            origin=(60.0, 62.701, -0.5) * fl.u.inch,
            normal=(0.0, 1.0, 0.0),
        ),
        fl.Slice(
            name="leading_edge",
            origin=(49.0, 64.0, -1.8) * fl.u.inch,
            normal=(1.0, 0.0, 0.0),
        ),
        fl.Slice(
            name="bracket_cross_section",
            origin=(50.0, 64.0, -2.0) * fl.u.inch,
            normal=(0.0, 0.0, 1.0),
        ),
    ]
    return fl.SliceOutput(
        name=spec.slice_output_name,
        slices=slices,
        output_fields=["Mach"],
        output_format="paraview",
        frequency=-1,
    )


def submit_spec(
    spec: ForkSpec,
    fl: Any,
    build_params: Any,
    solver_version: str,
    volume_mesh_cache: dict[str, Any],
    project_cache: dict[str, Any],
) -> tuple[str, bool]:
    parent_case = fl.Case.from_cloud(spec.parent_case_id)

    if spec.volume_output or spec.slice_output_preset is not None:
        params = parent_case.params.model_copy(deep=True)
        params.time_stepping.max_steps = spec.max_steps
        params.time_stepping.CFL.convergence_limiting_factor = spec.convergence_limiting_factor
        if spec.volume_output:
            params.outputs = [
                output
                for output in params.outputs
                if getattr(output, "output_type", "") != "VolumeOutput"
            ]
            params.outputs.append(
                fl.VolumeOutput(
                    name=spec.volume_output_name,
                    output_fields=["Mach"],
                    output_format="paraview",
                    frequency=-1,
                )
            )
        else:
            params.outputs = [
                output
                for output in params.outputs
                if getattr(output, "output_type", "") != "SliceOutput"
            ]
            params.outputs.append(build_slice_output(spec, fl))
    else:
        volume_mesh = volume_mesh_cache.get(spec.volume_mesh_id)
        if volume_mesh is None:
            volume_mesh = fl.VolumeMesh.from_cloud(spec.volume_mesh_id)
            volume_mesh.wait()
            volume_mesh_cache[spec.volume_mesh_id] = volume_mesh

        params = build_params(
            spec.aoa,
            volume_mesh,
            spec.family,
            convergence_limiting_factor=spec.convergence_limiting_factor,
            max_steps=spec.max_steps,
        )

    project = project_cache.get(spec.project_id)
    if project is None:
        project = fl.Project.from_cloud(spec.project_id)
        project_cache[spec.project_id] = project

    case = project.run_case(
        params=params,
        name=spec.case_name,
        run_async=True,
        fork_from=parent_case,
        solver_version=solver_version,
        start_from="Case" if spec.force_new_case else None,
    )
    case_id = str(case.id)
    registry_written = append_registry(registry_row_for_case(spec, case_id))
    return case_id, registry_written


def run_single(args: argparse.Namespace) -> int:
    spec = single_spec_from_args(args)
    print_submission_plan(spec)
    existing_rows = load_registry()
    case_name_exists = any(row["case_name"] == spec.case_name for row in existing_rows)
    if case_name_exists:
        print(f"WARNING: Registry already contains case_name {spec.case_name}.")

    if not args.submit:
        print()
        print("Dry run only. No Flow360 case will be submitted and registry will not be written.")
        return 0
    if case_name_exists:
        print("Not submitting because this case_name is already registered.")
        return 0

    import flow360 as fl
    from operations.submit_cases import SOLVER_VERSION, build_params

    print()
    print(f"Submitting {spec.case_name} from parent {spec.parent_case_id}")
    case_id, registry_written = submit_spec(
        spec,
        fl,
        build_params,
        SOLVER_VERSION,
        volume_mesh_cache={},
        project_cache={},
    )
    print(f"Submitted case_id: {case_id}")
    if registry_written:
        print(f"Registry written/appended at {CASE_REGISTRY_PATH}")
    else:
        print("WARNING: case submitted but registry row was not written; record the case_id above.")
        return 1
    return 0


def run_batch(args: argparse.Namespace) -> int:
    plan_path = resolve_repo_path(args.plan_csv)
    summary_path = (
        resolve_repo_path(args.summary_csv)
        if args.summary_csv is not None
        else default_batch_summary_path(args.family, args.submit)
    )
    specs, skipped = load_batch_specs(plan_path, args.family, load_registry())
    print(f"Batch continuation plan: {plan_path}")
    print(f"Selected family: {args.family}")
    print(f"Ready continuation cases: {len(specs)}")
    print(f"Already registered children skipped: {len(skipped)}")
    for spec in specs:
        print(
            f"  {spec.case_name} <- {spec.parent_case_name} ({spec.parent_case_id}) | "
            f"grid={spec.grid_id} | AoA={format_number(spec.aoa)} | "
            f"steps={spec.max_steps} | CLF={spec.convergence_limiting_factor:g}"
        )

    summary_rows = list(skipped)
    if not args.submit:
        summary_rows.extend(
            summary_row(spec, "dry-run-ready", "validated; no cloud action performed")
            for spec in specs
        )
        write_batch_summary(summary_path, summary_rows)
        print()
        print("Batch dry run only. No Flow360 cases were submitted and registry was not written.")
        print(f"Preflight summary: {summary_path}")
        return 0

    import flow360 as fl
    from operations.submit_cases import SOLVER_VERSION, build_params

    volume_mesh_cache: dict[str, Any] = {}
    project_cache: dict[str, Any] = {}
    failures = 0
    submitted = 0
    for index, spec in enumerate(specs, start=1):
        print()
        print("=" * 100)
        print(
            f"Submitting family {args.family} continuation {index}/{len(specs)}: "
            f"{spec.case_name}"
        )
        print(f"Parent: {spec.parent_case_name} ({spec.parent_case_id})")
        print("=" * 100)
        try:
            case_id, registry_written = submit_spec(
                spec,
                fl,
                build_params,
                SOLVER_VERSION,
                volume_mesh_cache,
                project_cache,
            )
            submitted += 1
            if registry_written:
                status = "submitted"
                message = "submitted asynchronously and appended to active registry"
            else:
                status = "submitted-registry-write-skipped"
                message = "cloud submission succeeded but registry append was skipped"
                failures += 1
            summary_rows.append(summary_row(spec, status, message, case_id))
            print(f"Submitted {spec.case_name}: {case_id}")
        except Exception as exc:
            failures += 1
            message = f"{type(exc).__name__}: {exc}"
            summary_rows.append(summary_row(spec, "failed", message))
            print(f"WARNING: failed to submit {spec.case_name}: {message}")
            write_batch_summary(summary_path, summary_rows)
            if args.stop_on_error:
                print("Stopping because --stop-on-error was requested.")
                break
            continue
        write_batch_summary(summary_path, summary_rows)

    print()
    print("Batch submission summary")
    print(f"family: {args.family}")
    print(f"submitted cloud cases: {submitted}")
    print(f"skipped existing children: {len(skipped)}")
    print(f"failures or registry-write issues: {failures}")
    print(f"summary CSV: {summary_path}")
    return 1 if failures else 0


def main() -> int:
    args = parse_args()
    if args.plan_csv is not None:
        return run_batch(args)
    return run_single(args)


if __name__ == "__main__":
    raise SystemExit(main())
