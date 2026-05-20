from pathlib import Path
import argparse
import subprocess
import sys
from submit_cases import load_run_matrix



ROOT = Path(__file__).resolve().parents[1]


FAMILY_GRIDS = {
    1: ["3a", "3b", "3c", "3d", "3e", "3f"],
    2: ["4a", "4b", "4c", "4d", "4e", "4f"],
    3: ["F1_A", "F1_B", "F1_C", "F1_D"],
    4: ["F2_A", "F2_B", "F2_C", "F2_D"],
}



def get_family_grid_ids(family: int) -> list[str]:
    rows = load_run_matrix()
    grid_ids = []

    for row in rows:
        if int(row["family"]) != family:
            continue

        grid_id = row["grid_id"]
        if grid_id not in grid_ids:
            grid_ids.append(grid_id)

    if not grid_ids:
        raise ValueError(
            f"No grids found for family {family}. "
            "Run python scripts/list_run_matrix.py and check configs/grids.yaml."
        )

    return grid_ids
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
        grids = grids[grids.index(args.start_at):]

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
            "scripts/submit_aoa_chain.py",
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




# from pathlib import Path
# import argparse
# import subprocess
# import sys

# from submit_cases import load_run_matrix


# ROOT = Path(__file__).resolve().parents[1]


# def get_family_grid_ids(family: int) -> list[str]:
#     rows = load_run_matrix()
#     grid_ids = []

#     for row in rows:
#         if int(row["family"]) != family:
#             continue

#         grid_id = row["grid_id"]
#         if grid_id not in grid_ids:
#             grid_ids.append(grid_id)

#     if not grid_ids:
#         raise ValueError(
#             f"No grids found for family {family}. "
#             "Run `python scripts/list_run_matrix.py` and check configs/grids.yaml."
#         )

#     return grid_ids


# def run_command(command: list[str]) -> None:
#     print()
#     print("=" * 100, flush=True)
#     print("Running:", flush=True)
#     print(" ".join(command), flush=True)
#     print("=" * 100, flush=True)

#     subprocess.run(command, cwd=ROOT, check=True)


# def main() -> None:
#     print("submit_family_chain.py started", flush=True)

#     parser = argparse.ArgumentParser(
#         description="Submit all runnable grids in one family sequentially."
#     )
#     parser.add_argument("--family", type=int, required=True)
#     parser.add_argument("--submit", action="store_true")
#     parser.add_argument("--start-at")
#     parser.add_argument("--stop-after")
#     args = parser.parse_args()

#     grids = get_family_grid_ids(args.family)

#     if args.start_at:
#         if args.start_at not in grids:
#             raise ValueError(
#                 f"--start-at {args.start_at} is not in family {args.family}: {grids}"
#             )
#         grids = grids[grids.index(args.start_at):]

#     if args.stop_after:
#         if args.stop_after not in grids:
#             raise ValueError(
#                 f"--stop-after {args.stop_after} is not in selected grids: {grids}"
#             )
#         grids = grids[: grids.index(args.stop_after) + 1]

#     print(f"Selected family {args.family}", flush=True)
#     print(f"Grid order: {', '.join(grids)}", flush=True)

#     if not args.submit:
#         print("Dry run only. Add --submit to run the family chain.", flush=True)

#     for grid_id in grids:
#         command = [
#             sys.executable,
#             "scripts/submit_aoa_chain.py",
#             "--family",
#             str(args.family),
#             "--grid-id",
#             grid_id,
#         ]

#         if args.submit:
#             command.append("--submit")

#         run_command(command)

#     print()
#     print(f"Family {args.family} chain complete.", flush=True)


# if __name__ == "__main__":
#     main()