# Missing Evidence for a Stronger Temporal-Convergence Claim

1. **Multiple physical time steps:** only `dt = 0.0025 CT` is completed and
   verified. Matched 200/400/800-step-per-CT AoA 35 branches are in progress;
   all three results are required before an observed-order study is possible.
2. **Complete inner residual histories:** nonlinear residual endpoint histories
   are now local for the completed continuation segments, but not every inner
   subiteration or separate mean-flow/turbulence loop is exposed.
3. **Controlled subiteration settings:** there are not three matched cases with
   equivalent dt, duration, cutoff, and averaging but different inner limits.
4. **Selected-case surface time series at AoA 10, 25, and 35:** no verified
   multi-snapshot sequence is tied by case ID to the selected force histories,
   so Cp/Cf window-convergence maps cannot be made. Other local time sequences
   found during inventory: AoA 15 (35 timestamps; results/paraview_surfaces/15_case-5d0216aa-ba18-49b5-b88e-ed061362aa1a), AoA 30 (35 timestamps; skin friction/30 aoa hybrid).
5. **Longer averaging where diagnostics remain sensitive:** 10-CT production
   extensions for AoA 20, 25, 30, and 35 are in progress.
6. **Matched time-step results:** the submitted AoA 35 coarse/medium/fine runs
   must complete before formal time-step and dt-PSD comparisons can be made.

This analysis command is local-only and does not submit cases. The separate
run-submission ledger records the branches now in progress.
