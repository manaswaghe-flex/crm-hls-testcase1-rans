# AoA 15 Pointwise A-Grid Volume Slices

Updated: 2026-08-14

## Scope

This set compares the non-finest Pointwise A grids at AoA 15:

- Family 3 / `F1_A`
- Family 4 / `F2_A`

The render uses the same three outboard-bracket planes, orthographic cameras,
white background, and fixed Mach range `0.00..0.45` as the D-grid and finest
mesh comparisons.

## Sources

| Grid | Locked parent | Slice child | Child ID | Final status |
| --- | --- | --- | --- | --- |
| F1_A | `tc1_f3_F1_A_aoa15_icc20k` | `tc1_f3_F1_A_aoa15_slices1step` | `case-e49bc18d-6d06-4fac-b1ae-8b85be67b0bd` | COMPLETED |
| F2_A | `tc1_f4_F2_A_aoa15_icc20k` | `tc1_f4_F2_A_aoa15_slices1step` | `case-b60839fd-9f26-47fe-9af2-d3d8eb0f157c` | COMPLETED |

The completed parent surface archives were downloaded and extracted to:

- `outputs/surface_outputs/extracted/tc1_f3_F1_A_aoa15_icc20k/`
- `outputs/surface_outputs/extracted/tc1_f4_F2_A_aoa15_icc20k/`

Each surface archive exposes 10 ParaView-readable files with `Cf`, `CfVec`,
`Cp`, and `yPlus`; these provide the body intersections in the volume-slice
views.

The completed native slice archives were downloaded to:

- `outputs/volume_outputs/raw_slices/tc1_f3_F1_A_aoa15_slices1step/slices.tar.gz`
- `outputs/volume_outputs/raw_slices/tc1_f4_F2_A_aoa15_slices1step/slices.tar.gz`

Each archive passed `gzip -t` and contains three PVTU/VTU pairs named for
`airfoil_section`, `leading_edge`, and `bracket_cross_section`. The extracted
files are under `outputs/volume_outputs/extracted_slices/`.

## Rendered Contact Sheets

- `aoa15_pointwise_a_airfoil_section_mesh_mach.png`
  SHA256 `2b7c9c5980eb9926f692fb0afdc038f59d51fc741bd00621629158c64130afb9`
- `aoa15_pointwise_a_leading_edge_mesh_mach.png`
  SHA256 `a6c76349b4ae281e02140f0452cd0ab95ba3b191a0b57732c09d29318a5f7894`
- `aoa15_pointwise_a_bracket_cross_section_mesh_mach.png`
  SHA256 `3c018763ccc2b4771ccda1ad47d7ca97ee4979d2e50f9fed279627cf77665651`

## Validation

- 12 individual panels written: two grids x three stations x mesh/Mach.
- Three `3104 x 2368` RGB contact sheets written.
- All render-manifest rows have `status=written` and `input_kind=slice`.
- Every selected slice reports a `Mach` point array.
- All Mach panels use the shared range `0.00..0.45` and matched station cameras.
- Full-resolution visual inspection found no blank panels, clipped geometry,
  obstructed color bars, or inconsistent orientation.
