from pathlib import Path
import argparse
import subprocess
import sys


from common_paths import REPO_ROOT


ROOT = REPO_ROOT


def run_command(command: list[str]) -> None:
    print()
    print("=" * 100)
    print("Running:")
    print(" ".join(command))
    print("=" * 100)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Upload mesh, run forked AoA chain, collect lift coefficients, and plot CL vs AoA."
    )
    parser.add_argument("--family", type=int, required=True)
    parser.add_argument("--grid-id", "--grid_id", dest="grid_id", required=True)
    parser.add_argument("--volume-mesh-id")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument(
        "--skip-collect",
        action="store_true",
        help="Skip collecting lift coefficients after the run.",
    )
    parser.add_argument(
        "--skip-plot",
        action="store_true",
        help="Skip plotting after collection.",
    )
    args = parser.parse_args()

    chain_command = [
        sys.executable,
        "scripts/operations/submit_aoa_chain.py",
        "--family",
        str(args.family),
        "--grid-id",
        args.grid_id,
    ]

    if args.volume_mesh_id:
        chain_command.extend(["--volume-mesh-id", args.volume_mesh_id])

    if args.submit:
        chain_command.append("--submit")

    run_command(chain_command)

    if not args.submit:
        print()
        print("Dry run completed. Add --submit to actually upload/run/collect/plot.")
        return

    if not args.skip_collect:
        run_command([sys.executable, "scripts/plotting_analysis/collect_lift_coeffs.py"])

    if not args.skip_plot:
        run_command([sys.executable, "scripts/plotting_analysis/plot_lift_coeffs.py"])

    print()
    print("Pipeline complete.")


if __name__ == "__main__":
    main()
