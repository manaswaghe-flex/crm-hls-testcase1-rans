# AoA 15 HeldenMesh D-Grid Volume Slices

Generated: 2026-08-13

## Scope

This comparison matches the HeldenMesh presentation directly:

- Family 1 / Series 3 D (`3d`, fixed HeldenMesh, approximately 38M cells)
- Family 2 / Series 4 D (`4d`, adapted HeldenMesh, approximately 34M cells)
- AoA 15 deg

Rendered cuts:

- airfoil cut through the wing near outboard bracket 2
- leading-edge cut through the wing near outboard bracket 2
- horizontal cross-section through outboard bracket 2

The outboard-bracket-2 station is `y = 62.701 in` in the 10% model
coordinates. Both grids use identical cut locations, orthographic cameras,
white backgrounds, and a fixed Mach range of `0.00..0.45`.

## Volume-Output Forks

| Grid | Selected parent | Result child | Child ID | Outcome |
| --- | --- | --- | --- | --- |
| Series 3 D / `3d` | `tc1_f1_3d_aoa15_icc10k` | `tc1_f1_3d_aoa15_volume1step` | `case-f8ed6723-612e-4974-8241-75919ba9aac0` | Completed; downloaded and rendered |
| Series 4 D / `4d` | `tc1_f2_4d_aoa15_icc20k` | `tc1_f2_4d_aoa15_volume1step_retry1` | `case-0eb79c67-1894-4821-900d-77a6c01ab62c` | Completed; downloaded and rendered |

The original post-ICC parent cases were not modified.

The initial Series 4 D child, `tc1_f2_4d_aoa15_volume1step`
(`case-b4da9e9f-1f79-45ec-8dd7-1d498fde7854`), failed during Flow360 cloud
mesh preprocessing before the solver ran. Flow360 then tried to reuse that
failed resource, so a fresh one-step child was created from the same parent.
No data from the failed child is used here.

## Source Data

| Grid | Volume archive | Extracted ParaView dataset | Surface dataset directory |
| --- | --- | --- | --- |
| Series 3 D | `outputs/volume_outputs/raw/tc1_f1_3d_aoa15_volume1step/volumes.tar.gz` (823,360,002 bytes) | `outputs/volume_outputs/extracted/tc1_f1_3d_aoa15_volume1step/volume.pvtu` | `outputs/volume_outputs/source_surfaces/tc1_f1_3d_aoa15_volume1step/` |
| Series 4 D | `outputs/volume_outputs/raw/tc1_f2_4d_aoa15_volume1step_retry1/volumes.tar.gz` (569,366,672 bytes) | `outputs/volume_outputs/extracted/tc1_f2_4d_aoa15_volume1step_retry1/volume.pvtu` | `outputs/volume_outputs/source_surfaces/tc1_f2_4d_aoa15_volume1step_retry1/` |

Both volume datasets expose `Mach` as a point-data array. Surface pieces were
used to mask solid geometry and give the mesh and Mach panels matching outlines.

## Cut Definitions

| Cut | Origin | Normal | View plane |
| --- | --- | --- | --- |
| Airfoil section | `(60, 62.701, -0.5)` | `(0, 1, 0)` | x-z |
| Leading-edge section | `(49, 64, -1.8)` | `(1, 0, 0)` | y-z |
| Bracket cross-section | `(50, 64, -2)` | `(0, 0, 1)` | x-y |

All Mach panels use the fixed range `0.00..0.45`, the same Turbo lookup table,
white backgrounds, orthographic cameras, and a horizontal color bar placed in
unused whitespace.

## Workflow

- ParaView renderer:
  `scripts/plotting_analysis/render_aoa15_d_grid_volume_slices_paraview.py --mesh-set helden`
- Contact-sheet composer:
  `scripts/plotting_analysis/compose_aoa15_d_grid_volume_slices.py --mesh-set helden`
- Submission provenance:
  `outputs/run_submission/aoa15_helden_d_volume_output_forks.csv`

Generated contact sheets:

- `aoa15_helden_airfoil_section_mesh_mach.png`
- `aoa15_helden_leading_edge_mesh_mach.png`
- `aoa15_helden_bracket_cross_section_mesh_mach.png`

The 12 source panels are under `individual/`; their source cases, slice
coordinates, discovered arrays, Mach range, and output paths are recorded in
`render_manifest.csv`.

## Validation

- 12 of 12 individual panels were written at 1500 x 1000 pixels.
- 3 of 3 two-family contact sheets were written and visually inspected.
- All Mach panels are nonblank and use the same numeric color range.
- Mesh and Mach panels use matched cut locations and camera framing.
- Both families show the expected wing/slat/bracket geometry at the selected
  outboard-bracket-2 cuts.

Contact-sheet SHA-256 checksums:

- `43b4df54d46c1a9e2e2dbb1ab4a57a8370e4c5388c55b8b4c7d1806dec312738`
  `aoa15_helden_airfoil_section_mesh_mach.png`
- `820615ec0fb86a170bbc61aa0c8ccb174cfcd64b956fa31d129ea20c72774398`
  `aoa15_helden_leading_edge_mesh_mach.png`
- `3b84755c6a1a146087a8f47e193ffb6427e973f2b2153d5c6013bfb71a4d4b37`
  `aoa15_helden_bracket_cross_section_mesh_mach.png`
