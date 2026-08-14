# HRLES Temporal Extension and Time-Step Study

Submitted: 2026-08-11 EDT

Project: `prj-28f73a2f-547a-4f1c-a9ae-b5391dd7c8a8`

Mesh: `vm-b5aaf082-acac-4fb8-82bc-b8efbd192046`

## Corrected Production Histories

The user-supplied IDs exposed continuation chains that were not present in the
original YAML. Production statistics now use the longest completed physical
histories, not the one-step format-conversion endpoints.

| AoA | Completed statistical segment | Cumulative history | User-supplied reference endpoint |
| ---: | --- | ---: | --- |
| 10 | `case-a32c1629-8ef5-4240-95e3-0af9b7978ec1` | 7,000 steps / 17.5 CT | `case-fa579458-eedc-4224-a195-eacc12667b60` |
| 15 | `case-5d0216aa-ba18-49b5-b88e-ed061362aa1a` | 7,000 steps / 17.5 CT | `case-ec6471ee-a85a-4635-ad7e-efb428719632` |
| 20 | `case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8` | 7,000 steps / 17.5 CT | `case-8b11cc89-fa53-4735-969c-5e8896963e17` |
| 25 | `case-e5835a3b-269f-4af2-91f2-e8daa320c253` | 7,000 steps / 17.5 CT | `case-801904ec-9f2a-4d86-992f-f985e2e56dcc` |
| 30 | `case-de1205d9-1f15-433c-a150-4d459e2e6c1e` | 7,000 steps / 17.5 CT | `case-edcd94af-13d0-401a-9817-d68fae9247a1` |
| 35 | `case-8431ae18-88d3-45f3-a8c9-4672cae8a513` | 12,500 steps / 31.25 CT | same supplied full-history ID |

AoA 10-30 are stitched as 3,500-step parent plus 3,500-step continuation.
AoA 35 is stitched as 3,500 + 4,500 + 4,500 steps.

## ParaView Format Audit

- Long-run surface archives are `.pvtu/.vtu` for AoA 15, 20, 25, and 30.
- The long-run AoA 10 and AoA 35 surface archives are `.szplt` sequences.
- ParaView final-state conversion endpoints exist for AoA 10 and 35; the AoA
  35 endpoint used locally is `case-c583e097-7cd9-4e90-8b5c-278389f41ca3`.
- Every newly submitted matched AoA 35 study branch explicitly sets
  `VolumeOutput`, `SurfaceOutput`, and `IsosurfaceOutput` to `paraview`.

## Submitted Cases

| Purpose | AoA | Child | Resolution | Added duration | Analysis role |
| --- | ---: | --- | --- | ---: | --- |
| Redundant stale-parent branch | 25 | `case-cc7fa0dd-a990-451d-a7f6-6222a4dfa15b` | 400 steps/CT | 7 CT | Exclude; absent from project tree |
| Redundant stale-parent branch | 30 | `case-7b3a2ccf-ff74-40b9-8c43-cb8ba8b5329e` | 400 steps/CT | 7 CT | Exclude; absent from project tree |
| Medium-dt matched study | 35 | `case-c7b40247-3634-42c0-a10b-150df6ea718c` | 400 steps/CT | 7 CT | Keep |
| Coarse-dt matched study | 35 | `case-c87931b1-4817-4f8e-b4cf-1db925734b3c` | 200 steps/CT | 7 CT | Keep |
| Fine-dt matched study | 35 | `case-c239dd0c-b2c3-4310-970e-8cc3858c05ba` | 800 steps/CT | 7 CT | Keep |
| Production extension | 20 | `case-482b84a3-61c2-486b-a0f2-f340ab406c67` | 400 steps/CT | 10 CT | Keep; final 11,000 steps |
| Production extension | 25 | `case-e5437733-5e9a-4b11-a19f-53c3fd4fc6e1` | 400 steps/CT | 10 CT | Keep; final 11,000 steps |
| Production extension | 30 | `case-2284663c-5276-48e3-b5ac-ae8ad9c86e8f` | 400 steps/CT | 10 CT | Keep; final 11,000 steps |
| Production extension | 35 | `case-157bac90-0993-4f32-943f-f6c82f1588ea` | 400 steps/CT | 10 CT | Keep; final 16,500 steps |

The three retained AoA 35 branches start from the same completed 8,000-step,
20-CT parent state. They use matched 7-CT durations and 200/400/800 steps per CT.
The four production extensions start from the longest completed statistical
parents and add 10 CT for the cases that still lack a common stationary tail.

The first matched-study IDs (`case-1b6f3108-195c-481a-86dc-351e7e7fa0ab`,
`case-74474a2b-290c-402b-839f-34ebd2e6d379`, and
`case-9082b66f-1bd4-4b40-ad19-bc7c7dddaeea`) returned HTTP 409 and were absent
from the project tree during the final audit. They were replaced by the three
live IDs listed above. The two redundant stale-parent IDs were also absent and
require no further cloud action.

## Output and Retrieval

- Surface snapshots are configured every 0.1 CT: every 20, 40, or 80 physical
  steps for the 200, 400, or 800 steps/CT branches.
- Volume output remains every 100 physical steps; isosurface output every 20.
- `max_pseudo_steps` remains 50. No grid, model, freestream, or reference
  geometry setting was changed.
- Completed production continuation forces and nonlinear-residual endpoint
  histories were pulled on 2026-08-11.
- Large surface archives already present locally were not downloaded again.

The normal plotting workflow excludes every non-production case set. The
time-step branches must be compared separately after all three complete.
