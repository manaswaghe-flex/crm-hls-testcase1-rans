import csv
import hashlib
import sys
from pathlib import Path

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from submission_selection import load_submission_selection  # noqa: E402


DATASET_ROOT = (
    REPO_ROOT / "outputs" / "hlpw6_submission" / "004_FlexCompute_Flow360" / "004_TC1_R_01"
)
STAGED_ROOT = (
    REPO_ROOT
    / "outputs"
    / "submission_validation"
    / "06_submission_files"
    / "relocked_staging"
    / "004_FlexCompute_Flow360"
    / "004_TC1_R_01"
)

EXPECTED_DAT_FILES = {
    "FM.dat",
    "gridconvergence_FM.dat",
    "nominalgrid_cpcf.dat",
    "nominalgrid_iterative.dat",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def test_retained_histories_match_selection_lock_exactly() -> None:
    lock = load_submission_selection()

    expected_forces = {Path(path).name for path in lock["force_csv"]}
    expected_residuals = {Path(path).name for path in lock["residual_csv"]}
    actual_forces = {
        path.name for path in (REPO_ROOT / "outputs/convergence/csv/forces").glob("*.csv")
    }
    actual_residuals = {
        path.name for path in (REPO_ROOT / "outputs/convergence/csv/residuals").glob("*.csv")
    }

    assert len(lock) == 120
    assert expected_forces == actual_forces
    assert expected_residuals == actual_residuals


def test_active_registry_and_run_matrix_have_unique_identity_keys() -> None:
    registry = pd.read_csv(REPO_ROOT / "data/processed/case_registry.csv")
    run_matrix = pd.read_csv(REPO_ROOT / "data/processed/run_matrix.csv")
    lock = load_submission_selection()

    assert len(registry) == 371
    assert not registry["case_name"].duplicated().any()
    assert not registry.loc[registry["case_id"].notna(), "case_id"].duplicated().any()
    assert set(lock["selected_case_id"]).issubset(set(registry["case_id"]))
    assert set(lock["selected_case_status"]) == {"COMPLETED"}

    assert len(run_matrix) == 132
    assert not run_matrix.duplicated(["family", "grid_id", "aoa_deg"]).any()


def test_canonical_submission_matches_reviewed_staging() -> None:
    assert {path.name for path in DATASET_ROOT.glob("*.dat")} == EXPECTED_DAT_FILES
    assert {path.name for path in STAGED_ROOT.glob("*.dat")} == EXPECTED_DAT_FILES

    for filename in EXPECTED_DAT_FILES:
        assert (DATASET_ROOT / filename).read_bytes() == (STAGED_ROOT / filename).read_bytes()


def test_flowviz_manifest_matches_all_durable_images() -> None:
    flowviz_root = DATASET_ROOT / "FlowViz"
    with (flowviz_root / "flowviz_manifest.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) == 24
    assert len(list(flowviz_root.rglob("*.png"))) == 24
    assert {(row["family"], int(row["aoa_deg"])) for row in rows} == {
        (f"Family {family}", aoa) for family in range(1, 5) for aoa in (10, 15, 20, 25, 30, 35)
    }

    for row in rows:
        image = DATASET_ROOT / row["copied_path"]
        assert image.is_file(), image
        assert image.stat().st_size == int(row["size_bytes"])
        assert sha256(image) == row["sha256"]
