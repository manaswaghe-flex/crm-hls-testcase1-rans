#!/usr/bin/env python3
"""Submit each configured grid chain in one TC1 family."""

import argparse
from pathlib import Path
import subprocess
import sys

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common_paths import REPO_ROOT

ROOT = REPO_ROOT


FAMILY_GRIDS = {
    1: ["3a", "3b", "3c", "3d", "3e", "3f"],
    2: ["4a", "4b", "4c", "4d", "4e", "4f"],
    3: ["F1_A", "F1_B", "F1_C", "F1_D"],
    4: ["F2_A", "F2_B", "F2_C", "F2_D"],
}


def run_command(command: list[str]) -> None:
    print()
    print("=" * 100)
    print("Running:")
    print(" ".join(command))
    print("=" * 100)

    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Submit all runnable grids in one family sequentially."
    )
    parser.add_argument("--family", type=int, required=True, choices=sorted(FAMILY_GRIDS))
    parser.add_argument("--submit", action="store_true")
    parser.add_argument(
        "--start-at",
        help="Optional grid ID to start from, useful for resuming. Example: F1_C or 4d.",
    )
    parser.add_argument(
        "--stop-after",
        help="Optional grid ID to stop after. Example: F1_C or 4d.",
    )
    args = parser.parse_args()

    grids = FAMILY_GRIDS[args.family]

    if args.start_at:
        if args.start_at not in grids:
            raise ValueError(f"--start-at {args.start_at} is not in family {args.family}: {grids}")
        grids = grids[grids.index(args.start_at) :]

    if args.stop_after:
        if args.stop_after not in grids:
            raise ValueError(f"--stop-after {args.stop_after} is not in selected grids: {grids}")
        grids = grids[: grids.index(args.stop_after) + 1]

    print(f"Selected family {args.family}")
    print(f"Grid order: {', '.join(grids)}")

    if not args.submit:
        print()
        print("Dry run only. Add --submit to run the family chain.")

    for grid_id in grids:
        command = [
            sys.executable,
            "scripts/operations/submit_aoa_chain.py",
            "--family",
            str(args.family),
            "--grid-id",
            grid_id,
        ]

        if args.submit:
            command.append("--submit")

        run_command(command)

    print()
    print(f"Family {args.family} chain complete.")


if __name__ == "__main__":
    main()
