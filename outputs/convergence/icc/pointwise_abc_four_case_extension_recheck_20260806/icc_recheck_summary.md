# Pointwise A/B/C Four-Case Extension ICC Recheck

Generated: 2026-08-06

All four 20,000-step continuation children completed in Flow360 and were freshly downloaded before this recheck. Each ICC history is the full registry parent-to-child chain, not the child segment alone.

The parent and child segments use different native CMy reference lengths. Flow360 metadata confirms that the parents use `[30, 72, 30] in` (72-inch y moment length) and the new children use `[72, 30, 72] in` (correct 30-inch y moment length). Parent CMy is therefore multiplied by 72/30, while child CMy is left native. This avoids double-correcting the new results.

## Criteria

1. Mean: W20/W10/W5 mean spread < 1% for CL, CD, and corrected CMy.
2. W20 slope: abs(normalized W20 slope) <= 1e-4 for CL, CD, and corrected CMy. Slope ordering is ignored.
3. SD: either W20 relative SD < 1% for all coefficients (steady route), or W20/W10/W5 SD spread < 1% for all coefficients with established oscillation evidence (oscillatory route).

## Case Results

| case | Mean | W20 slope | SD | Overall | Fails |
| --- | --- | --- | --- | --- | --- |
| F1_A @ 25 | FAIL | PASS | PASS | FAIL | MEAN |
| F1_B @ 25 | PASS | PASS | FAIL | FAIL | SD |
| F1_B @ 35 | PASS | FAIL | FAIL | FAIL | W20_SLOPE+SD |
| F1_C @ 25 | PASS | PASS | FAIL | FAIL | SD |

## Before And After

| case | Mean before | Mean after | Slope before | Slope after | SD before | SD after | Overall |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1_A @ 25 | FAIL | FAIL | PASS | PASS | PASS | PASS | FAIL -> FAIL |
| F1_B @ 25 | PASS | PASS | FAIL | PASS | FAIL | FAIL | FAIL -> FAIL |
| F1_B @ 35 | PASS | PASS | FAIL | FAIL | FAIL | FAIL | FAIL -> FAIL |
| F1_C @ 25 | PASS | PASS | FAIL | PASS | FAIL | FAIL | FAIL -> FAIL |

## Coefficient Numbers

| case | coefficient | mean spread | mean | slope20 | slope | W20 SD | steady SD | SD spread | osc SD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1_A @ 25 | CL | 0.000236923% | PASS | 5.5999784e-05 | PASS | 0.0185967% | PASS | 0.260613% | PASS |
| F1_A @ 25 | CD | 0.000471957% | PASS | 2.2847557e-05 | PASS | 0.0366137% | PASS | 0.0254749% | PASS |
| F1_A @ 25 | CMy | 1.27107% | FAIL | -5.4328279e-05 | PASS | 102.148% | FAIL | 0.277149% | PASS |
| F1_B @ 25 | CL | 0.00100864% | PASS | -9.1824051e-05 | PASS | 0.007639% | PASS | 21.739% | FAIL |
| F1_B @ 25 | CD | 0.00070069% | PASS | -1.3896476e-05 | PASS | 0.0176393% | PASS | 17.5943% | FAIL |
| F1_B @ 25 | CMy | 0.258933% | PASS | -2.1202231e-05 | PASS | 7.2611% | FAIL | 1.48411% | FAIL |
| F1_B @ 35 | CL | 0.0810931% | PASS | 0.023813842 | FAIL | 0.283626% | PASS | 52.246% | FAIL |
| F1_B @ 35 | CD | 0.0207119% | PASS | -0.0014684905 | FAIL | 0.0724675% | PASS | 40.3659% | FAIL |
| F1_B @ 35 | CMy | 0.305568% | PASS | 0.00483889 | FAIL | 1.28041% | FAIL | 41.4357% | FAIL |
| F1_C @ 25 | CL | 0.000564751% | PASS | -6.9021469e-05 | PASS | 0.0198474% | PASS | 2.34148% | FAIL |
| F1_C @ 25 | CD | 0.000454214% | PASS | -2.1760133e-06 | PASS | 0.0483003% | PASS | 1.71139% | FAIL |
| F1_C @ 25 | CMy | 0.066037% | PASS | -7.2546609e-06 | PASS | 16.241% | FAIL | 0.238524% | PASS |

## Result Quality

- Direct child histories healthy: 4 / 4.
- Non-finite force values: 0.
- Non-finite residual values: 0.
- Non-positive residual values: 0.
- Force/residual endpoint matches: 4 / 4.
- No direct child has an adjacent residual jump above four decades in W20.
- Maximum corrected-CMy discontinuity at a parent/child boundary: 2.87666e-05.

## Updated All-Case Counts

- Full three-requirement passes: 41 -> 41 of 120.
- Mean+SD passes when slope is ignored: 96 -> 96 of 120.
- The other 116 physical cases are unchanged from the 2026-07-24 audit.

## Files

- `icc_case_recheck.csv`: one row per extended physical case.
- `icc_coefficient_recheck.csv`: coefficient-level gate values and pass/fail flags.
- `icc_window_metrics.csv`: W20/W10/W5 means, slopes, and SD values.
- `result_quality.csv`: direct child and stitched-history quality checks.
- `cmy_reference_length_audit.csv`: cloud-verified parent/child moment-length vectors and applied CMy treatment.
- `cmy_boundary_continuity.csv`: corrected parent-final versus native child-first CMy continuity check.
- `before_after.csv`: July 24 versus August 6 comparison.
- `updated_all_120_case_table.csv`: prior 120-case table with these four rows replaced.
