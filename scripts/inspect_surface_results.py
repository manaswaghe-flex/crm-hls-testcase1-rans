import argparse
from pathlib import Path

import flow360 as fl


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs" / "surface_results"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-id", required=True)
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    case = fl.Case.from_cloud(args.case_id)

    print("Case info:")
    print(case.info)

    print("\nAvailable case.results attributes:")
    result_attrs = [name for name in dir(case.results) if not name.startswith("_")]
    for name in result_attrs:
        print("-", name)

    print("\nTrying likely surface result accessors...")

    candidates = [
        "surfaces",
        "surface",
        "surface_output",
        "surface_outputs",
        "surface_solution",
        "surface_solutions",
    ]

    for name in candidates:
        if not hasattr(case.results, name):
            continue

        result = getattr(case.results, name)
        print()
        print(f"Found case.results.{name}: {result}")

        for method_name in ["download", "as_dataframe", "values"]:
            if hasattr(result, method_name):
                print(f"  has .{method_name}")

        if hasattr(result, "download"):
            try:
                out_path = OUTPUT_DIR / f"{args.case_id}_{name}"
                print(f"  trying download to {out_path}")
                result.download(to_folder=out_path, overwrite=True)
                print(f"  downloaded to {out_path}")
            except Exception as exc:
                print(f"  download failed: {type(exc).__name__}: {exc}")

        if hasattr(result, "as_dataframe"):
            try:
                df = result.as_dataframe()
                print(df.head())
                print(df.columns)
            except Exception as exc:
                print(f"  dataframe failed: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()