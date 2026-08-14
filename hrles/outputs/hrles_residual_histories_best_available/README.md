# Best-Available HRLES Residual Histories

These figures use the same completed production case chains as the best-available HRLES force-history plots.
Residual rows are stitched by their cumulative `physical_step`; every segment is checked against its exact
expected step range before it is accepted. No pending production extension or time-step-study branch is used.

For a time-accurate calculation, the nonlinear solve restarts at each physical step. The upper panel therefore
shows the final exported residual checkpoint at each physical step, while the lower panel shows the residual
reduction from the initial to final exported checkpoint. These exports contain sparse checkpoints rather than
every inner pseudo-iteration, so they support an endpoint-convergence assessment but not a complete inner trace.

| AoA | Expected steps | Observed steps | Starts at 0 | Continuous | Missing ranges | Cases |
| ---: | ---: | ---: | :---: | :---: | --- | --- |
| 10 | 7000 | 7000 | True | True | none | `case-c86e7a6d-ef7f-4ab2-be63-80112449db5d<br>case-a32c1629-8ef5-4240-95e3-0af9b7978ec1` |
| 15 | 7000 | 7000 | True | True | none | `case-98b75fdf-f507-4b53-9efb-f626845458cf<br>case-5d0216aa-ba18-49b5-b88e-ed061362aa1a` |
| 20 | 7000 | 7000 | True | True | none | `case-fb985faf-696f-4c98-833b-6c771864760f<br>case-4cfa8356-7b9f-42b9-bd46-c0793d8871d8` |
| 25 | 7000 | 7000 | True | True | none | `case-7c0813fb-8490-469a-a78e-f3cb4058b349<br>case-e5835a3b-269f-4af2-91f2-e8daa320c253` |
| 30 | 7000 | 7000 | True | True | none | `case-649f918f-11e0-459f-8ffb-e680662e68ce<br>case-de1205d9-1f15-433c-a150-4d459e2e6c1e` |
| 35 | 12500 | 12500 | True | True | none | `case-c458eba8-a86d-4861-acc9-8f7b95ae61c0<br>case-93a84659-26fa-4d3b-9491-d563ab938598<br>case-8431ae18-88d3-45f3-a8c9-4672cae8a513` |

`coverage.csv` is the machine-readable answer to whether every AoA begins at iteration 0.
`segment_manifest.csv` records every source case, local CSV, row count, and validation result.
