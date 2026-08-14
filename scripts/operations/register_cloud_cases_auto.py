from __future__ import annotations

import argparse
import csv
import re
from collections.abc import Iterable
from pathlib import Path
import sys
from typing import Any


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, REPO_ROOT

ROOT = REPO_ROOT
CASE_REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"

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

CASE_NAME_RE = re.compile(
    r"^tc1_f(?P<family>\d+)_(?P<grid_id>.+?)_aoa(?P<aoa>-?\d+(?:[p.]\d+)?)" r"(?:_|$).*"
)

EXPLICIT_LISTING_PATHS = [
    "case.ListCases",
    "case.list_cases",
    "Case.list",
    "Case.list_cases",
]

EXPLICIT_PROJECT_LISTING_PATHS = [
    "Project.list",
    "Project.list_projects",
    "project.ListProjects",
    "project.list_projects",
]

PROJECT_LISTING_NAMES = [
    "cases",
    "case_list",
    "caseList",
    "get_cases",
    "list_cases",
    "listCases",
    "search_cases",
    "searchCases",
    "get_case_list",
    "getCaseList",
]


def warn(message: str) -> None:
    print(f"WARNING: {message}")


def split_cli_values(values: Any) -> list[str]:
    if not values:
        return []

    raw_values = []
    if isinstance(values, (str, int, float)):
        raw_values.append(values)
    else:
        for value in values:
            if isinstance(value, (list, tuple, set)):
                raw_values.extend(value)
            else:
                raw_values.append(value)

    split = []
    for value in raw_values:
        split.extend(part.strip() for part in str(value).split(","))
    return [value for value in split if value]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Discover visible Flow360 cloud cases by name and register missing rows "
            "in data/processed/case_registry.csv."
        )
    )
    parser.add_argument(
        "--case-name", action="append", help="Exact cloud case name. Can be repeated."
    )
    parser.add_argument(
        "--case-name-contains",
        action="append",
        metavar="TEXT",
        help="Substring to match in cloud case names. Can be repeated.",
    )
    parser.add_argument(
        "--case-name-regex",
        action="append",
        metavar="REGEX",
        help="Regular expression to match cloud case names. Can be repeated.",
    )
    parser.add_argument(
        "--family", type=int, help="Family number. If omitted, parse from case name."
    )
    parser.add_argument("--grid-id", help="Grid ID. If omitted, parse from case name.")
    parser.add_argument(
        "--aoa", type=float, help="AoA in degrees. If omitted, parse from case name."
    )
    parser.add_argument(
        "--project-id",
        action="append",
        help="Project ID to search if global project discovery is unavailable. Can be repeated.",
    )
    parser.add_argument(
        "--case-id",
        action="append",
        help="Exact Flow360 case ID to load if listing APIs are unavailable. Can be repeated.",
    )
    parser.add_argument(
        "--mesh-path", help="Mesh path. If omitted, infer from matching family/grid registry rows."
    )
    parser.add_argument(
        "--volume-mesh-id",
        help="Volume mesh ID. If omitted, infer from matching family/grid registry rows.",
    )
    parser.add_argument(
        "--parent-case-id", default="", help="Override parent case ID for registered rows."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Print rows without modifying case_registry.csv."
    )
    parser.add_argument(
        "--overwrite-existing",
        action="store_true",
        help="Replace an existing row with the same case_name when case_id is not already present.",
    )
    return parser.parse_args()


def load_registry() -> list[dict[str, str]]:
    if not CASE_REGISTRY_PATH.exists():
        return []

    with CASE_REGISTRY_PATH.open(newline="") as f:
        return list(csv.DictReader(f))


def write_registry(rows: list[dict[str, Any]]) -> None:
    CASE_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CASE_REGISTRY_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in FIELDNAMES})


def append_registry(rows: list[dict[str, Any]]) -> None:
    CASE_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    file_exists = CASE_REGISTRY_PATH.exists()
    with CASE_REGISTRY_PATH.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists:
            writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in FIELDNAMES})


def scalar_to_string(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    return "" if text == "None" else text


def format_number(value: float | int | str) -> int | float | str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value
    return int(number) if number.is_integer() else number


def parse_case_name(case_name: str) -> dict[str, Any] | None:
    match = CASE_NAME_RE.match(case_name)
    if not match:
        return None

    aoa_text = match.group("aoa").replace("p", ".")
    try:
        aoa: float | str = float(aoa_text)
    except ValueError:
        aoa = aoa_text

    return {
        "family": match.group("family"),
        "grid_id": match.group("grid_id"),
        "aoa_deg": format_number(aoa),
    }


def aoa_matches(left: Any, right: Any) -> bool:
    try:
        return abs(float(left) - float(right)) < 1.0e-9
    except (TypeError, ValueError):
        return str(left) == str(right)


def case_name_passes_user_metadata_filters(
    case_name: str,
    parsed: dict[str, Any] | None,
    args: argparse.Namespace,
) -> bool:
    if parsed is None:
        return True

    if args.family is not None and str(parsed["family"]) != str(args.family):
        return False
    if args.grid_id is not None and str(parsed["grid_id"]) != str(args.grid_id):
        return False
    if args.aoa is not None and not aoa_matches(parsed["aoa_deg"], args.aoa):
        return False
    return True


def dict_get_case_insensitive(mapping: dict[Any, Any], names: list[str]) -> Any:
    for name in names:
        if name in mapping:
            return mapping[name]

    lowered = {str(key).lower(): value for key, value in mapping.items()}
    for name in names:
        value = lowered.get(name.lower())
        if value is not None:
            return value
    return None


def object_get_case_insensitive(obj: Any, names: list[str]) -> Any:
    if isinstance(obj, dict):
        return dict_get_case_insensitive(obj, names)

    for name in names:
        try:
            value = getattr(obj, name)
        except Exception:
            continue
        if value is not None:
            return value

    try:
        attrs = dir(obj)
    except Exception:
        return None

    lower_to_attr = {attr.lower(): attr for attr in attrs}
    for name in names:
        attr = lower_to_attr.get(name.lower())
        if attr is None:
            continue
        try:
            value = getattr(obj, attr)
        except Exception:
            continue
        if value is not None:
            return value

    return None


def model_to_mapping(obj: Any) -> dict[str, Any] | None:
    if isinstance(obj, dict):
        return obj

    for method_name in ("model_dump", "dict"):
        method = getattr(obj, method_name, None)
        if not callable(method):
            continue
        try:
            data = method()
        except Exception:
            continue
        if isinstance(data, dict):
            return data

    return None


def candidate_metadata_sources(raw_case: Any) -> list[Any]:
    sources = []
    primary_case = raw_case

    if isinstance(raw_case, dict) and "__raw_case" in raw_case:
        primary_case = raw_case["__raw_case"]
        sources.append(primary_case)
        sources.append(raw_case)
    else:
        sources.append(raw_case)

    for attr in ("info", "metadata", "caseInfo", "case_info"):
        try:
            value = getattr(primary_case, attr)
        except Exception:
            continue
        if value is not None:
            sources.append(value)

    mapping = model_to_mapping(primary_case)
    if mapping is not None:
        sources.append(mapping)

    return sources


def case_metadata_value(raw_case: Any, names: list[str]) -> Any:
    for source in candidate_metadata_sources(raw_case):
        value = object_get_case_insensitive(source, names)
        if value is not None and scalar_to_string(value):
            return value
    return None


def extract_cloud_case_metadata(raw_case: Any) -> dict[str, str]:
    if isinstance(raw_case, str):
        return {"case_id": raw_case}

    return {
        "case_id": scalar_to_string(
            case_metadata_value(raw_case, ["id", "case_id", "caseId", "caseID"])
        ),
        "case_name": scalar_to_string(
            case_metadata_value(raw_case, ["name", "case_name", "caseName"])
        ),
        "project_id": scalar_to_string(
            case_metadata_value(
                raw_case,
                ["projectId", "project_id", "projectID", "__project_id"],
            )
        ),
        "parent_case_id": scalar_to_string(
            case_metadata_value(
                raw_case,
                ["parent_case_id", "parent_id", "caseParentId", "parentId", "parentCaseId"],
            )
        ),
        "status": scalar_to_string(
            case_metadata_value(raw_case, ["caseStatus", "status", "combinedStatus"])
        ),
    }


def get_path(root: Any, path: str) -> Any | None:
    current = root
    for part in path.split("."):
        try:
            current = getattr(current, part)
        except Exception:
            return None
    return current


def normalize_listing_result(result: Any) -> list[Any]:
    if result is None:
        return []

    as_dataframe = getattr(result, "as_dataframe", None)
    if callable(as_dataframe):
        try:
            dataframe = as_dataframe()
            to_dict = getattr(dataframe, "to_dict", None)
            if callable(to_dict):
                return list(to_dict(orient="records"))
        except Exception:
            pass

    if isinstance(result, dict):
        for key in ("cases", "items", "data", "results", "resources"):
            value = result.get(key)
            if value is not None:
                return normalize_listing_result(value)
        return [result]

    mapping = model_to_mapping(result)
    if mapping is not None and mapping is not result:
        for key in ("cases", "items", "data", "results", "resources"):
            value = mapping.get(key)
            if value is not None:
                return normalize_listing_result(value)
        if any(key in mapping for key in ("id", "caseId", "case_id", "name", "caseName")):
            return [mapping]

    if isinstance(result, Iterable) and not isinstance(result, (str, bytes)):
        return list(result)

    return [result]


def obvious_case_listing_method(name: str, owner_label: str) -> bool:
    lower = name.lower()
    if lower.startswith("_"):
        return False
    if lower in {"from_cloud", "is_cloud_resource"}:
        return False
    if owner_label == "fl.Case" and lower in {"list", "list_cases", "search", "search_cases"}:
        return True
    return "case" in lower and any(token in lower for token in ("list", "search", "find", "get"))


def discovered_listing_candidates(fl_module: Any) -> list[tuple[str, Any]]:
    candidates: list[tuple[str, Any]] = []

    for path in EXPLICIT_LISTING_PATHS:
        value = get_path(fl_module, path)
        if value is not None:
            candidates.append((f"fl.{path}()", value))

    owners = [("fl", fl_module)]
    case_module = getattr(fl_module, "case", None)
    if case_module is not None:
        owners.append(("fl.case", case_module))
    case_class = getattr(fl_module, "Case", None)
    if case_class is not None:
        owners.append(("fl.Case", case_class))

    seen = {label for label, _ in candidates}
    for owner_label, owner in owners:
        try:
            names = dir(owner)
        except Exception:
            continue
        for name in names:
            if not obvious_case_listing_method(name, owner_label):
                continue
            label = f"{owner_label}.{name}()"
            if label in seen:
                continue
            try:
                value = getattr(owner, name)
            except Exception:
                continue
            candidates.append((label, value))
            seen.add(label)

    return candidates


def list_global_cloud_cases(fl_module: Any) -> tuple[list[Any] | None, str | None, list[str]]:
    failures = []
    for label, candidate in discovered_listing_candidates(fl_module):
        if not callable(candidate):
            continue

        try:
            result = candidate()
        except Exception as exc:
            failures.append(f"{label}: {type(exc).__name__}: {exc}")
            continue

        try:
            records = normalize_listing_result(result)
        except Exception as exc:
            failures.append(f"{label}: could not normalize result: {type(exc).__name__}: {exc}")
            continue

        return records, label, failures

    return None, None, failures


def obvious_global_project_listing_method(name: str, owner_label: str) -> bool:
    lower = name.lower()
    if lower.startswith("_"):
        return False
    if lower in {"from_cloud", "is_cloud_resource"}:
        return False
    if owner_label == "fl.Project" and lower in {
        "list",
        "list_projects",
        "search",
        "search_projects",
    }:
        return True
    return "project" in lower and any(token in lower for token in ("list", "search", "find", "get"))


def discovered_global_project_listing_candidates(fl_module: Any) -> list[tuple[str, Any]]:
    candidates: list[tuple[str, Any]] = []

    for path in EXPLICIT_PROJECT_LISTING_PATHS:
        value = get_path(fl_module, path)
        if value is not None:
            candidates.append((f"fl.{path}()", value))

    owners = [("fl", fl_module)]
    project_module = getattr(fl_module, "project", None)
    if project_module is not None:
        owners.append(("fl.project", project_module))
    project_class = getattr(fl_module, "Project", None)
    if project_class is not None:
        owners.append(("fl.Project", project_class))

    seen = {label for label, _ in candidates}
    for owner_label, owner in owners:
        try:
            names = dir(owner)
        except Exception:
            continue
        for name in names:
            if not obvious_global_project_listing_method(name, owner_label):
                continue
            label = f"{owner_label}.{name}()"
            if label in seen:
                continue
            try:
                value = getattr(owner, name)
            except Exception:
                continue
            candidates.append((label, value))
            seen.add(label)

    return candidates


def extract_project_id(raw_project: Any) -> str:
    if isinstance(raw_project, str):
        return raw_project

    value = object_get_case_insensitive(
        raw_project,
        ["id", "project_id", "projectId", "projectID"],
    )
    if value is not None and scalar_to_string(value):
        return scalar_to_string(value)

    mapping = model_to_mapping(raw_project)
    if mapping is not None:
        value = dict_get_case_insensitive(
            mapping,
            ["id", "project_id", "projectId", "projectID"],
        )
        if value is not None and scalar_to_string(value):
            return scalar_to_string(value)

    return ""


def list_global_project_ids(fl_module: Any) -> tuple[list[str] | None, str | None, list[str]]:
    failures = []
    for label, candidate in discovered_global_project_listing_candidates(fl_module):
        if not callable(candidate):
            continue

        try:
            result = candidate()
        except Exception as exc:
            failures.append(f"{label}: {type(exc).__name__}: {exc}")
            continue

        try:
            records = normalize_listing_result(result)
        except Exception as exc:
            failures.append(f"{label}: could not normalize result: {type(exc).__name__}: {exc}")
            continue

        project_ids = []
        seen = set()
        for record in records:
            project_id = extract_project_id(record)
            if not project_id or project_id in seen:
                continue
            seen.add(project_id)
            project_ids.append(project_id)

        if project_ids:
            return project_ids, label, failures

        failures.append(f"{label}: listing returned no project IDs")

    return None, None, failures


def project_ids_from_registry(registry_rows: list[dict[str, str]]) -> list[str]:
    seen = set()
    project_ids = []
    for row in registry_rows:
        project_id = row.get("project_id", "").strip()
        if not project_id or project_id in seen:
            continue
        seen.add(project_id)
        project_ids.append(project_id)
    return project_ids


def combine_project_ids(*project_id_groups: list[str] | None) -> list[str]:
    combined = []
    seen = set()
    for group in project_id_groups:
        for project_id in group or []:
            if not project_id or project_id in seen:
                continue
            seen.add(project_id)
            combined.append(project_id)
    return combined


def obvious_project_case_listing_method(name: str) -> bool:
    lower = name.lower()
    if lower.startswith("_"):
        return False
    if lower in {"from_cloud", "is_cloud_resource"}:
        return False
    return "case" in lower and any(token in lower for token in ("list", "search", "get", "find"))


def discovered_project_listing_candidates(project: Any) -> list[tuple[str, Any]]:
    candidates: list[tuple[str, Any]] = []
    seen = set()

    for name in PROJECT_LISTING_NAMES:
        try:
            value = getattr(project, name)
        except Exception:
            continue
        label = f"project.{name}()" if callable(value) else f"project.{name}"
        candidates.append((label, value))
        seen.add(label)

    try:
        names = dir(project)
    except Exception:
        return candidates

    for name in names:
        if not obvious_project_case_listing_method(name):
            continue
        try:
            value = getattr(project, name)
        except Exception:
            continue
        label = f"project.{name}()" if callable(value) else f"project.{name}"
        if label in seen:
            continue
        candidates.append((label, value))
        seen.add(label)

    return candidates


def call_listing_candidate(candidate: Any) -> Any:
    return candidate() if callable(candidate) else candidate


def add_project_context(records: list[Any], project_id: str) -> list[Any]:
    with_context = []
    for record in records:
        if isinstance(record, dict):
            contextual_record = dict(record)
            contextual_record.setdefault("project_id", project_id)
            contextual_record.setdefault("projectId", project_id)
            with_context.append(contextual_record)
        else:
            with_context.append({"__raw_case": record, "__project_id": project_id})
    return with_context


def list_project_cases(
    project: Any, project_id: str
) -> tuple[list[Any] | None, str | None, list[str]]:
    failures = []
    for label, candidate in discovered_project_listing_candidates(project):
        try:
            result = call_listing_candidate(candidate)
        except Exception as exc:
            failures.append(f"{label}: {type(exc).__name__}: {exc}")
            continue

        try:
            records = normalize_listing_result(result)
        except Exception as exc:
            failures.append(f"{label}: could not normalize result: {type(exc).__name__}: {exc}")
            continue

        return add_project_context(records, project_id), label, failures

    return None, None, failures


def list_project_cloud_cases(
    fl_module: Any,
    project_ids: list[str],
) -> tuple[list[Any] | None, list[dict[str, Any]], Any | None]:
    reports: list[dict[str, Any]] = []
    all_records: list[Any] = []
    sample_project = None

    for project_id in project_ids:
        report: dict[str, Any] = {"project_id": project_id}
        try:
            project = fl_module.Project.from_cloud(project_id)
        except Exception as exc:
            report["error"] = f"Project.from_cloud failed: {type(exc).__name__}: {exc}"
            reports.append(report)
            continue

        if sample_project is None:
            sample_project = project

        records, method_label, failures = list_project_cases(project, project_id)
        if records is None:
            report["error"] = "no project-level case listing method worked"
            report["failures"] = failures
            reports.append(report)
            continue

        report["method"] = method_label
        report["case_count"] = len(records)
        if failures:
            report["failures"] = failures
        reports.append(report)
        all_records.extend(records)

    if not all_records and not any("method" in report for report in reports):
        return None, reports, sample_project

    return all_records, reports, sample_project


def print_project_listing_reports(reports: list[dict[str, Any]]) -> None:
    print("Project IDs searched:")
    if not reports:
        print("  none")
        return

    for report in reports:
        project_id = report.get("project_id", "")
        if "method" in report:
            print(
                f"  {project_id}: {report['method']} " f"({report.get('case_count', 0)} cases seen)"
            )
        else:
            print(f"  {project_id}: {report.get('error', 'no case listing available')}")


def list_explicit_case_ids(fl_module: Any, case_ids: list[str]) -> tuple[list[Any], list[str]]:
    records = []
    failures = []
    for case_id in case_ids:
        try:
            records.append(fl_module.Case.from_cloud(case_id))
        except Exception as exc:
            failures.append(f"{case_id}: {type(exc).__name__}: {exc}")
    return records, failures


def print_available_sdk_attributes(fl_module: Any, sample_project: Any | None = None) -> None:
    print("Available attributes from dir(fl):")
    print(", ".join(dir(fl_module)))

    case_module = getattr(fl_module, "case", None)
    if case_module is not None:
        print()
        print("Available attributes from dir(fl.case):")
        print(", ".join(dir(case_module)))
    else:
        print()
        print("fl.case is not present in this Flow360 SDK.")

    case_class = getattr(fl_module, "Case", None)
    if case_class is not None:
        print()
        print("Available attributes from dir(fl.Case):")
        print(", ".join(dir(case_class)))
    else:
        print()
        print("fl.Case is not present in this Flow360 SDK.")

    if sample_project is not None:
        print()
        print("Available attributes from dir(sample project):")
        print(", ".join(dir(sample_project)))


def infer_mesh_info(
    registry_rows: list[dict[str, str]],
    family: Any,
    grid_id: Any,
    mesh_path: str | None,
    volume_mesh_id: str | None,
) -> tuple[str, str]:
    inferred_mesh_path = mesh_path or ""
    inferred_volume_mesh_id = volume_mesh_id or ""

    if inferred_mesh_path and inferred_volume_mesh_id:
        return inferred_mesh_path, inferred_volume_mesh_id

    for row in registry_rows:
        if str(row.get("family", "")) != str(family):
            continue
        if str(row.get("grid_id", "")) != str(grid_id):
            continue
        if not inferred_mesh_path:
            inferred_mesh_path = row.get("mesh_path", "")
        if not inferred_volume_mesh_id:
            inferred_volume_mesh_id = row.get("volume_mesh_id", "")
        if inferred_mesh_path and inferred_volume_mesh_id:
            break

    return inferred_mesh_path, inferred_volume_mesh_id


def case_name_matches(
    case_name: str, args: argparse.Namespace, compiled_regexes: list[re.Pattern[str]]
) -> bool:
    exact_names = set(args.case_name or [])
    if exact_names and case_name not in exact_names:
        return False

    contains_values = args.case_name_contains or []
    if contains_values and not any(text in case_name for text in contains_values):
        return False

    if compiled_regexes and not any(regex.search(case_name) for regex in compiled_regexes):
        return False

    return True


def build_registry_row(
    metadata: dict[str, str],
    registry_rows: list[dict[str, str]],
    args: argparse.Namespace,
) -> tuple[dict[str, Any] | None, str | None]:
    case_name = metadata.get("case_name", "")
    if not case_name:
        return None, "missing case_name"

    parsed = parse_case_name(case_name)
    if not case_name_passes_user_metadata_filters(case_name, parsed, args):
        return None, "filtered by family/grid/aoa"

    family = args.family if args.family is not None else (parsed or {}).get("family")
    grid_id = args.grid_id if args.grid_id is not None else (parsed or {}).get("grid_id")
    aoa = args.aoa if args.aoa is not None else (parsed or {}).get("aoa_deg")

    if family is None or grid_id is None or aoa is None:
        return None, "missing family/grid_id/aoa"

    mesh_path, volume_mesh_id = infer_mesh_info(
        registry_rows,
        family,
        grid_id,
        args.mesh_path,
        args.volume_mesh_id,
    )
    if not mesh_path or not volume_mesh_id:
        return None, "missing mesh info"

    case_id = metadata.get("case_id", "")
    if not case_id:
        return None, "missing case_id"

    return (
        {
            "case_name": case_name,
            "family": str(family),
            "grid_id": str(grid_id),
            "aoa_deg": format_number(aoa),
            "mesh_path": mesh_path,
            "volume_mesh_id": volume_mesh_id,
            "project_id": metadata.get("project_id", ""),
            "case_id": case_id,
            "parent_case_id": args.parent_case_id or metadata.get("parent_case_id", ""),
            "status": metadata.get("status", "") or "cloud",
        },
        None,
    )


def print_row(row: dict[str, Any], prefix: str) -> None:
    print(prefix)
    for field in FIELDNAMES:
        print(f"  {field}: {row.get(field, '')}")


def compile_regexes(patterns: list[str] | None) -> list[re.Pattern[str]]:
    regexes = []
    for pattern in patterns or []:
        try:
            regexes.append(re.compile(pattern))
        except re.error as exc:
            print(f"ERROR: invalid --case-name-regex {pattern!r}: {exc}")
            raise SystemExit(2)
    return regexes


def main() -> None:
    args = parse_args()

    if not (args.case_name or args.case_name_contains or args.case_name_regex or args.case_id):
        print(
            "ERROR: provide at least one of --case-name, --case-name-contains, "
            "--case-name-regex, or --case-id."
        )
        raise SystemExit(2)

    compiled_regexes = compile_regexes(args.case_name_regex)
    explicit_project_ids = split_cli_values(args.project_id)
    explicit_case_ids = split_cli_values(args.case_id)

    import flow360 as fl

    registry_rows = load_registry()
    cloud_cases, listing_api, listing_failures = list_global_cloud_cases(fl)
    if cloud_cases is None:
        print("Global Flow360 case listing unavailable; trying global project discovery.")
        print()
        global_project_ids, project_listing_api, project_listing_failures = list_global_project_ids(
            fl
        )
        if global_project_ids:
            print(f"Using Flow360 project listing API: {project_listing_api}")
            print(f"number of globally discovered projects: {len(global_project_ids)}")
        else:
            print("Global Flow360 project listing unavailable.")

        project_ids = combine_project_ids(
            explicit_project_ids,
            global_project_ids,
            project_ids_from_registry(registry_rows),
        )

        print()
        print("Falling back to project-level case discovery.")
        cloud_cases, project_reports, sample_project = list_project_cloud_cases(fl, project_ids)
        print_project_listing_reports(project_reports)

        if cloud_cases is None:
            explicit_cases = []
            explicit_case_failures = []
            if explicit_case_ids:
                print()
                print("Project-level listing unavailable; trying explicit --case-id values.")
                explicit_cases, explicit_case_failures = list_explicit_case_ids(
                    fl, explicit_case_ids
                )

            if explicit_cases:
                cloud_cases = explicit_cases
                listing_api = "explicit case IDs"
                print()
                print(f"Using Flow360 case listing API: {listing_api}")
            else:
                print()
                print(
                    "This SDK cannot globally discover projects or cases. Provide --project-id or --case-id."
                )
                if explicit_case_failures:
                    print()
                    print("Explicit case ID loading failures:")
                    for failure in explicit_case_failures:
                        print(f"  {failure}")
                if listing_failures:
                    print()
                    print("Tried these global case-listing candidates:")
                    for failure in listing_failures:
                        print(f"  {failure}")
                if project_listing_failures:
                    print()
                    print("Tried these global project-listing candidates:")
                    for failure in project_listing_failures:
                        print(f"  {failure}")

                project_failures = [
                    failure for report in project_reports for failure in report.get("failures", [])
                ]
                if project_failures:
                    print()
                    print("Tried these project-level case-listing candidates:")
                    for failure in project_failures:
                        print(f"  {failure}")

                print()
                print_available_sdk_attributes(fl, sample_project)
                raise SystemExit(1)

        if listing_api is None:
            listing_api = "project-level case listings"
            print()
            print(f"Using Flow360 case listing API: {listing_api}")
    else:
        print(f"Using Flow360 case listing API: {listing_api}")

    seen_case_ids = {row.get("case_id", "") for row in registry_rows if row.get("case_id", "")}
    seen_case_names = {
        row.get("case_name", "") for row in registry_rows if row.get("case_name", "")
    }
    explicit_case_id_set = set(explicit_case_ids)

    cloud_cases_seen = len(cloud_cases)
    matched = 0
    added = 0
    overwritten = 0
    skipped_duplicates = 0
    skipped_missing_mesh_info = 0
    skipped_missing_metadata = 0

    rows_to_add: list[dict[str, Any]] = []
    rows_to_overwrite: list[dict[str, Any]] = []
    planned_case_ids = set(seen_case_ids)
    planned_case_names = set(seen_case_names)

    for raw_case in cloud_cases:
        metadata = extract_cloud_case_metadata(raw_case)
        if explicit_case_id_set and metadata.get("case_id", "") not in explicit_case_id_set:
            continue

        case_name = metadata.get("case_name", "")
        if not case_name or not case_name_matches(case_name, args, compiled_regexes):
            continue

        matched += 1
        row, skip_reason = build_registry_row(metadata, registry_rows, args)
        if row is None:
            if skip_reason == "missing mesh info":
                skipped_missing_mesh_info += 1
                warn(f"Skipping {case_name}: missing mesh_path or volume_mesh_id.")
            elif skip_reason == "filtered by family/grid/aoa":
                matched -= 1
            else:
                skipped_missing_metadata += 1
                warn(f"Skipping {case_name}: {skip_reason}.")
            continue

        if row["case_id"] in planned_case_ids:
            skipped_duplicates += 1
            warn(f"Skipping {case_name}: case_id already exists in registry.")
            continue

        if row["case_name"] in planned_case_names:
            if not args.overwrite_existing:
                skipped_duplicates += 1
                warn(f"Skipping {case_name}: case_name already exists in registry.")
                continue

            rows_to_overwrite.append(row)
            planned_case_ids.add(row["case_id"])
            overwritten += 1
            print_row(
                row,
                "Would overwrite existing row:" if args.dry_run else "Will overwrite existing row:",
            )
            continue

        rows_to_add.append(row)
        planned_case_ids.add(row["case_id"])
        planned_case_names.add(row["case_name"])
        added += 1
        print_row(row, "Would add row:" if args.dry_run else "Will add row:")

    if args.dry_run:
        print()
        print("Dry run: no changes written.")
    else:
        if rows_to_overwrite:
            overwrite_names = {row["case_name"] for row in rows_to_overwrite}
            registry_rows = [
                row for row in registry_rows if row.get("case_name", "") not in overwrite_names
            ]
            registry_rows.extend(rows_to_overwrite)
            write_registry(registry_rows)
            if rows_to_add:
                append_registry(rows_to_add)
        elif rows_to_add:
            append_registry(rows_to_add)

    print()
    print("Final summary")
    print(f"number of cloud cases seen: {cloud_cases_seen}")
    print(f"number matched: {matched}")
    print(f"number added: {added if not args.dry_run else 0}")
    if args.dry_run:
        print(f"number that would be added: {len(rows_to_add)}")
        print(f"number that would be overwritten: {len(rows_to_overwrite)}")
    else:
        print(f"number overwritten: {overwritten}")
    print(f"number skipped duplicates: {skipped_duplicates}")
    print(f"number skipped missing mesh info: {skipped_missing_mesh_info}")
    if skipped_missing_metadata:
        print(f"number skipped missing required metadata: {skipped_missing_metadata}")


if __name__ == "__main__":
    main()
