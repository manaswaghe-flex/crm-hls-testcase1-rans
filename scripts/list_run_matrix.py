from pathlib import Path
import yaml
import csv


ROOT = Path(__file__).resolve().parents[1]

def load_yaml(path: Path) -> dict:
    with path.open("r") as f:
        return yaml.safe_load(f)


def format_aoa_for_name(aoa: float) -> str:
    text = str(aoa).replace(".", "p").replace("-", "m")
    if text.endswith("p0"):
        text = text[:-2]
    return text

def make_case_name(family: int, grid_id: str, aoa: float) -> str:
    return f"tc1_f{family}_{grid_id}_aoa{format_aoa_for_name(aoa)}"

def main() -> None:
    grids_path = ROOT / "configs" / "grids.yaml"
    testcase_path = ROOT / "configs" / "testcase1.yam)l"
    aoa_path = ROOT / "configs" / "aoa_sweep.yaml"


    print(f"reading grids from {grids_path}")
    grids_cfg = load_yaml(grids_path)

    print(f"reading testcase from {testcase_path}")
    testcase_cfg = load_yaml(testcase_path)

    print(f"reading aoa sweep from {aoa_path}")
    aoa_cfg = load_yaml(aoa_path)
    print()

    max_nodes = testcase_cfg["skip_rules"]["max_nodes"]
    aoas = aoa_cfg["angles_of_attack_deg"]

    runnable_cases = []
    skipped_grids = []

    for family in grids_cfg["grid_families"]:
        family_id = family["family"]

        for grid in family["grids"]:
            mesh_path = ROOT / grid["mesh_path"]
            node_count = int(grid["node_count"])

            if node_count > max_nodes:
                skipped_grids.append(
                    {
                        "family": family_id,
                        "grid_id": grid["id"],
                        "grid_name": grid["name"],
                        "node_count": node_count,
                        "reason": f"node_count exceeds {max_nodes}",
                    }
                )
                continue

            if not mesh_path.exists():
                skipped_grids.append(
                    {
                        "family": family_id,
                        "grid_id": grid["id"],
                        "grid_name": grid["name"],
                        "node_count": node_count,
                        "reason": f"mesh file not found at {mesh_path}",
                    }
                )
                continue

            for aoa in aoas:
                runnable_cases.append(
                    {
                    "case_name": make_case_name(family_id, grid['id'], aoa),
                    "family": family_id,
                    "grid_id": grid["id"],
                    "grid_name": grid["name"],
                    "source_name": grid["source_name"],
                    "aoa_deg": aoa,
                    "mesh_path": grid["mesh_path"],
                    "node_count": node_count,
                    "cell_count": grid["cell_count"],
                    }
                )
    
    print(f"Total runnable cases: {len(runnable_cases)}")
    print("=========================================")
    for case in runnable_cases:
        print(
            f"{case['case_name']} | "
            f"family={case['family']} | "
            f"grid={case['grid_id']} | "
            f"aoa={case['aoa_deg']} | "
            f"mesh={case['mesh_path']}"
        )

    print()
    print("Skipped grids")
    print("=========================================")
    for grid in skipped_grids:
        print(
            f"family={grid['family']} grid={grid['grid_id']} "
            f"nodes={grid['node_count']} | {grid['reason']}"
        )

    output_path = ROOT / "data" / "processed" / "run_matrix.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if runnable_cases:
        with output_path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=runnable_cases[0].keys())
            writer.writeheader()
            writer.writerows(runnable_cases)
        
        print()
        print(f"Wrote run matrix to: {output_path}")
    else:
        print()
        print("No runnable cases found. run_matrix.csv not created.")

if __name__ == "__main__":
    main()


