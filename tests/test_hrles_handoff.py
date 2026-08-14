import csv
import hashlib
import json
from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
HRLES_ROOT = REPO_ROOT / "hrles"
RESULTS_ROOT = HRLES_ROOT / "results"
OUTPUTS_ROOT = HRLES_ROOT / "outputs"

AOAS = {10, 15, 20, 25, 30, 35}
COMPLETED_CASE_IDS = {
    "case-c86e7a6d-ef7f-4ab2-be63-80112449db5d",
    "case-98b75fdf-f507-4b53-9efb-f626845458cf",
    "case-fb985faf-696f-4c98-833b-6c771864760f",
    "case-7c0813fb-8490-469a-a78e-f3cb4058b349",
    "case-649f918f-11e0-459f-8ffb-e680662e68ce",
    "case-c458eba8-a86d-4861-acc9-8f7b95ae61c0",
    "case-a32c1629-8ef5-4240-95e3-0af9b7978ec1",
    "case-5d0216aa-ba18-49b5-b88e-ed061362aa1a",
    "case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8",
    "case-e5835a3b-269f-4af2-91f2-e8daa320c253",
    "case-de1205d9-1f15-433c-a150-4d459e2e6c1e",
    "case-93a84659-26fa-4d3b-9491-d563ab938598",
    "case-8431ae18-88d3-45f3-a8c9-4672cae8a513",
}
LONGEST_COMPLETED_SEGMENTS = {
    10: "case-a32c1629-8ef5-4240-95e3-0af9b7978ec1",
    15: "case-5d0216aa-ba18-49b5-b88e-ed061362aa1a",
    20: "case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8",
    25: "case-e5835a3b-269f-4af2-91f2-e8daa320c253",
    30: "case-de1205d9-1f15-433c-a150-4d459e2e6c1e",
    35: "case-8431ae18-88d3-45f3-a8c9-4672cae8a513",
}


def case_id_from_result(path: Path) -> str:
    return "case-" + path.stem.rsplit("_case-", 1)[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def test_hrles_config_preserves_project_mesh_and_follow_on_cases() -> None:
    config_path = HRLES_ROOT / "config/flow360_cases.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))

    project = config["projects"]["hrles_meters"]
    assert project["project_id"] == "prj-28f73a2f-547a-4f1c-a9ae-b5391dd7c8a8"
    assert project["mesh_id"] == "vm-b5aaf082-acac-4fb8-82bc-b8efbd192046"

    case_sets = config["case_sets"]
    assert case_sets["hrles_ddes_meters_400tpc_11000steps"]["case_ids"] == {
        "20": "case-482b84a3-61c2-486b-a0f2-f340ab406c67",
        "25": "case-e5437733-5e9a-4b11-a19f-53c3fd4fc6e1",
        "30": "case-2284663c-5276-48e3-b5ac-ae8ad9c86e8f",
    }
    assert case_sets["hrles_ddes_meters_400tpc_16500steps"]["case_ids"] == {
        "35": "case-157bac90-0993-4f32-943f-f6c82f1588ea"
    }


def test_completed_force_and_residual_segments_are_closed() -> None:
    force_files = set(RESULTS_ROOT.glob("total_forces_aoa_*_case-*.csv"))
    residual_files = set(RESULTS_ROOT.glob("nonlinear_residuals_aoa_*_case-*.csv"))

    assert len(force_files) == 13
    assert len(residual_files) == 13
    assert {case_id_from_result(path) for path in force_files} == COMPLETED_CASE_IDS
    assert {case_id_from_result(path) for path in residual_files} == COMPLETED_CASE_IDS


def test_combined_force_history_uses_longest_completed_segments() -> None:
    aggregate = RESULTS_ROOT / "unsteady_total_forces_all_aoa.csv"
    selected: dict[int, set[str]] = {}
    with aggregate.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            selected.setdefault(int(float(row["aoa"])), set()).add(row["case_id"])

    assert set(selected) == AOAS
    assert selected == {aoa: {case_id} for aoa, case_id in LONGEST_COMPLETED_SEGMENTS.items()}


def test_hrles_curated_figures_cover_all_aoas() -> None:
    force_dir = OUTPUTS_ROOT / "hrles_force_histories_best_available"
    skin_dir = OUTPUTS_ROOT / "skin_friction/hrles/cfvec_views/top"

    force_aoas = {
        int(path.name.split("aoa", 1)[1].split("_", 1)[0])
        for path in force_dir.glob("tc1_hrles_aoa*_CL_CD_CMy_vs_physical_step.png")
    }
    skin_aoas = {
        int(path.name.split("aoa", 1)[1].split("_", 1)[0])
        for path in skin_dir.glob("tc1_hrles_aoa*_all_body_CfVec_top.png")
    }

    assert force_aoas == AOAS
    assert skin_aoas == AOAS


def test_hybrid_fm_is_six_rows_with_corrected_cmy_sidecar() -> None:
    dataset = OUTPUTS_ROOT / "hlpw6_submission/004_FlexCompute_Flow360/004_TC1_H_01"
    fm_path = dataset / "FM.dat"
    data_rows = [
        line for line in fm_path.read_text(encoding="utf-8").splitlines() if line.startswith(" ")
    ]
    metadata = json.loads((dataset / "FM.dat.cmy_normalization.json").read_text(encoding="utf-8"))

    assert len(data_rows) == 6
    assert {int(float(line.split()[0])) for line in data_rows} == AOAS
    assert metadata["cmy_normalization_factor"] == 2.4
    assert metadata["cmy_normalization_status"] == "corrected"
    assert "not a final submission lock" in (OUTPUTS_ROOT / "hlpw6_submission/README.md").read_text(
        encoding="utf-8"
    )


def test_hrles_handoff_manifest_closes_over_retained_files() -> None:
    manifest_path = HRLES_ROOT / "HANDOFF_MANIFEST.csv"
    with manifest_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    actual_files = {
        str(path.relative_to(REPO_ROOT))
        for path in HRLES_ROOT.rglob("*")
        if path.is_file() and path != manifest_path and "__pycache__" not in path.parts
    }
    assert len(rows) == 232
    assert {row["path"] for row in rows} == actual_files

    for row in rows:
        path = REPO_ROOT / row["path"]
        assert path.stat().st_size == int(row["size_bytes"])
        assert sha256(path) == row["sha256"]
