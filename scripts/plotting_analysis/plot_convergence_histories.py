from __future__ import annotations

import argparse
import math
import re
from dataclasses import dataclass
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import DATA_DIR, OUTPUTS_DIR, REPO_ROOT
from cmy_normalization import correct_cmy_columns

ROOT = REPO_ROOT
REGISTRY_PATH = DATA_DIR / "processed" / "case_registry.csv"
OUTPUT_DIR = OUTPUTS_DIR / "convergence"

CSV_DIR = OUTPUT_DIR / "csv"
CSV_FORCE_DIR = CSV_DIR / "forces"
CSV_RESIDUAL_DIR = CSV_DIR / "residuals"

INDIVIDUAL_DIR = OUTPUT_DIR / "individual"
INDIVIDUAL_FORCE_DIR = INDIVIDUAL_DIR / "forces"
INDIVIDUAL_RESIDUAL_DIR = INDIVIDUAL_DIR / "residuals"

COMBINED_DIR = OUTPUT_DIR / "combined"
COMBINED_FORCE_DIR = COMBINED_DIR / "forces"
COMBINED_FORCE_ALL_AOA_DIR = COMBINED_FORCE_DIR / "all_aoa"
COMBINED_FORCE_LARGEST_DIR = COMBINED_FORCE_DIR / "largest_meshes"
COMBINED_FORCE_POINTWISE_DIR = COMBINED_FORCE_DIR / "pointwise"
COMBINED_FORCE_COMPARISON_DIR = COMBINED_FORCE_DIR / "comparisons"
COMBINED_FORCE_PW_B_10K_COMPARISON_DIR = COMBINED_FORCE_COMPARISON_DIR / "pw_b_10k"
COMBINED_FORCE_F1_B_CLF05_COMPARISON_DIR = COMBINED_FORCE_COMPARISON_DIR / "f1_b_clf05"
COMBINED_FORCE_F2_B_CLF05_COMPARISON_DIR = COMBINED_FORCE_COMPARISON_DIR / "f2_b_clf05"
COMBINED_FORCE_PW_B_CLF05_COMPARISON_DIR = COMBINED_FORCE_COMPARISON_DIR / "pw_b_clf05"
COMBINED_FORCE_STEP_COUNT_COMPARISON_DIR = COMBINED_FORCE_COMPARISON_DIR / "step_counts"

COMBINED_RESIDUAL_DIR = COMBINED_DIR / "residuals"
COMBINED_RESIDUAL_ALL_AOA_DIR = COMBINED_RESIDUAL_DIR / "all_aoa"
COMBINED_RESIDUAL_LARGEST_DIR = COMBINED_RESIDUAL_DIR / "largest_meshes"
COMBINED_RESIDUAL_POINTWISE_DIR = COMBINED_RESIDUAL_DIR / "pointwise"

FAMILY_NAMES = {
    "1": "R.1.TC1.01",
    "2": "R.2.TC1.02",
    "3": "R.1.TC1.03",
    "4": "R.1.TC1.04",
}

LARGEST_GRID_BY_FAMILY = {
    "1": ("3g", "3f"),
    "2": ("4f",),
    "3": ("F1_D",),
    "4": ("F2_D",),
}

FAMILY_COLORS = {
    "1": ["#08306b", "#08519c", "#2171b5", "#4292c6", "#6baed6", "#9ecae1"],
    "2": ["#7f2704", "#a63603", "#d94801", "#f16913", "#fd8d3c", "#fdae6b"],
    "3": ["#00441b", "#006d2c", "#238b45", "#41ab5d", "#74c476", "#a1d99b"],
    "4": ["#67000d", "#a50f15", "#cb181d", "#7a0177", "#88419d", "#8c6bb1"],
}

RESIDUAL_VARIABLES = ["cont", "momx", "momy", "momz", "energ", "nuHat"]
RESIDUAL_DISPLAY_NAMES = {
    "cont": "Density / Continuity",
    "0_cont": "Density / Continuity",
    "nuHat": "Turbulence / SA nuHat",
    "5_nuHat": "Turbulence / SA nuHat",
    "momx": "X Momentum",
    "1_momx": "X Momentum",
    "momy": "Y Momentum",
    "2_momy": "Y Momentum",
    "momz": "Z Momentum",
    "3_momz": "Z Momentum",
    "energ": "Energy",
    "4_energ": "Energy",
}
RESIDUAL_LINESTYLES = {
    "cont": "-",
    "momx": "--",
    "momy": "-.",
    "momz": ":",
    "energ": (0, (5, 1)),
    "nuHat": (0, (3, 1, 1, 1)),
}

FORCE_VARIABLES = ["CL", "CD", "CMy"]
FORCE_LINESTYLES = {"CL": "-", "CD": "--", "CMy": "-."}
COMBINED_FORCE_LINESTYLES = ["-", "--", "-.", ":"]
POINTWISE_FAMILIES = {"3", "4"}
STEP_COUNT_VARIANTS = [
    ("", "2k"),
    ("_10k", "10k"),
    ("_20k", "20k"),
]
STEP_COUNT_RANKS = {label: index for index, (_, label) in enumerate(STEP_COUNT_VARIANTS)}
FORCE_CONVERGENCE_MODES = [
    "raw",
    "subtract-final",
    "divide-final",
    "relative-final",
    "abs-relative-final",
]
FORCE_FINAL_EPSILON = 1.0e-12
FORCE_MODE_YLABELS = {
    "raw": "Force / moment coefficient",
    "subtract-final": "C - C_final",
    "divide-final": "C / C_final",
    "relative-final": "(C - C_final) / C_final",
    "abs-relative-final": "|(C - C_final) / C_final|",
}
FORCE_MODE_TITLE_SUFFIXES = {
    "raw": "",
    "subtract-final": "Change from Final Value",
    "divide-final": "Divided by Final Value",
    "relative-final": "Relative to Final Value",
    "abs-relative-final": "Absolute Relative to Final Value",
}

MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*", "<", ">"]
ITERATION_COLUMNS = [
    "pseudo_step",
    "pseudoStep",
    "pseudo_step_index",
    "physical_step",
    "physicalStep",
    "iteration",
    "iter",
    "step",
    "time_step",
    "timeStep",
]


@dataclass
class CaseHistory:
    case_name: str
    family: str
    grid_id: str
    aoa_deg: float
    case_id: str
    residuals: pd.DataFrame | None = None
    forces: pd.DataFrame | None = None
    raw_forces: pd.DataFrame | None = None


def warn(message: str) -> None:
    print(f"WARNING: {message}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download Flow360 convergence histories and plot residual/force histories."
    )
    parser.add_argument(
        "--family",
        "--families",
        dest="family",
        nargs="+",
        action="append",
        help="Filter to one or more families. Can be repeated.",
    )
    parser.add_argument(
        "--grid-id", action="append", help="Filter to one grid ID. Can be repeated."
    )
    parser.add_argument(
        "--aoa", action="append", type=float, help="Filter to one AoA. Can be repeated."
    )
    parser.add_argument(
        "--case-id", action="append", help="Filter to one Flow360 case ID. Can be repeated."
    )
    parser.add_argument(
        "--case-name-contains",
        action="append",
        metavar="TEXT",
        help="Filter to registry rows whose case_name contains TEXT. Can be repeated.",
    )
    parser.add_argument(
        "--compare-baseline",
        action="store_true",
        help="Include matching baseline cases for known rerun comparison cases.",
    )
    parser.add_argument(
        "--compare-step-counts",
        action="store_true",
        help="Compare F4/F2_D/AoA 35 2k, 10k, and 20k force histories.",
    )
    parser.add_argument("--limit", type=int, help="Limit number of selected cases after filtering.")
    parser.add_argument(
        "--largest-only",
        action="store_true",
        help="Keep only the configured final/largest grid for each family.",
    )
    parser.add_argument(
        "--plot-residuals", action="store_true", help="Plot nonlinear residual histories."
    )
    parser.add_argument("--plot-forces", action="store_true", help="Plot total force histories.")
    parser.add_argument(
        "--force-fields",
        nargs="*",
        default=None,
        metavar="FIELD",
        help="Force fields for combined force plots, such as CL CD. Defaults to CL.",
    )
    parser.add_argument(
        "--combine-force-fields",
        action="store_true",
        help="Put requested force fields on one combined force plot per AoA.",
    )
    parser.add_argument(
        "--force-convergence-mode",
        choices=FORCE_CONVERGENCE_MODES,
        default="raw",
        help="Transform force histories relative to their final finite value.",
    )
    parser.add_argument(
        "--residual-fields",
        nargs="*",
        default=None,
        metavar="FIELD",
        help="Residual fields to plot, such as cont nuHat. Defaults to all known residual fields.",
    )
    parser.add_argument("--combined", action="store_true", help="Write combined plots.")
    parser.add_argument(
        "--individual", action="store_true", help="Write individual case plots and CSVs."
    )
    parser.add_argument(
        "--local-results-only",
        action="store_true",
        help="Read existing local force/residual CSVs without contacting Flow360.",
    )
    return parser.parse_args()


def split_values(values: object | None) -> list[str]:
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


def safe_filename(value: object) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value)).strip("_")
    return safe or "unnamed"


def format_aoa_label(value: float) -> str:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return str(value)

    if value.is_integer():
        return str(int(value))
    return f"{value:g}"


def format_aoa_for_filename(value: float) -> str:
    return format_aoa_label(value).replace("-", "m").replace(".", "p")


def family_sort_key(family: str) -> tuple[int, str]:
    try:
        return int(family), family
    except ValueError:
        return 999, family


def history_sort_key(history: CaseHistory) -> tuple[int, str, float, str]:
    return (*family_sort_key(history.family), history.grid_id, history.aoa_deg, history.case_name)


def load_registry() -> pd.DataFrame:
    if not REGISTRY_PATH.exists():
        raise FileNotFoundError(f"Case registry not found at {REGISTRY_PATH}")

    df = pd.read_csv(REGISTRY_PATH)
    required_cols = [
        "case_name",
        "family",
        "grid_id",
        "aoa_deg",
        "case_id",
        "volume_mesh_id",
        "project_id",
        "parent_case_id",
        "status",
    ]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Case registry is missing required columns: {missing_cols}")

    df = df.copy()
    df["case_name"] = df["case_name"].astype(str)
    df["family"] = df["family"].astype(str)
    df["grid_id"] = df["grid_id"].astype(str)
    df["case_id"] = df["case_id"].astype(str)
    df["aoa_deg"] = pd.to_numeric(df["aoa_deg"], errors="coerce")
    return df


def apply_filters(df: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    selected = df.copy()

    families = split_values(args.family)
    if families:
        selected = selected[selected["family"].isin(families)]

    grid_ids = split_values(args.grid_id)
    if grid_ids:
        selected = selected[selected["grid_id"].isin(grid_ids)]

    case_ids = split_values(args.case_id)
    if case_ids:
        selected = selected[selected["case_id"].isin(case_ids)]

    case_name_contains = split_values(getattr(args, "case_name_contains", None))
    if case_name_contains:
        selected = selected[
            selected["case_name"].apply(
                lambda case_name: any(text in str(case_name) for text in case_name_contains)
            )
        ]

    if args.aoa:
        aoas = [float(aoa) for aoa in args.aoa]
        selected = selected[
            selected["aoa_deg"].apply(
                lambda value: (
                    any(abs(float(value) - aoa) < 1.0e-9 for aoa in aoas)
                    if pd.notna(value)
                    else False
                )
            )
        ]

    if args.largest_only:
        selected = select_largest_meshes(selected, warn_missing=True)

    selected = selected.sort_values(
        by=["family", "grid_id", "aoa_deg", "case_name"],
        key=lambda col: col.map(str) if col.name != "aoa_deg" else col,
    )

    if args.limit is not None:
        selected = selected.head(args.limit)

    return selected.reset_index(drop=True)


def sort_registry_rows(df: pd.DataFrame) -> pd.DataFrame:
    return df.sort_values(
        by=["family", "grid_id", "aoa_deg", "case_name"],
        key=lambda col: col.map(str) if col.name != "aoa_deg" else col,
    )


def baseline_case_name(case_name: object) -> str | None:
    name = str(case_name)
    if name.endswith("_clf05_10k"):
        return name[: -len("_clf05_10k")]
    for suffix in ("_10k", "_clf05"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return None


def expand_with_baselines(selected: pd.DataFrame, registry: pd.DataFrame) -> pd.DataFrame:
    if selected.empty:
        return selected

    frames = [selected]
    for _, row in selected.iterrows():
        baseline_name = baseline_case_name(row["case_name"])
        if baseline_name is None:
            continue

        match = registry[registry["case_name"] == baseline_name]
        if match.empty:
            warn(
                f"Baseline case '{baseline_name}' not found for rerun "
                f"{row['case_name']}; plotting rerun only."
            )
            continue
        frames.append(match)

    expanded = pd.concat(frames, ignore_index=True)
    expanded = expanded.drop_duplicates(subset=["case_name"], keep="first")
    return sort_registry_rows(expanded).reset_index(drop=True)


def step_count_filter_values(args: argparse.Namespace) -> tuple[str, str, float]:
    families = split_values(args.family)
    grid_ids = split_values(args.grid_id)
    aoas = split_values(args.aoa)

    if len(families) != 1 or len(grid_ids) != 1 or len(aoas) != 1:
        print(
            "ERROR: --compare-step-counts requires exactly one --family, "
            "one --grid-id, and one --aoa filter."
        )
        raise SystemExit(2)

    try:
        aoa = float(aoas[0])
    except ValueError:
        print(f"ERROR: --compare-step-counts received invalid --aoa value: {aoas[0]}")
        raise SystemExit(2)

    return families[0], grid_ids[0], aoa


def step_count_base_case_name(family: str, grid_id: str, aoa: float) -> str:
    return f"tc1_f{family}_{grid_id}_aoa{format_aoa_for_filename(aoa)}"


def step_count_case_names(family: str, grid_id: str, aoa: float) -> list[str]:
    base_name = step_count_base_case_name(family, grid_id, aoa)
    return [f"{base_name}{suffix}" for suffix, _ in STEP_COUNT_VARIANTS]


def select_step_count_cases(
    selected: pd.DataFrame,
    family: str,
    grid_id: str,
    aoa: float,
) -> pd.DataFrame:
    step_case_names = step_count_case_names(family, grid_id, aoa)
    selected_names = set(selected["case_name"].astype(str))
    for case_name in step_case_names:
        if case_name not in selected_names:
            warn(f"Step-count comparison case '{case_name}' not found after filters; continuing.")

    selected = selected[selected["case_name"].isin(step_case_names)]
    if selected.empty:
        warn(
            "No step-count comparison variants found after filters. Expected one or more of: "
            + ", ".join(step_case_names)
        )
    return sort_registry_rows(selected).reset_index(drop=True)


def select_largest_meshes(df: pd.DataFrame, warn_missing: bool) -> pd.DataFrame:
    kept = []

    for family, group in df.groupby("family", sort=False):
        candidates = LARGEST_GRID_BY_FAMILY.get(str(family))
        if not candidates:
            if warn_missing:
                warn(
                    f"No largest-grid mapping configured for family {family}; skipping that family."
                )
            continue

        for grid_id in candidates:
            match = group[group["grid_id"] == grid_id]
            if not match.empty:
                kept.append(match)
                break
        else:
            if warn_missing:
                warn(
                    f"No configured largest grid {candidates} found for family {family} "
                    "after filters were applied."
                )

    if not kept:
        return df.iloc[0:0].copy()

    return pd.concat(kept, ignore_index=True)


def make_history(row: pd.Series) -> CaseHistory:
    return CaseHistory(
        case_name=str(row["case_name"]),
        family=str(row["family"]),
        grid_id=str(row["grid_id"]),
        aoa_deg=float(row["aoa_deg"]),
        case_id=str(row["case_id"]),
    )


def fetch_histories(
    selected: pd.DataFrame,
    need_residuals: bool,
    need_forces: bool,
) -> tuple[list[CaseHistory], int]:
    failures = 0
    histories: list[CaseHistory] = []

    try:
        import flow360 as fl
    except Exception as exc:
        warn(f"Could not import flow360: {type(exc).__name__}: {exc}")
        return histories, len(selected)

    for _, row in selected.iterrows():
        history = make_history(row)

        print()
        print(
            f"Processing {history.case_name} | family={history.family} | "
            f"grid={history.grid_id} | AoA={format_aoa_label(history.aoa_deg)} | "
            f"case_id={history.case_id}"
        )

        if not history.case_id or history.case_id.lower() == "nan":
            warn(f"Skipping {history.case_name}: missing case_id.")
            failures += 1
            continue

        try:
            case = fl.Case.from_cloud(history.case_id)
        except Exception as exc:
            warn(
                f"Could not read case {history.case_name} ({history.case_id}): "
                f"{type(exc).__name__}: {exc}"
            )
            failures += 1
            continue

        if need_residuals:
            df, failed = read_result_dataframe(
                case=case,
                accessor_name="nonlinear_residuals",
                result_label="nonlinear residuals",
                history=history,
            )
            history.residuals = df
            failures += int(failed)

        if need_forces:
            df, failed = read_result_dataframe(
                case=case,
                accessor_name="total_forces",
                result_label="total forces",
                history=history,
            )
            history.raw_forces = df
            history.forces = (
                correct_cmy_columns(
                    df,
                    source_is_raw=True,
                    add_metadata=False,
                )
                if df is not None
                else None
            )
            failures += int(failed)

        histories.append(history)

    return histories, failures


def load_local_histories(
    selected: pd.DataFrame,
    need_residuals: bool,
    need_forces: bool,
) -> tuple[list[CaseHistory], int]:
    histories: list[CaseHistory] = []
    failures = 0
    for _, row in selected.iterrows():
        history = make_history(row)
        if need_forces:
            force_path = CSV_FORCE_DIR / f"{safe_filename(history.case_name)}_total_forces.csv"
            if force_path.exists():
                raw = pd.read_csv(force_path)
                history.raw_forces = raw
                history.forces = correct_cmy_columns(
                    raw,
                    source_is_raw=True,
                    add_metadata=False,
                )
            else:
                warn(f"Missing local total-force CSV: {force_path}")
                failures += 1
        if need_residuals:
            residual_path = (
                CSV_RESIDUAL_DIR / f"{safe_filename(history.case_name)}_nonlinear_residuals.csv"
            )
            if residual_path.exists():
                history.residuals = pd.read_csv(residual_path)
            else:
                warn(f"Missing local residual CSV: {residual_path}")
                failures += 1
        histories.append(history)
    return histories, failures


def read_result_dataframe(
    case: object,
    accessor_name: str,
    result_label: str,
    history: CaseHistory,
) -> tuple[pd.DataFrame | None, bool]:
    try:
        accessor = getattr(case.results, accessor_name)
        df = accessor.as_dataframe()
    except Exception as exc:
        warn(
            f"Could not read {result_label} for {history.case_name} "
            f"({history.case_id}): {type(exc).__name__}: {exc}"
        )
        return None, True

    if df is None:
        warn(f"No {result_label} dataframe returned for {history.case_name}.")
        return None, True

    if df.empty:
        warn(f"{result_label.capitalize()} dataframe is empty for {history.case_name}.")

    return df, False


def ensure_output_dirs() -> None:
    for path in [
        CSV_FORCE_DIR,
        CSV_RESIDUAL_DIR,
        INDIVIDUAL_FORCE_DIR,
        INDIVIDUAL_RESIDUAL_DIR,
        COMBINED_FORCE_ALL_AOA_DIR,
        COMBINED_FORCE_LARGEST_DIR / "raw",
        COMBINED_FORCE_POINTWISE_DIR / "raw",
        COMBINED_FORCE_POINTWISE_DIR / "subtract_final",
        COMBINED_FORCE_PW_B_10K_COMPARISON_DIR,
        COMBINED_FORCE_F1_B_CLF05_COMPARISON_DIR,
        COMBINED_FORCE_F2_B_CLF05_COMPARISON_DIR,
        COMBINED_FORCE_PW_B_CLF05_COMPARISON_DIR,
        COMBINED_FORCE_STEP_COUNT_COMPARISON_DIR,
        COMBINED_RESIDUAL_ALL_AOA_DIR,
        COMBINED_RESIDUAL_LARGEST_DIR,
        COMBINED_RESIDUAL_POINTWISE_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)


def mode_dir_name(force_convergence_mode: str) -> str:
    return safe_filename(force_convergence_mode).replace("-", "_")


def combined_force_group_dir(force_file_group: str, force_convergence_mode: str) -> Path:
    mode_dir = mode_dir_name(force_convergence_mode)
    if force_file_group == "pointwise":
        return COMBINED_FORCE_POINTWISE_DIR / mode_dir
    if force_file_group == "largest_meshes":
        return COMBINED_FORCE_LARGEST_DIR / mode_dir
    return COMBINED_FORCE_ALL_AOA_DIR


def write_csv_copy(
    df: pd.DataFrame | None, output_path: Path, label: str, history: CaseHistory
) -> bool:
    if df is None:
        return False

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False)
    except Exception as exc:
        warn(
            f"Could not write {label} CSV for {history.case_name} to {output_path}: "
            f"{type(exc).__name__}: {exc}"
        )
        return False

    print(f"Wrote {label} CSV: {output_path}")
    return True


def find_column(df: pd.DataFrame, name: str) -> str | None:
    if name in df.columns:
        return name

    lower_to_column = {str(col).lower(): str(col) for col in df.columns}
    return lower_to_column.get(name.lower())


def available_columns(df: pd.DataFrame, preferred_names: list[str]) -> list[tuple[str, str]]:
    columns = []
    seen = set()
    for name in preferred_names:
        column = find_column(df, name)
        if column is None or column in seen:
            continue
        columns.append((name, column))
        seen.add(column)
    return columns


def canonical_residual_name(requested_name: str, column: str) -> str:
    requested_lower = str(requested_name).lower()
    column_lower = str(column).lower()
    candidates = {requested_lower, column_lower}

    requested_suffix = residual_suffix(requested_name)
    if requested_suffix is not None:
        candidates.add(requested_suffix.lower())

    column_suffix = residual_suffix(column)
    if column_suffix is not None:
        candidates.add(column_suffix.lower())

    for residual_name in RESIDUAL_VARIABLES:
        if residual_name.lower() in candidates:
            return residual_name
    return str(requested_name)


def residual_suffix(column: object) -> str | None:
    column_name = str(column)
    if "_" not in column_name:
        return None
    return column_name.rsplit("_", 1)[1]


def residual_display_name(field_name: object, column: object) -> str:
    candidates = [str(field_name), str(column)]

    field_suffix = residual_suffix(field_name)
    if field_suffix is not None:
        candidates.append(field_suffix)

    column_suffix = residual_suffix(column)
    if column_suffix is not None:
        candidates.append(column_suffix)

    lower_display_names = {key.lower(): value for key, value in RESIDUAL_DISPLAY_NAMES.items()}

    for candidate in candidates:
        if candidate in RESIDUAL_DISPLAY_NAMES:
            return RESIDUAL_DISPLAY_NAMES[candidate]

        display_name = lower_display_names.get(candidate.lower())
        if display_name is not None:
            return display_name

    return str(field_name)


def resolve_requested_residual_column(df: pd.DataFrame, requested_field: str) -> str | None:
    requested = str(requested_field)
    columns = [str(col) for col in df.columns]

    match_groups = [
        [column for column in columns if column == requested],
        [column for column in columns if residual_suffix(column) == requested],
        [column for column in columns if column.lower() == requested.lower()],
        [
            column
            for column in columns
            if (suffix := residual_suffix(column)) is not None
            and suffix.lower() == requested.lower()
        ],
    ]

    for matches in match_groups:
        if matches:
            return min(matches, key=lambda column: (len(column), columns.index(column)))

    return None


def residual_columns(
    df: pd.DataFrame,
    history: CaseHistory,
    residual_fields: list[str] | None,
) -> list[tuple[str, str]]:
    if residual_fields is None:
        columns = []
        seen = set()
        for field in RESIDUAL_VARIABLES:
            column = resolve_requested_residual_column(df, field)
            if column is None or column in seen:
                continue

            columns.append((canonical_residual_name(field, column), column))
            seen.add(column)
        return columns

    if not residual_fields:
        warn(f"No residual fields requested for {history.case_name}; skipping residual plot.")
        return []

    columns = []
    seen = set()
    available = [str(col) for col in df.columns]

    for field in residual_fields:
        column = resolve_requested_residual_column(df, field)
        if column is None:
            warn(
                f"requested residual field '{field}' not found for {history.case_name}. "
                f"Available columns: {available}"
            )
            continue

        if column in seen:
            continue

        columns.append((canonical_residual_name(field, column), column))
        seen.add(column)

    return columns


def print_available_columns(df: pd.DataFrame, label: str, history: CaseHistory) -> None:
    columns = ", ".join(str(col) for col in df.columns)
    warn(f"No expected {label} columns found for {history.case_name}. Available columns: {columns}")


def get_x_data(df: pd.DataFrame) -> tuple[pd.Series, str]:
    for candidate in ITERATION_COLUMNS:
        column = find_column(df, candidate)
        if column is None:
            continue

        values = pd.to_numeric(df[column], errors="coerce")
        if values.notna().any():
            return values, str(column)

    return pd.Series(range(1, len(df) + 1), index=df.index, dtype=float), "sample"


def get_force_x_data(df: pd.DataFrame) -> tuple[pd.Series, str]:
    pseudo_step = find_column(df, "pseudo_step")
    if pseudo_step is not None:
        values = pd.to_numeric(df[pseudo_step], errors="coerce")
        if values.notna().any():
            return values, str(pseudo_step)

    return pd.Series(df.index, index=df.index, dtype=float), "dataframe index"


def numeric_y(df: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(df[column], errors="coerce")


def finite_mask(*series_items: pd.Series) -> pd.Series:
    if not series_items:
        return pd.Series(dtype=bool)

    mask = pd.Series(True, index=series_items[0].index)
    for values in series_items:
        mask &= values.map(lambda value: pd.notna(value) and math.isfinite(float(value)))
    return mask


def final_finite_value(values: pd.Series) -> float | None:
    finite_values = values[finite_mask(values)]
    if finite_values.empty:
        return None
    return float(finite_values.iloc[-1])


def transform_force_series(
    values: pd.Series,
    mode: str,
    history: CaseHistory,
    force_field: str,
) -> pd.Series:
    if mode == "raw":
        return values

    final_value = final_finite_value(values)
    if final_value is None:
        warn(
            f"No finite final value found for {force_field} in {history.case_name}; "
            "leaving raw values unchanged."
        )
        return values

    if mode == "subtract-final":
        return values - final_value

    if abs(final_value) <= FORCE_FINAL_EPSILON:
        warn(
            f"Final value for {force_field} in {history.case_name} is zero or close to zero "
            f"({final_value:g}); using subtract-final instead of {mode}."
        )
        return values - final_value

    if mode == "divide-final":
        return values / final_value

    relative = (values - final_value) / final_value
    if mode == "relative-final":
        return relative
    if mode == "abs-relative-final":
        return relative.abs()

    return values


def force_mode_ylabel(mode: str) -> str:
    return FORCE_MODE_YLABELS.get(mode, FORCE_MODE_YLABELS["raw"])


def force_mode_title_suffix(mode: str) -> str:
    suffix = FORCE_MODE_TITLE_SUFFIXES.get(mode, "")
    return f" - {suffix}" if suffix else ""


def force_mode_comparison_title(mode: str) -> str:
    titles = {
        "raw": "Force Convergence",
        "subtract-final": "Force Convergence Change from Final",
        "divide-final": "Force Convergence Divided by Final",
        "relative-final": "Force Convergence Relative to Final",
        "abs-relative-final": "Force Convergence Absolute Relative to Final",
    }
    return titles.get(mode, "Force Convergence")


def force_mode_filename_suffix(mode: str) -> str:
    if mode == "raw":
        return ""
    return f"_{safe_filename(mode).replace('-', '_')}"


def mark_every(length: int) -> int:
    return max(length // 14, 1)


def family_color(family: str, index: int) -> str:
    palette = FAMILY_COLORS.get(str(family), ["#333333", "#666666", "#999999"])
    return palette[index % len(palette)]


def marker_for_aoa(aoa: float) -> str:
    canonical_aoas = [10, 15, 20, 25, 30, 35]
    for index, value in enumerate(canonical_aoas):
        if abs(float(aoa) - value) < 1.0e-9:
            return MARKERS[index % len(MARKERS)]
    return MARKERS[int(abs(float(aoa))) % len(MARKERS)]


def make_case_label(history: CaseHistory, variable: str | None = None) -> str:
    label = (
        f"{FAMILY_NAMES.get(history.family, f'Family {history.family}')} / "
        f"{history.grid_id} / AoA {format_aoa_label(history.aoa_deg)}"
    )
    if variable:
        label = f"{label} / {variable}"
    return label


def place_legend(fig: plt.Figure, ax: plt.Axes, line_count: int, title: str) -> None:
    if line_count > 8:
        ncol = 2 if line_count > 24 else 1
        ax.legend(
            title=title,
            fontsize=8,
            title_fontsize=9,
            ncol=ncol,
            loc="center left",
            bbox_to_anchor=(1.02, 0.5),
            borderaxespad=0.0,
        )
        fig.tight_layout(rect=[0.0, 0.0, 0.74 if ncol == 2 else 0.80, 1.0])
    else:
        ax.legend(title=title, fontsize=9, title_fontsize=10, loc="best")
        fig.tight_layout()


def finish_plot(
    fig: plt.Figure,
    ax: plt.Axes,
    output_path: Path,
    line_count: int,
    legend_title: str,
    legend_outside: bool = False,
) -> None:
    ax.grid(True, alpha=0.25)
    if legend_outside:
        ax.legend(
            title=legend_title,
            fontsize=8,
            title_fontsize=9,
            loc="center left",
            bbox_to_anchor=(1.02, 0.5),
            borderaxespad=0.0,
        )
        fig.tight_layout(rect=[0.0, 0.0, 0.80, 1.0])
    else:
        place_legend(fig, ax, line_count, legend_title)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=250)
    plt.close(fig)
    print(f"Wrote plot: {output_path}")


def plot_individual_residuals(
    history: CaseHistory,
    residual_fields: list[str] | None,
) -> bool:
    df = history.residuals
    if df is None:
        return False

    columns = residual_columns(df, history, residual_fields)
    if not columns:
        if residual_fields is None:
            print_available_columns(df, "residual", history)
        return False

    x, xlabel = get_x_data(df)
    fig, ax = plt.subplots(figsize=(14, 8))
    line_count = 0

    for index, (name, column) in enumerate(columns):
        display_name = residual_display_name(name, column)
        y = numeric_y(df, column)
        mask = x.notna() & y.notna() & (y > 0.0)
        if not mask.any():
            warn(
                f"No positive finite residual data for {history.case_name} column {column}; skipping line."
            )
            continue

        ax.plot(
            x[mask],
            y[mask],
            label=display_name,
            color=family_color(history.family, index),
            linestyle=RESIDUAL_LINESTYLES.get(name, "-"),
            marker=MARKERS[index % len(MARKERS)],
            markevery=mark_every(int(mask.sum())),
            linewidth=2.0,
            markersize=5,
            alpha=0.9,
        )
        line_count += 1

    if line_count == 0:
        plt.close(fig)
        return False

    ax.set_yscale("log")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Nonlinear residual")
    ax.set_title("CRM-HLS Test Case 1: Nonlinear Residuals\n" f"{make_case_label(history)}")

    output_path = (
        INDIVIDUAL_RESIDUAL_DIR / f"{safe_filename(history.case_name)}_nonlinear_residuals.png"
    )
    finish_plot(fig, ax, output_path, line_count, "Residual")
    return True


def plot_individual_forces(history: CaseHistory, force_convergence_mode: str) -> bool:
    df = history.forces
    if df is None:
        return False

    columns = available_columns(df, FORCE_VARIABLES)
    if not columns:
        print_available_columns(df, "force", history)
        return False

    x, xlabel = get_x_data(df)
    fig, ax = plt.subplots(figsize=(14, 8))
    line_count = 0

    for index, (name, column) in enumerate(columns):
        raw_y = numeric_y(df, column)
        y = transform_force_series(raw_y, force_convergence_mode, history, name)
        mask = finite_mask(x, y)
        if not mask.any():
            warn(f"No finite force data for {history.case_name} column {column}; skipping line.")
            continue

        ax.plot(
            x[mask],
            y[mask],
            label=name,
            color=family_color(history.family, index),
            linestyle=FORCE_LINESTYLES.get(name, "-"),
            marker=MARKERS[index % len(MARKERS)],
            markevery=mark_every(int(mask.sum())),
            linewidth=2.0,
            markersize=5,
            alpha=0.9,
        )
        line_count += 1

    if line_count == 0:
        plt.close(fig)
        return False

    ax.set_xlabel(xlabel)
    ax.set_ylabel(force_mode_ylabel(force_convergence_mode))
    ax.set_title(
        "CRM-HLS Test Case 1: Force Convergence"
        f"{force_mode_title_suffix(force_convergence_mode)}\n"
        f"{make_case_label(history)}"
    )

    output_path = INDIVIDUAL_FORCE_DIR / (
        f"{safe_filename(history.case_name)}_forces"
        f"{force_mode_filename_suffix(force_convergence_mode)}.png"
    )
    finish_plot(fig, ax, output_path, line_count, "Coefficient")
    return True


def assign_case_color_indices(histories: list[CaseHistory]) -> dict[str, int]:
    counts: dict[str, int] = {}
    indices: dict[str, int] = {}

    for history in sorted(histories, key=history_sort_key):
        counts.setdefault(history.family, 0)
        indices[history.case_id] = counts[history.family]
        counts[history.family] += 1

    return indices


def plot_combined_residuals(
    histories: list[CaseHistory],
    output_path: Path,
    title: str,
    residual_fields: list[str] | None,
) -> bool:
    histories = [history for history in histories if history.residuals is not None]
    if not histories:
        return False

    color_indices = assign_case_color_indices(histories)
    fig, ax = plt.subplots(figsize=(18, 10))
    line_count = 0

    for history in sorted(histories, key=history_sort_key):
        df = history.residuals
        if df is None:
            continue

        columns = residual_columns(df, history, residual_fields)
        if not columns:
            if residual_fields is None:
                print_available_columns(df, "residual", history)
            continue

        x, _ = get_x_data(df)
        base_color = family_color(history.family, color_indices.get(history.case_id, 0))
        marker = marker_for_aoa(history.aoa_deg)

        for name, column in columns:
            display_name = residual_display_name(name, column)
            y = numeric_y(df, column)
            mask = x.notna() & y.notna() & (y > 0.0)
            if not mask.any():
                continue

            ax.plot(
                x[mask],
                y[mask],
                label=make_case_label(history, display_name),
                color=base_color,
                linestyle=RESIDUAL_LINESTYLES.get(name, "-"),
                marker=marker,
                markevery=mark_every(int(mask.sum())),
                linewidth=1.6,
                markersize=4.5,
                alpha=0.9,
            )
            line_count += 1

    if line_count == 0:
        plt.close(fig)
        return False

    ax.set_yscale("log")
    ax.set_xlabel("Iteration")
    ax.set_ylabel("Nonlinear residual")
    ax.set_title(title)
    finish_plot(fig, ax, output_path, line_count, "Case / residual")
    return True


def plot_combined_forces(
    histories: list[CaseHistory],
    output_path: Path,
    title: str,
    variable: str,
    legend_title: str,
    force_convergence_mode: str,
) -> bool:
    histories = [history for history in histories if history.forces is not None]
    if not histories:
        return False

    fig, ax = plt.subplots(figsize=(18, 10))
    line_count = 0
    x_label = "pseudo_step"

    for history_index, history in enumerate(sorted(histories, key=history_sort_key)):
        df = history.forces
        if df is None:
            continue

        column = find_column(df, variable)
        if column is None:
            warn(
                f"Requested force field '{variable}' not found for {history.case_name}. "
                f"Available columns: {list(df.columns)}"
            )
            continue

        x, current_x_label = get_force_x_data(df)
        if current_x_label != "pseudo_step" and x_label == "pseudo_step":
            x_label = current_x_label

        raw_y = numeric_y(df, column)
        y = transform_force_series(raw_y, force_convergence_mode, history, variable)
        mask = finite_mask(x, y)
        if not mask.any():
            continue

        ax.plot(
            x[mask],
            y[mask],
            label=f"{FAMILY_NAMES.get(history.family, f'Family {history.family}')} / {history.grid_id}",
            color=family_color(history.family, 0),
            linestyle=COMBINED_FORCE_LINESTYLES[history_index % len(COMBINED_FORCE_LINESTYLES)],
            marker=MARKERS[history_index % len(MARKERS)],
            markevery=mark_every(int(mask.sum())),
            linewidth=2.2,
            markersize=5.5,
            alpha=0.92,
        )
        line_count += 1

    if line_count == 0:
        plt.close(fig)
        return False

    ax.set_xlabel(x_label)
    ax.set_ylabel(force_mode_ylabel(force_convergence_mode))
    ax.set_title(title)
    finish_plot(fig, ax, output_path, line_count, legend_title, legend_outside=True)
    return True


def plot_combined_force_fields(
    histories: list[CaseHistory],
    output_path: Path,
    title: str,
    force_fields: list[str],
    legend_title: str,
    force_convergence_mode: str,
) -> bool:
    histories = [history for history in histories if history.forces is not None]
    if not histories:
        return False

    fig, ax = plt.subplots(figsize=(18, 10))
    line_count = 0
    x_label = "pseudo_step"

    for history_index, history in enumerate(sorted(histories, key=history_sort_key)):
        df = history.forces
        if df is None:
            continue

        x, current_x_label = get_force_x_data(df)
        if current_x_label != "pseudo_step" and x_label == "pseudo_step":
            x_label = current_x_label

        for field_index, force_field in enumerate(force_fields):
            column = find_column(df, force_field)
            if column is None:
                warn(
                    f"Requested force field '{force_field}' not found for {history.case_name}. "
                    f"Available columns: {list(df.columns)}"
                )
                continue

            raw_y = numeric_y(df, column)
            y = transform_force_series(raw_y, force_convergence_mode, history, force_field)
            mask = finite_mask(x, y)
            if not mask.any():
                continue

            ax.plot(
                x[mask],
                y[mask],
                label=(
                    f"{FAMILY_NAMES.get(history.family, f'Family {history.family}')} / "
                    f"{history.grid_id} / {force_field}"
                ),
                color=family_color(history.family, field_index),
                linestyle=FORCE_LINESTYLES.get(
                    force_field,
                    COMBINED_FORCE_LINESTYLES[field_index % len(COMBINED_FORCE_LINESTYLES)],
                ),
                marker=MARKERS[(history_index + field_index) % len(MARKERS)],
                markevery=max(mark_every(int(mask.sum())) * 2, 1),
                linewidth=2.0,
                markersize=4.5,
                alpha=0.92,
            )
            line_count += 1

    if line_count == 0:
        plt.close(fig)
        return False

    ax.set_xlabel(x_label)
    ax.set_ylabel(force_mode_ylabel(force_convergence_mode))
    ax.set_title(title)
    finish_plot(fig, ax, output_path, line_count, legend_title, legend_outside=True)
    return True


def is_clf05_variant_name(case_name: object) -> bool:
    name = str(case_name)
    return name.endswith("_clf05") or name.endswith("_clf05_10k")


def comparison_variant_label(history: CaseHistory) -> str:
    case_name = str(history.case_name)
    if case_name.endswith("_clf05_10k"):
        return "CLF 0.5 10k"
    if case_name.endswith("_clf05"):
        return "CLF 0.5 2k"
    if case_name.endswith("_10k"):
        return "10k"
    if case_name.endswith("_20k"):
        return "20k"
    return "baseline"


def comparison_sort_key(history: CaseHistory) -> tuple[int, str, float, int, str]:
    variant_rank = {
        "baseline": 0,
        "CLF 0.5 2k": 1,
        "10k": 1,
        "CLF 0.5 10k": 2,
        "20k": 3,
    }.get(
        comparison_variant_label(history),
        4,
    )
    return (
        *family_sort_key(history.family),
        history.grid_id,
        history.aoa_deg,
        variant_rank,
        history.case_name,
    )


def comparison_line_style(history: CaseHistory) -> tuple[float, float, bool]:
    if comparison_variant_label(history) == "baseline":
        return 1.45, 0.48, False
    if comparison_variant_label(history) in {"10k", "CLF 0.5 2k"}:
        return 2.0, 0.82, True
    if comparison_variant_label(history) == "CLF 0.5 10k":
        return 2.75, 0.98, True
    if comparison_variant_label(history) == "20k":
        return 2.8, 0.98, True
    return 2.45, 0.95, True


def plot_force_rerun_comparison(
    histories: list[CaseHistory],
    output_path: Path,
    title: str,
    force_fields: list[str],
    force_convergence_mode: str,
) -> bool:
    histories = [history for history in histories if history.forces is not None]
    if not histories:
        return False

    fig, ax = plt.subplots(figsize=(18, 10))
    line_count = 0
    x_label = "pseudo_step"

    for history_index, history in enumerate(sorted(histories, key=comparison_sort_key)):
        df = history.forces
        if df is None:
            continue

        x, current_x_label = get_force_x_data(df)
        if current_x_label != "pseudo_step" and x_label == "pseudo_step":
            x_label = current_x_label

        variant_label = comparison_variant_label(history)
        linewidth, alpha, use_marker = comparison_line_style(history)

        for field_index, force_field in enumerate(force_fields):
            column = find_column(df, force_field)
            if column is None:
                warn(
                    f"Requested force field '{force_field}' not found for {history.case_name}. "
                    f"Available columns: {list(df.columns)}"
                )
                continue

            raw_y = numeric_y(df, column)
            y = transform_force_series(raw_y, force_convergence_mode, history, force_field)
            mask = finite_mask(x, y)
            if not mask.any():
                continue

            ax.plot(
                x[mask],
                y[mask],
                label=(
                    f"{FAMILY_NAMES.get(history.family, f'Family {history.family}')} / "
                    f"{history.grid_id} / AoA {format_aoa_label(history.aoa_deg)} / "
                    f"{variant_label} / {force_field}"
                ),
                color=family_color(history.family, field_index),
                linestyle=FORCE_LINESTYLES.get(
                    force_field,
                    COMBINED_FORCE_LINESTYLES[field_index % len(COMBINED_FORCE_LINESTYLES)],
                ),
                marker=(
                    MARKERS[(history_index + field_index) % len(MARKERS)] if use_marker else None
                ),
                markevery=max(mark_every(int(mask.sum())) * 3, 1),
                linewidth=linewidth,
                markersize=4.5,
                alpha=alpha,
            )
            line_count += 1

    if line_count == 0:
        plt.close(fig)
        return False

    ax.set_xlabel(x_label)
    ax.set_ylabel(force_mode_ylabel(force_convergence_mode))
    ax.set_title(title)
    finish_plot(fig, ax, output_path, line_count, "Case / field", legend_outside=True)
    return True


def step_count_label(history: CaseHistory) -> str:
    if history.case_name.endswith("_10k"):
        return "10k"
    if history.case_name.endswith("_20k"):
        return "20k"
    return "2k"


def step_count_sort_key(history: CaseHistory) -> tuple[int, str]:
    rank = STEP_COUNT_RANKS.get(step_count_label(history), len(STEP_COUNT_RANKS))
    return rank, history.case_name


def step_count_line_style(history: CaseHistory) -> tuple[str, float, float, bool]:
    label = step_count_label(history)
    if label == "2k":
        return "#8c6bb1", 1.35, 0.45, False
    if label == "10k":
        return "#88419d", 2.05, 0.82, True
    if label == "20k":
        return "#67000d", 2.9, 0.98, True
    return family_color(history.family, 0), 2.0, 0.85, True


def plot_step_count_comparison(
    histories: list[CaseHistory],
    output_path: Path,
    title: str,
    force_fields: list[str],
    force_convergence_mode: str,
) -> bool:
    histories = [history for history in histories if history.forces is not None]
    if not histories:
        return False

    fig, ax = plt.subplots(figsize=(18, 10))
    line_count = 0
    x_label = "pseudo_step"

    for history_index, history in enumerate(sorted(histories, key=step_count_sort_key)):
        df = history.forces
        if df is None:
            continue

        x, current_x_label = get_force_x_data(df)
        if current_x_label != "pseudo_step" and x_label == "pseudo_step":
            x_label = current_x_label

        step_label = step_count_label(history)
        color, linewidth, alpha, use_marker = step_count_line_style(history)

        for field_index, force_field in enumerate(force_fields):
            column = find_column(df, force_field)
            if column is None:
                warn(
                    f"Requested force field '{force_field}' not found for {history.case_name}. "
                    f"Available columns: {list(df.columns)}"
                )
                continue

            raw_y = numeric_y(df, column)
            y = transform_force_series(raw_y, force_convergence_mode, history, force_field)
            mask = finite_mask(x, y)
            if not mask.any():
                continue

            ax.plot(
                x[mask],
                y[mask],
                label=(
                    f"{FAMILY_NAMES.get(history.family, f'Family {history.family}')} / "
                    f"{history.grid_id} / AoA {format_aoa_label(history.aoa_deg)} / "
                    f"{step_label} / {force_field}"
                ),
                color=color,
                linestyle=FORCE_LINESTYLES.get(
                    force_field,
                    COMBINED_FORCE_LINESTYLES[field_index % len(COMBINED_FORCE_LINESTYLES)],
                ),
                marker=(
                    MARKERS[(history_index + field_index) % len(MARKERS)] if use_marker else None
                ),
                markevery=max(mark_every(int(mask.sum())) * 3, 1),
                linewidth=linewidth,
                markersize=4.5,
                alpha=alpha,
            )
            line_count += 1

    if line_count == 0:
        plt.close(fig)
        return False

    ax.set_xlabel(x_label)
    ax.set_ylabel(force_mode_ylabel(force_convergence_mode))
    ax.set_title(title)
    finish_plot(fig, ax, output_path, line_count, "Step count / field", legend_outside=True)
    return True


def primary_force_variables(histories: list[CaseHistory]) -> list[str]:
    for variable in FORCE_VARIABLES:
        for history in histories:
            if history.forces is not None and find_column(history.forces, variable) is not None:
                return [variable]
    return ["CL"]


def group_histories_by_aoa(histories: list[CaseHistory]) -> dict[float, list[CaseHistory]]:
    groups: dict[float, list[CaseHistory]] = {}
    for history in histories:
        groups.setdefault(history.aoa_deg, []).append(history)
    return groups


def is_pointwise_force_group(histories: list[CaseHistory]) -> bool:
    families = {str(history.family) for history in histories}
    return bool(families) and families.issubset(POINTWISE_FAMILIES)


def group_histories_by_family_grid(
    histories: list[CaseHistory],
) -> dict[tuple[str, str], list[CaseHistory]]:
    groups: dict[tuple[str, str], list[CaseHistory]] = {}
    for history in histories:
        groups.setdefault((history.family, history.grid_id), []).append(history)
    return groups


def run_individual_outputs(
    histories: list[CaseHistory],
    plot_residuals: bool,
    plot_forces: bool,
    residual_fields: list[str] | None,
    force_convergence_mode: str,
    write_csv_copies: bool = True,
) -> tuple[int, int, int]:
    residual_plots = 0
    force_plots = 0
    failures = 0

    for history in sorted(histories, key=history_sort_key):
        case_stem = safe_filename(history.case_name)

        if plot_residuals:
            if write_csv_copies:
                write_csv_copy(
                    history.residuals,
                    CSV_RESIDUAL_DIR / f"{case_stem}_nonlinear_residuals.csv",
                    "nonlinear residuals",
                    history,
                )
            try:
                residual_plots += int(plot_individual_residuals(history, residual_fields))
            except Exception as exc:
                warn(
                    f"Could not plot residuals for {history.case_name}: "
                    f"{type(exc).__name__}: {exc}"
                )
                failures += 1

        if plot_forces:
            if write_csv_copies:
                write_csv_copy(
                    history.raw_forces,
                    CSV_FORCE_DIR / f"{case_stem}_total_forces.csv",
                    "total forces",
                    history,
                )
            try:
                force_plots += int(plot_individual_forces(history, force_convergence_mode))
            except Exception as exc:
                warn(
                    f"Could not plot forces for {history.case_name}: "
                    f"{type(exc).__name__}: {exc}"
                )
                failures += 1

    return residual_plots, force_plots, failures


def write_force_csv_copies(histories: list[CaseHistory]) -> None:
    for history in sorted(histories, key=history_sort_key):
        case_stem = safe_filename(history.case_name)
        write_csv_copy(
            history.raw_forces,
            CSV_FORCE_DIR / f"{case_stem}_total_forces.csv",
            "total forces",
            history,
        )


def write_residual_csv_copies(histories: list[CaseHistory]) -> None:
    for history in sorted(histories, key=history_sort_key):
        case_stem = safe_filename(history.case_name)
        write_csv_copy(
            history.residuals,
            CSV_RESIDUAL_DIR / f"{case_stem}_nonlinear_residuals.csv",
            "nonlinear residuals",
            history,
        )


def force_fields_filename(force_fields: list[str]) -> str:
    return "_".join(safe_filename(force_field) for force_field in force_fields)


def unique_histories(histories: list[CaseHistory]) -> list[CaseHistory]:
    unique: dict[str, CaseHistory] = {}
    for history in histories:
        unique.setdefault(history.case_name, history)
    return list(unique.values())


def history_lookup_by_name(histories: list[CaseHistory]) -> dict[str, CaseHistory]:
    return {history.case_name: history for history in histories}


def histories_with_baselines(
    reruns: list[CaseHistory],
    histories_by_name: dict[str, CaseHistory],
) -> list[CaseHistory]:
    group: list[CaseHistory] = []
    for rerun in sorted(reruns, key=comparison_sort_key):
        baseline_name = baseline_case_name(rerun.case_name)
        if baseline_name is not None:
            baseline = histories_by_name.get(baseline_name)
            if baseline is None:
                warn(
                    f"Baseline case '{baseline_name}' not available for rerun "
                    f"{rerun.case_name}; plotting rerun only."
                )
            else:
                group.append(baseline)
        group.append(rerun)
    return unique_histories(group)


def run_rerun_comparison_outputs(
    histories: list[CaseHistory],
    force_fields: list[str],
    force_convergence_mode: str,
) -> tuple[int, int, int]:
    residual_plots = 0
    force_plots = 0
    failures = 0
    histories_by_name = history_lookup_by_name(histories)
    fields_name = force_fields_filename(force_fields)
    mode_suffix = force_mode_filename_suffix(force_convergence_mode)
    title_mode = force_mode_comparison_title(force_convergence_mode)

    tenk_reruns = [
        history
        for history in histories
        if history.case_name.endswith("_10k")
        and not str(history.case_name).endswith("_clf05_10k")
        and history.grid_id in {"F1_B", "F2_B"}
        and abs(float(history.aoa_deg) - 25.0) < 1.0e-9
    ]
    if tenk_reruns:
        group = histories_with_baselines(tenk_reruns, histories_by_name)
        tenk_keys = sorted(
            {(history.family, history.grid_id) for history in tenk_reruns},
            key=lambda key: (*family_sort_key(key[0]), key[1]),
        )
        if len(tenk_keys) == 1:
            family, grid_id = tenk_keys[0]
            filename_prefix = f"f{safe_filename(family)}_{safe_filename(grid_id)}"
            title_group = f"F{family}/{grid_id}"
        else:
            filename_prefix = "pw_b"
            title_group = "PW B Grid"

        output_path = (
            COMBINED_FORCE_PW_B_10K_COMPARISON_DIR
            / f"forces_{filename_prefix}_aoa25_10k_comparison_{fields_name}{mode_suffix}.png"
        )
        title = f"CRM-HLS TC1: {title_mode}, {title_group}, AoA 25, " "2k vs 10k"
        try:
            force_plots += int(
                plot_force_rerun_comparison(
                    group,
                    output_path,
                    title,
                    force_fields,
                    force_convergence_mode,
                )
            )
        except Exception as exc:
            warn(f"Could not write PW B 10k comparison plot: {type(exc).__name__}: {exc}")
            failures += 1

    clf05_configs = [
        (
            "3",
            "F1_B",
            COMBINED_FORCE_F1_B_CLF05_COMPARISON_DIR,
            "f1_b",
            "F1_B",
        ),
        (
            "4",
            "F2_B",
            COMBINED_FORCE_F2_B_CLF05_COMPARISON_DIR,
            "f2_b",
            "F2_B",
        ),
    ]
    clf05_keys = {(family, grid_id) for family, grid_id, *_ in clf05_configs}
    clf05_reruns = [
        history
        for history in histories
        if is_clf05_variant_name(history.case_name)
        and (history.family, history.grid_id) in clf05_keys
    ]

    for family, grid_id, output_dir, filename_grid, title_grid in clf05_configs:
        grid_reruns = [
            history
            for history in clf05_reruns
            if history.family == family and history.grid_id == grid_id
        ]
        for aoa, reruns in sorted(group_histories_by_aoa(grid_reruns).items()):
            group = histories_with_baselines(reruns, histories_by_name)
            aoa_name = format_aoa_for_filename(aoa)
            output_path = (
                output_dir
                / f"forces_{filename_grid}_clf05_aoa{aoa_name}_{fields_name}{mode_suffix}.png"
            )
            title = (
                f"CRM-HLS TC1: {title_mode}, {title_grid}, AoA {format_aoa_label(aoa)}, "
                "CLF 0.5 2k vs 10k vs Baseline"
            )
            try:
                force_plots += int(
                    plot_force_rerun_comparison(
                        group,
                        output_path,
                        title,
                        force_fields,
                        force_convergence_mode,
                    )
                )
            except Exception as exc:
                warn(
                    f"Could not write {title_grid} CLF 0.5 comparison plot for "
                    f"AoA {format_aoa_label(aoa)}: {type(exc).__name__}: {exc}"
                )
                failures += 1

    for aoa, reruns in sorted(group_histories_by_aoa(clf05_reruns).items()):
        rerun_keys = {(history.family, history.grid_id) for history in reruns}
        if not clf05_keys.issubset(rerun_keys):
            continue

        group = histories_with_baselines(reruns, histories_by_name)
        aoa_name = format_aoa_for_filename(aoa)
        output_path = (
            COMBINED_FORCE_PW_B_CLF05_COMPARISON_DIR
            / f"forces_pw_b_clf05_aoa{aoa_name}_{fields_name}{mode_suffix}.png"
        )
        title = (
            f"CRM-HLS TC1: {title_mode}, PW B Grid, AoA {format_aoa_label(aoa)}, "
            "CLF 0.5 2k vs 10k vs Baseline"
        )
        try:
            force_plots += int(
                plot_force_rerun_comparison(
                    group,
                    output_path,
                    title,
                    force_fields,
                    force_convergence_mode,
                )
            )
        except Exception as exc:
            warn(
                f"Could not write PW B CLF 0.5 comparison plot for "
                f"AoA {format_aoa_label(aoa)}: {type(exc).__name__}: {exc}"
            )
            failures += 1

    if not tenk_reruns and not clf05_reruns:
        warn("No recognized PW B 10k or PW B CLF 0.5 rerun cases found for comparison plots.")

    return residual_plots, force_plots, failures


def run_step_count_comparison_outputs(
    histories: list[CaseHistory],
    force_fields: list[str],
    force_convergence_mode: str,
    family: str,
    grid_id: str,
    aoa: float,
) -> tuple[int, int, int]:
    residual_plots = 0
    force_plots = 0
    failures = 0

    histories_by_name = history_lookup_by_name(histories)
    group = []
    for case_name in step_count_case_names(family, grid_id, aoa):
        history = histories_by_name.get(case_name)
        if history is None:
            warn(f"Step-count comparison case '{case_name}' not available; continuing.")
            continue
        group.append(history)

    if not group:
        warn(
            f"No F{family}/{grid_id}/AoA {format_aoa_label(aoa)} step-count cases "
            "available for comparison plot."
        )
        return residual_plots, force_plots, failures

    fields_name = force_fields_filename(force_fields)
    mode_suffix = force_mode_filename_suffix(force_convergence_mode)
    title_mode = force_mode_comparison_title(force_convergence_mode)
    aoa_name = format_aoa_for_filename(aoa)
    family_grid_name = f"f{safe_filename(family)}_{safe_filename(grid_id)}"
    output_path = COMBINED_FORCE_STEP_COUNT_COMPARISON_DIR / (
        f"forces_{family_grid_name}_aoa{aoa_name}_2k_10k_20k_" f"{fields_name}{mode_suffix}.png"
    )
    title = (
        f"CRM-HLS TC1: {title_mode}, F{family}/{grid_id}, "
        f"AoA {format_aoa_label(aoa)}, "
        "2k vs 10k vs 20k"
    )

    try:
        force_plots += int(
            plot_step_count_comparison(
                group,
                output_path,
                title,
                force_fields,
                force_convergence_mode,
            )
        )
    except Exception as exc:
        warn(
            f"Could not write F{family}/{grid_id}/AoA {format_aoa_label(aoa)} "
            f"step-count comparison plot: {type(exc).__name__}: {exc}"
        )
        failures += 1

    return residual_plots, force_plots, failures


def run_combined_outputs(
    histories: list[CaseHistory],
    selected: pd.DataFrame,
    plot_residuals: bool,
    plot_forces: bool,
    residual_fields: list[str] | None,
    force_fields: list[str],
    combine_force_fields: bool,
    force_convergence_mode: str,
) -> tuple[int, int, int]:
    residual_plots = 0
    force_plots = 0
    failures = 0

    largest_selected = select_largest_meshes(selected, warn_missing=False)
    largest_case_ids = set(largest_selected["case_id"].astype(str))
    largest_histories = [history for history in histories if history.case_id in largest_case_ids]
    pointwise_force_group = is_pointwise_force_group(largest_histories)
    force_file_group = "pointwise" if pointwise_force_group else "largest_meshes"
    force_title_group = "Pointwise Meshes" if pointwise_force_group else "Largest Meshes"
    force_legend_title = "Pointwise mesh" if pointwise_force_group else "Largest mesh"
    force_mode_file_suffix = force_mode_filename_suffix(force_convergence_mode)
    force_mode_title = force_mode_title_suffix(force_convergence_mode)

    for aoa, group in sorted(group_histories_by_aoa(largest_histories).items()):
        aoa_name = format_aoa_for_filename(aoa)

        if plot_residuals:
            output_path = (
                COMBINED_RESIDUAL_LARGEST_DIR / f"residuals_largest_meshes_aoa{aoa_name}.png"
            )
            title = (
                "CRM-HLS Test Case 1: Nonlinear Residuals, Largest Meshes\n"
                f"AoA {format_aoa_label(aoa)}"
            )
            try:
                residual_plots += int(
                    plot_combined_residuals(group, output_path, title, residual_fields)
                )
            except Exception as exc:
                warn(
                    f"Could not write combined residual plot for AoA {format_aoa_label(aoa)}: "
                    f"{type(exc).__name__}: {exc}"
                )
                failures += 1

        if plot_forces:
            if combine_force_fields:
                force_name = "_".join(safe_filename(force_field) for force_field in force_fields)
                output_path = combined_force_group_dir(force_file_group, force_convergence_mode) / (
                    f"forces_{force_file_group}_aoa{aoa_name}_{force_name}"
                    f"{force_mode_file_suffix}.png"
                )
                title = (
                    f"CRM-HLS TC1: Force Convergence, {force_title_group}, AoA "
                    f"{format_aoa_label(aoa)}{force_mode_title}"
                )
                try:
                    force_plots += int(
                        plot_combined_force_fields(
                            group,
                            output_path,
                            title,
                            force_fields,
                            force_legend_title,
                            force_convergence_mode,
                        )
                    )
                except Exception as exc:
                    warn(
                        f"Could not write combined force-fields plot for "
                        f"AoA {format_aoa_label(aoa)}: {type(exc).__name__}: {exc}"
                    )
                    failures += 1
            else:
                for force_field in force_fields:
                    force_name = safe_filename(force_field)
                    output_path = combined_force_group_dir(
                        force_file_group, force_convergence_mode
                    ) / (
                        f"forces_{force_file_group}_aoa{aoa_name}_{force_name}"
                        f"{force_mode_file_suffix}.png"
                    )
                    title = (
                        f"CRM-HLS TC1: {force_field} Force Convergence, {force_title_group}, "
                        f"AoA {format_aoa_label(aoa)}{force_mode_title}"
                    )
                    try:
                        force_plots += int(
                            plot_combined_forces(
                                group,
                                output_path,
                                title,
                                force_field,
                                force_legend_title,
                                force_convergence_mode,
                            )
                        )
                    except Exception as exc:
                        warn(
                            f"Could not write combined {force_field} force plot for "
                            f"AoA {format_aoa_label(aoa)}: {type(exc).__name__}: {exc}"
                        )
                        failures += 1

    for (family, grid_id), group in sorted(
        group_histories_by_family_grid(histories).items(),
        key=lambda item: (*family_sort_key(item[0][0]), item[0][1]),
    ):
        family_grid = f"{safe_filename(family)}_{safe_filename(grid_id)}"

        if plot_residuals:
            output_path = COMBINED_RESIDUAL_ALL_AOA_DIR / f"residuals_{family_grid}_all_aoa.png"
            title = (
                "CRM-HLS Test Case 1: Nonlinear Residuals, All AoAs\n"
                f"{FAMILY_NAMES.get(family, f'Family {family}')} / {grid_id}"
            )
            try:
                residual_plots += int(
                    plot_combined_residuals(group, output_path, title, residual_fields)
                )
            except Exception as exc:
                warn(
                    f"Could not write all-AoA residual plot for family {family}, grid {grid_id}: "
                    f"{type(exc).__name__}: {exc}"
                )
                failures += 1

    return residual_plots, force_plots, failures


def main() -> None:
    args = parse_args()
    step_count_target = step_count_filter_values(args) if args.compare_step_counts else None

    plot_residuals = args.plot_residuals or not args.plot_forces
    plot_forces = args.plot_forces or not args.plot_residuals
    write_combined = args.combined or not args.individual
    write_individual = args.individual or not args.combined
    residual_fields = None if args.residual_fields is None else split_values(args.residual_fields)
    force_fields = split_values(args.force_fields) if args.force_fields is not None else ["CL"]
    if not force_fields:
        warn("No force fields requested with --force-fields; defaulting to CL.")
        force_fields = ["CL"]

    registry = load_registry()
    selected = apply_filters(registry, args)
    if args.compare_baseline:
        selected = expand_with_baselines(selected, registry)
    if args.compare_step_counts:
        selected = select_step_count_cases(selected, *step_count_target)

    case_name_filters = split_values(args.case_name_contains)
    if (
        args.compare_baseline
        and case_name_filters == ["_clf05"]
        and not split_values(args.family)
        and not split_values(args.grid_id)
    ):
        selected = selected[
            (selected["family"] == "4") & (selected["grid_id"] == "F2_B")
        ].reset_index(drop=True)

    selected_families = {str(family) for family in selected["family"].unique()}
    if (
        write_combined
        and plot_forces
        and not plot_residuals
        and not write_individual
        and selected_families
        and selected_families.issubset(POINTWISE_FAMILIES)
        and not split_values(args.grid_id)
        and not split_values(args.case_id)
        and not split_values(args.case_name_contains)
        and not args.compare_step_counts
        and not args.largest_only
    ):
        selected = select_largest_meshes(selected, warn_missing=True).reset_index(drop=True)

    print(f"Total cases in registry: {len(registry)}")
    print(f"Cases selected: {len(selected)}")

    if selected.empty:
        print()
        print("Final summary")
        print("number of cases selected: 0")
        print("number of residual plots written: 0")
        print("number of force plots written: 0")
        print("number of failures: 0")
        return

    ensure_output_dirs()

    if args.local_results_only:
        histories, failures = load_local_histories(
            selected=selected,
            need_residuals=plot_residuals,
            need_forces=plot_forces,
        )
    else:
        histories, failures = fetch_histories(
            selected=selected,
            need_residuals=plot_residuals,
            need_forces=plot_forces,
        )

    if plot_residuals and not args.local_results_only:
        write_residual_csv_copies(histories)

    residual_plots = 0
    force_plots = 0

    if write_individual:
        counts = run_individual_outputs(
            histories,
            plot_residuals,
            plot_forces,
            residual_fields,
            args.force_convergence_mode,
            write_csv_copies=not args.local_results_only,
        )
        residual_plots += counts[0]
        force_plots += counts[1]
        failures += counts[2]

    if write_combined and plot_forces and not write_individual and not args.local_results_only:
        write_force_csv_copies(histories)

    handled_comparison_forces = False
    if write_combined and plot_forces and args.compare_baseline:
        counts = run_rerun_comparison_outputs(
            histories,
            force_fields,
            args.force_convergence_mode,
        )
        residual_plots += counts[0]
        force_plots += counts[1]
        failures += counts[2]
        handled_comparison_forces = True

    if write_combined and plot_forces and args.compare_step_counts:
        counts = run_step_count_comparison_outputs(
            histories,
            force_fields,
            args.force_convergence_mode,
            *step_count_target,
        )
        residual_plots += counts[0]
        force_plots += counts[1]
        failures += counts[2]
        handled_comparison_forces = True

    if write_combined:
        counts = run_combined_outputs(
            histories,
            selected,
            plot_residuals,
            plot_forces and not handled_comparison_forces,
            residual_fields,
            force_fields,
            args.combine_force_fields,
            args.force_convergence_mode,
        )
        residual_plots += counts[0]
        force_plots += counts[1]
        failures += counts[2]

    print()
    print("Final summary")
    print(f"number of cases selected: {len(selected)}")
    print(f"number of residual plots written: {residual_plots}")
    print(f"number of force plots written: {force_plots}")
    print(f"number of failures: {failures}")


if __name__ == "__main__":
    main()
