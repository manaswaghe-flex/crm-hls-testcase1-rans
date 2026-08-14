import argparse
import copy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import flow360 as fl

try:
    import yaml
except ImportError as exc:
    raise SystemExit("Missing PyYAML. Install it with:\n" "python -m pip install pyyaml") from exc


HRLES_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = HRLES_ROOT / "config" / "flow360_cases.yaml"
DEFAULT_PARENT_SET = "hrles_ddes_meters_400tpc_3500steps"


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config file does not exist: {path}")
    with path.open("r") as f:
        data = yaml.safe_load(f) or {}
    return data


def save_yaml(path: Path, data: dict[str, Any]) -> None:
    with path.open("w") as f:
        yaml.safe_dump(data, f, sort_keys=False, default_flow_style=False)


def aoa_key(value: float | int | str) -> str:
    """Normalize 25.0 -> '25', 17.05 -> '17.05'."""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return str(value)
    if abs(x - round(x)) < 1e-12:
        return str(int(round(x)))
    return f"{x:g}"


def case_from_cloud(case_id: str):
    if hasattr(fl.Case, "from_cloud"):
        return fl.Case.from_cloud(case_id)
    return fl.Case(id=case_id)


def clone_params(params):
    if hasattr(params, "model_copy"):
        return params.model_copy(deep=True)
    return copy.deepcopy(params)


def get_case_status(case) -> str:
    status = getattr(case, "status", "")
    return str(status).lower()


def get_case_name(case) -> str:
    return str(getattr(case, "name", ""))


def get_existing_steps(params) -> int | None:
    try:
        return int(params.time_stepping.steps)
    except Exception:
        return None


def set_unsteady_steps(params, steps: int) -> None:
    if not hasattr(params, "time_stepping"):
        raise AttributeError("Parent params has no time_stepping field.")
    if not hasattr(params.time_stepping, "steps"):
        raise AttributeError("Parent params.time_stepping has no steps field.")
    params.time_stepping.steps = int(steps)


def set_step_size_seconds(params, step_size_s: float) -> None:
    if not hasattr(params, "time_stepping"):
        raise AttributeError("Parent params has no time_stepping field.")
    if not hasattr(params.time_stepping, "step_size"):
        raise AttributeError("Parent params.time_stepping has no step_size field.")
    params.time_stepping.step_size = float(step_size_s) * fl.u.s


def configure_outputs(
    params,
    output_format: str,
    surface_frequency: int | None,
) -> list[dict[str, Any]]:
    summaries = []
    for output in getattr(params, "outputs", []):
        output_type = type(output).__name__
        if output_format != "inherit" and hasattr(output, "output_format"):
            output.output_format = output_format
        if (
            surface_frequency is not None
            and output_type == "SurfaceOutput"
            and hasattr(output, "frequency")
        ):
            output.frequency = int(surface_frequency)
        summaries.append(
            {
                "type": output_type,
                "name": getattr(output, "name", None),
                "format": getattr(output, "output_format", None),
                "frequency": getattr(output, "frequency", None),
                "frequency_offset": getattr(output, "frequency_offset", None),
            }
        )
    return summaries


def get_configured_total_steps(
    cfg: dict[str, Any],
    case_set_name: str,
    visited: set[str] | None = None,
) -> int | None:
    """Return cumulative physical steps represented by a configured case set."""
    visited = set() if visited is None else set(visited)
    if case_set_name in visited:
        raise ValueError(f"Circular forked_from chain at case set: {case_set_name}")
    visited.add(case_set_name)

    case_set = cfg.get("case_sets", {}).get(case_set_name, {})
    if "total_steps" in case_set:
        return int(case_set["total_steps"])
    if "base_steps" in case_set:
        return int(case_set["base_steps"])

    parent_set_name = case_set.get("forked_from")
    extra_steps = case_set.get("extra_steps")
    if parent_set_name and extra_steps is not None:
        parent_total = get_configured_total_steps(cfg, parent_set_name, visited=visited)
        if parent_total is not None:
            return parent_total + int(extra_steps)
    return None


def ensure_child_set(
    cfg: dict[str, Any],
    child_set_name: str,
    parent_set_name: str,
    project_key: str,
    extra_steps: int,
    parent_total_steps: int | None,
    step_size_s: float | None,
    output_format: str,
    surface_frequency: int | None,
) -> dict[str, Any]:
    case_sets = cfg.setdefault("case_sets", {})
    if child_set_name not in case_sets:
        case_sets[child_set_name] = {
            "project": project_key,
            "description": f"Forked +{extra_steps} step continuation cases",
            "forked_from": parent_set_name,
            "extra_steps": int(extra_steps),
            "parent_total_steps": parent_total_steps,
            "total_steps": (
                parent_total_steps + int(extra_steps) if parent_total_steps is not None else None
            ),
            "step_size_s": step_size_s,
            "output_format": output_format,
            "surface_frequency": surface_frequency,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "case_ids": {},
        }
    case_sets[child_set_name].setdefault("case_ids", {})
    return case_sets[child_set_name]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Fork selected Flow360 HRLES/DDES AoA cases and run additional "
            "unsteady physical steps."
        )
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG),
        help="Path to YAML config.",
    )
    parser.add_argument(
        "--parent-set",
        default=DEFAULT_PARENT_SET,
        help="case_sets key containing parent case IDs.",
    )
    parser.add_argument(
        "--child-set",
        default=None,
        help=(
            "case_sets key where forked child IDs are written. "
            "Default: <parent-set>_plus_<extra_steps>steps"
        ),
    )
    parser.add_argument(
        "--aoa",
        nargs="+",
        required=True,
        help="AoA values to extend, e.g. --aoa 25 35",
    )
    parser.add_argument(
        "--extra-steps",
        type=int,
        required=True,
        help=(
            "Number of additional physical steps to run in the fork. "
            "Example: parent 3500 + extra 1500 gives 5000 total history conceptually."
        ),
    )
    parser.add_argument(
        "--step-size-seconds",
        type=float,
        default=None,
        help="Override the inherited physical step size in seconds.",
    )
    parser.add_argument(
        "--output-format",
        choices=["inherit", "paraview", "tecplot", "both"],
        default="inherit",
        help="Override every inherited field-output format.",
    )
    parser.add_argument(
        "--surface-frequency",
        type=int,
        default=None,
        help="Override SurfaceOutput cadence in physical steps.",
    )
    parser.add_argument(
        "--name-suffix",
        default="",
        help="Optional suffix appended to submitted case names.",
    )
    parser.add_argument(
        "--allow-incomplete-parent",
        action="store_true",
        help="Allow forking from parent cases that are not completed.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be submitted without submitting.",
    )
    parser.add_argument(
        "--no-update-yaml",
        action="store_true",
        help="Do not write child case IDs back to the YAML file.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Submit even if child case ID already exists in YAML.",
    )

    args = parser.parse_args()

    if args.extra_steps <= 0:
        parser.error("--extra-steps must be positive.")
    if args.step_size_seconds is not None and args.step_size_seconds <= 0:
        parser.error("--step-size-seconds must be positive.")
    if args.surface_frequency is not None and args.surface_frequency <= 0:
        parser.error("--surface-frequency must be positive.")

    config_path = Path(args.config)
    cfg = load_yaml(config_path)

    case_sets = cfg.get("case_sets", {})
    if args.parent_set not in case_sets:
        raise KeyError(f"Parent case set not found in YAML: {args.parent_set}")

    parent_set = case_sets[args.parent_set]
    project_key = parent_set["project"]

    projects = cfg.get("projects", {})
    if project_key not in projects:
        raise KeyError(f"Project key not found in YAML: {project_key}")

    project_info = projects[project_key]
    project_id = project_info["project_id"]
    mesh_id = project_info.get("mesh_id", "")

    child_set_name = (
        args.child_set if args.child_set else f"{args.parent_set}_plus_{args.extra_steps}steps"
    )
    configured_parent_total = get_configured_total_steps(cfg, args.parent_set)

    child_set = ensure_child_set(
        cfg=cfg,
        child_set_name=child_set_name,
        parent_set_name=args.parent_set,
        project_key=project_key,
        extra_steps=args.extra_steps,
        parent_total_steps=configured_parent_total,
        step_size_s=args.step_size_seconds,
        output_format=args.output_format,
        surface_frequency=args.surface_frequency,
    )

    print(f"Using config: {config_path}")
    print(f"Using project key: {project_key}")
    print(f"Using project ID: {project_id}")
    print(f"Expected mesh ID: {mesh_id}")
    print(f"Parent case set: {args.parent_set}")
    print(f"Child case set: {child_set_name}")
    print(f"Configured cumulative parent steps: {configured_parent_total}")
    print(f"Extra steps per fork: {args.extra_steps}")
    print(f"Step-size override [s]: {args.step_size_seconds}")
    print(f"Output-format override: {args.output_format}")
    print(f"Surface-output frequency: {args.surface_frequency}")
    print(f"Dry run: {args.dry_run}")

    project = fl.Project.from_cloud(project_id)
    cloud_case_names = {
        node.asset_name: node.asset_id
        for node in project.project_tree.nodes.values()
        if node.asset_type == "Case"
    }

    parent_case_ids = parent_set.get("case_ids", {})
    child_case_ids = child_set.setdefault("case_ids", {})

    submitted = []
    skipped = []

    for raw_aoa in args.aoa:
        key = aoa_key(raw_aoa)
        parent_id = parent_case_ids.get(key)

        if not parent_id:
            msg = f"AoA {key}: no parent case_id in YAML; skipping."
            print(msg)
            skipped.append((key, msg))
            continue

        existing_child = child_case_ids.get(key)
        if existing_child and not args.force:
            msg = (
                f"AoA {key}: child case already exists in YAML "
                f"({existing_child}); skipping. Use --force to submit anyway."
            )
            print(msg)
            skipped.append((key, msg))
            continue

        print(f"\nAoA {key}: parent case {parent_id}")
        parent_case = case_from_cloud(parent_id)

        status = get_case_status(parent_case)
        parent_name = get_case_name(parent_case)
        print(f"  Parent name: {parent_name}")
        print(f"  Parent status: {status}")

        if status and "complete" not in status and not args.allow_incomplete_parent:
            msg = (
                f"AoA {key}: parent status is '{status}', not completed; skipping. "
                f"Use --allow-incomplete-parent to override."
            )
            print(f"  {msg}")
            skipped.append((key, msg))
            continue

        params = clone_params(parent_case.params)

        parent_steps = get_existing_steps(params)
        set_unsteady_steps(params, args.extra_steps)
        if args.step_size_seconds is not None:
            set_step_size_seconds(params, args.step_size_seconds)
        output_summaries = configure_outputs(
            params,
            output_format=args.output_format,
            surface_frequency=args.surface_frequency,
        )

        conceptual_total = (
            configured_parent_total + args.extra_steps
            if configured_parent_total is not None
            else (parent_steps + args.extra_steps if parent_steps is not None else None)
        )

        suffix = f" {args.name_suffix.strip()}" if args.name_suffix.strip() else ""
        if conceptual_total is not None:
            name = (
                f"CRM-HLS HRLES DDES meters AoA {key} "
                f"fork +{args.extra_steps}steps total{conceptual_total}{suffix}"
            )
        else:
            name = f"CRM-HLS HRLES DDES meters AoA {key} " f"fork +{args.extra_steps}steps{suffix}"

        print(f"  Parent segment steps from params: {parent_steps}")
        print(f"  Configured cumulative parent steps: {configured_parent_total}")
        print(f"  Fork run steps: {args.extra_steps}")
        print(f"  Conceptual total from original: {conceptual_total}")
        print(f"  New case name: {name}")
        for output_summary in output_summaries:
            print(
                "  Output: "
                f"{output_summary['type']} "
                f"name={output_summary['name']} "
                f"format={output_summary['format']} "
                f"frequency={output_summary['frequency']} "
                f"offset={output_summary['frequency_offset']}"
            )

        existing_cloud_id = cloud_case_names.get(name)
        if existing_cloud_id and not args.force:
            msg = (
                f"AoA {key}: exact child case name already exists in project "
                f"({existing_cloud_id}); skipping. Use --force to submit anyway."
            )
            print(f"  {msg}")
            skipped.append((key, msg))
            continue

        if args.dry_run:
            submitted.append((key, parent_id, "<dry-run>"))
            continue

        child_case = project.run_case(
            params=params,
            name=name,
            fork_from=parent_case,
        )

        child_id = child_case.id
        print(f"  Submitted child case: {child_id}")
        cloud_case_names[name] = child_id

        submitted.append((key, parent_id, child_id))

        if not args.no_update_yaml:
            child_case_ids[key] = child_id
            child_set["last_updated_utc"] = datetime.now(timezone.utc).isoformat()
            save_yaml(config_path, cfg)
            print(f"  Updated YAML: {config_path}")

    print("\nSubmitted forks:")
    for key, parent_id, child_id in submitted:
        print(f"  AoA {key}: parent={parent_id} child={child_id}")

    print("\nSkipped:")
    for key, msg in skipped:
        print(f"  AoA {key}: {msg}")


if __name__ == "__main__":
    main()
