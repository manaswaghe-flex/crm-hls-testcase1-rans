# CRM-HLS HRLES/DDES Temporal-Convergence Assessment

## Scope

- Fixed-AoA HRLES/DDES on nominal `R.1.TC1.04 / F2_D`.
- AoA 10, 15, 20, 25, 30, and 35 degrees.
- One verified nondimensional physical time step: `0.0025 CT` (400 steps/CT).
- Current stitched durations: AoA 10: 17.5 CT, AoA 15: 17.5 CT, AoA 20: 17.5 CT, AoA 25: 17.5 CT, AoA 30: 17.5 CT, AoA 35: 31.25 CT.
- Submission reporting values are means over the final 3 CT.

## Paper-Guided Criteria

The assessment removes startup transients before evaluating integrated CL, CD,
and corrected pitching moment; compares multiple terminal averaging windows;
checks successive-block means and fluctuation levels; and examines spectra only
where a defensible oscillatory component exists. Inner/subiteration convergence
and physical-time-step convergence are separate questions. Residual reduction is
supporting evidence rather than a substitute for coefficient convergence.

These are fixed-angle cases. No angle-of-attack hysteresis, upstroke/downstroke,
reattachment-cycle, or dynamic-stall convergence plots are produced.

## Available Evidence

| aoa_deg | total_CT | recommended_transient_cutoff_CT | mean_window_stable | variance_window_stable | overall_evidence_status |
| --- | --- | --- | --- | --- | --- |
| 10 | 17.5 | 5.75 | True | False | MEAN_STABLE_DT_UNVERIFIED |
| 15 | 17.5 | 4.375 | True | False | MEAN_STABLE_DT_UNVERIFIED |
| 20 | 17.5 | 14.5 | False | False | INSUFFICIENT_DURATION |
| 25 | 17.5 | 14.5 | False | False | INSUFFICIENT_DURATION |
| 30 | 17.5 | 14.5 | False | False | INSUFFICIENT_DURATION |
| 35 | 31.25 | 28.25 | False | False | INSUFFICIENT_DURATION |

The force exports contain unsmoothed CL/CD/CMy records. Nonlinear residual
endpoint histories are local for the completed continuation segments, but every
inner subiteration and separate mean-flow/turbulence loops are not exposed.
Only one completed/verified dt exists. CMy is corrected exactly once by `2.4`
in derived data; raw files remain unchanged.

## Coefficient-History Stationarity

| aoa_deg | CD | CL | CMy_corrected |
| --- | --- | --- | --- |
| 10 | STATIONARY | MARGINALLY_STATIONARY | STATIONARY |
| 15 | STATIONARY | STATIONARY | MARGINALLY_STATIONARY |
| 20 | DRIFTING | DRIFTING | DRIFTING |
| 25 | STATIONARY | STATIONARY | DRIFTING |
| 30 | DRIFTING | DRIFTING | DRIFTING |
| 35 | DRIFTING | DRIFTING | DRIFTING |

`STATIONARY` denotes <=1% spread among the final three 1-CT block means and
<=20% coefficient of variation in their RMS levels. `MARGINALLY_STATIONARY`
uses <=2% and <=40%. These are transparent analysis diagnostics, not official
HLPW6 grading criteria.

## Averaging-Window Adequacy

Difference between the published final-3-CT mean and the analysis-tail reference
mean:

| aoa_deg | CD final-3CT vs tail [%] | CL final-3CT vs tail [%] | CMy final-3CT vs tail [%] |
| --- | --- | --- | --- |
| 10 | 0.5282 | 0.1580 | 0.5604 |
| 15 | 0.7920 | 0.3066 | 0.6548 |
| 20 | 0.0000 | 0.0000 | 0.0000 |
| 25 | 0.0000 | 0.0000 | 0.0000 |
| 30 | 0.0000 | 0.0000 | 0.0000 |
| 35 | 0.0000 | 0.0000 | 0.0000 |

For rows where `transient_cutoff_supported` is false in the Available Evidence
table, the final-3-CT start is only a fallback analysis boundary. A zero in this
table then reflects comparison of the 3-CT mean with itself and is **not** evidence
of stationarity. Shorter-window sensitivity and block diagnostics remain the
relevant evidence for those cases.

Autocorrelation-adjusted standard errors, not min/max ranges, are used as the
primary HRLES mean uncertainty in the RANS comparison.

## Frequency and Cycle Adequacy

| aoa_deg | CD | CL | CMy_corrected |
| --- | --- | --- | --- |
| 10 | QUASI_PERIODIC | BROADBAND | BROADBAND |
| 15 | BROADBAND | BROADBAND | BROADBAND |
| 20 | NARROWBAND_PERIODIC | NARROWBAND_PERIODIC | NARROWBAND_PERIODIC |
| 25 | NARROWBAND_PERIODIC | NARROWBAND_PERIODIC | DRIFT_DOMINATED |
| 30 | NARROWBAND_PERIODIC | NARROWBAND_PERIODIC | NARROWBAND_PERIODIC |
| 35 | NARROWBAND_PERIODIC | NARROWBAND_PERIODIC | DRIFT_DOMINATED |

A dominant cycle is reported only for a >=6 dB-prominent Welch peak with at
least approximately three periods in the post-cutoff interval. Broadband,
drifting, and short records are labeled rather than forced into a periodic model.

## Inner/Subiteration Convergence

**Not fully demonstrated.** Partial coefficient and nonlinear-residual endpoints
by pseudo step permit first-to-final and representative-step diagnostics. Every
inner subiteration and separate mean-flow/turbulence loops are absent, so the
paper's complete residual-drop distributions and separate turbulence-subiteration
test cannot be reproduced.

## Physical-Time-Step Convergence

**FORMAL_TIME_STEP_CONVERGENCE_NOT_DEMONSTRATED.** One completed dt cannot
establish an observed order or second-order temporal accuracy. Matched
200/400/800-step-per-CT AoA 35 branches are in progress.

## Surface-Field Convergence

Qualitative final surface files exist. Time sequences were inventoried, but the
selected AoA 10, 25, and 35 force cases do not have verified case-matched
snapshot sequences suitable for last-1/2/3-CT Cp/Cf window maps. Surface
statistical convergence is therefore not claimed.

## AoA 35 Conclusion

Evidence status: **INSUFFICIENT_AVERAGING_DURATION**.

- final-3-CT means remain sensitive to the terminal window
- no common stationary cutoff is supported across CL, CD, and corrected CMy; the final-3-CT start is an analysis fallback
- inner residual convergence is not available
- only one physical dt is available
- surface-window convergence is not available for the selected AoA 35 force case

This status is deliberately weaker than "temporally converged" because dt,
complete inner convergence, and selected-case surface statistics are not verified.

## Runs In Progress and Remaining Evidence

- Await the matched AoA 35 200/400/800-step-per-CT branches and compare equal 7-CT windows.
- Await the 10-CT AoA 20, 25, 30, and 35 production extensions, then repeat the stationarity and averaging-window tests.
- Save complete nonlinear/mean-flow/turbulence residuals and coefficient histories by subiteration.
- Save case-matched Cp/Cf snapshots throughout the stationary tail for AoA 10, 25, and 35.

This analysis command is local-only; submitted IDs are recorded in
`outputs/run_submission/hrles_temporal_extension_and_dt_study_20260811.md`.

## Overall Conclusion

**INSUFFICIENT_EVIDENCE**
