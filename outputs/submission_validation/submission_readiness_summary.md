# HLPW6 TC1 Flow360 RANS Submission Validation

## Scope

- Pointwise F1/F2 primary validation (F1_A-D and F2_A-D).
- Nominal grid: F2_D.
- AoA: 10, 15, 20, 25, 30, and 35 deg.
- Selected public TC1_R references: NASA FUN3D 016 RANS nominal/fine grid, Embraer 027 Flow360 RANS nominal grid.

## CMy correction

Historical cases used `[30, 72, 30]` inches, so Flow360 normalized CMy by 72 inches. HLPW6 requires the 30-inch MAC. All derived Flow360 CMy values are therefore multiplied once by `72/30 = 2.4`.
Zero CFD cases were rerun. Raw downloaded CSVs remain unchanged. CL, CD, CMx, and CMz remain unchanged. Future-case configuration uses `[72, 30, 72]` inches and 2160 in^2.

## Force and moment sweeps

The locked Pointwise table contains 48 complete grid/AoA selections with exact case names and IDs. All six AoA values are present for all eight Pointwise grids. Missing public points remain missing and were not interpolated.
The plots provide low/moderate-AoA, peak-lift, and AoA 35 context without applying the Flow360 CMy correction to external participants.

## Grid convergence

- CD Pointwise F1 AoA 10: `NOT_FLATTENING`, finest relative difference 0.0654%, GCC not demonstrated.
- CD Pointwise F1 AoA 15: `MONOTONIC_FLATTENING`, finest relative difference 0.14653%, GCC suggested.
- CD Pointwise F1 AoA 20: `MONOTONIC_FLATTENING`, finest relative difference 0.055425%, GCC suggested.
- CD Pointwise F1 AoA 25: `NOT_FLATTENING`, finest relative difference 2.6371%, GCC not demonstrated.
- CD Pointwise F1 AoA 30: `OSCILLATORY_FLATTENING`, finest relative difference 0.19649%, GCC suggested.
- CD Pointwise F1 AoA 35: `OSCILLATORY_FLATTENING`, finest relative difference 0.16722%, GCC suggested.
- CD Pointwise F2 AoA 10: `OSCILLATORY_FLATTENING`, finest relative difference 0.068352%, GCC suggested.
- CD Pointwise F2 AoA 15: `MONOTONIC_FLATTENING`, finest relative difference 0.037473%, GCC suggested.
- CD Pointwise F2 AoA 20: `OSCILLATORY_FLATTENING`, finest relative difference 0.013385%, GCC suggested.
- CD Pointwise F2 AoA 25: `NOT_FLATTENING`, finest relative difference 0.072242%, GCC not demonstrated.
- CD Pointwise F2 AoA 30: `OSCILLATORY_FLATTENING`, finest relative difference 0.15131%, GCC suggested.
- CD Pointwise F2 AoA 35: `MONOTONIC_FLATTENING`, finest relative difference 0.10229%, GCC suggested.
- CL Pointwise F1 AoA 10: `MONOTONIC_FLATTENING`, finest relative difference 0.1139%, GCC suggested.
- CL Pointwise F1 AoA 15: `MONOTONIC_FLATTENING`, finest relative difference 0.24774%, GCC suggested.
- CL Pointwise F1 AoA 20: `MONOTONIC_FLATTENING`, finest relative difference 0.13189%, GCC suggested.
- CL Pointwise F1 AoA 25: `NOT_FLATTENING`, finest relative difference 10.842%, GCC not demonstrated.
- CL Pointwise F1 AoA 30: `MONOTONIC_FLATTENING`, finest relative difference 0.011463%, GCC suggested.
- CL Pointwise F1 AoA 35: `NOT_FLATTENING`, finest relative difference 0.75564%, GCC not demonstrated.
- CL Pointwise F2 AoA 10: `MONOTONIC_FLATTENING`, finest relative difference 0.084985%, GCC suggested.
- CL Pointwise F2 AoA 15: `MONOTONIC_FLATTENING`, finest relative difference 0.22793%, GCC suggested.
- CL Pointwise F2 AoA 20: `MONOTONIC_FLATTENING`, finest relative difference 0.042045%, GCC suggested.
- CL Pointwise F2 AoA 25: `MONOTONIC_FLATTENING`, finest relative difference 0.031798%, GCC suggested.
- CL Pointwise F2 AoA 30: `OSCILLATORY_FLATTENING`, finest relative difference 0.15272%, GCC suggested.
- CL Pointwise F2 AoA 35: `NOT_FLATTENING`, finest relative difference 0.83617%, GCC not demonstrated.
- CMy Pointwise F1 AoA 10: `OSCILLATORY_FLATTENING`, finest relative difference 0.18868%, GCC suggested.
- CMy Pointwise F1 AoA 15: `MONOTONIC_FLATTENING`, finest relative difference 0.98055%, GCC suggested.
- CMy Pointwise F1 AoA 20: `MONOTONIC_FLATTENING`, finest relative difference 0.58903%, GCC suggested.
- CMy Pointwise F1 AoA 25: `NOT_FLATTENING`, finest relative difference 104.83%, GCC not demonstrated.
- CMy Pointwise F1 AoA 30: `OSCILLATORY_FLATTENING`, finest relative difference 1.1205%, GCC suggested.
- CMy Pointwise F1 AoA 35: `MONOTONIC_FLATTENING`, finest relative difference 1.2965%, GCC suggested.
- CMy Pointwise F2 AoA 10: `OSCILLATORY_FLATTENING`, finest relative difference 0.33577%, GCC suggested.
- CMy Pointwise F2 AoA 15: `MONOTONIC_FLATTENING`, finest relative difference 0.70381%, GCC suggested.
- CMy Pointwise F2 AoA 20: `OSCILLATORY_FLATTENING`, finest relative difference 0.54159%, GCC suggested.
- CMy Pointwise F2 AoA 25: `NOT_FLATTENING`, finest relative difference 1.4569%, GCC not demonstrated.
- CMy Pointwise F2 AoA 30: `OSCILLATORY_FLATTENING`, finest relative difference 3.9022%, GCC suggested.
- CMy Pointwise F2 AoA 35: `NOT_FLATTENING`, finest relative difference 1.8649%, GCC not demonstrated.

Flattening is a sequence-shape observation, not automatic proof of formal asymptotic grid convergence. AoA 35 is post-stall and must be treated cautiously.

## Iterative convergence and ICC

- F1_D AoA 10: 12000 iterations, CL `PASS_STEADY`, CD `NEEDS_MORE_ITERATIONS`, CMy `PASS_STEADY`, overall `MIXED`, fallback=False, further iterations recommended=True.
- F1_D AoA 15: 12000 iterations, CL `NEEDS_MORE_ITERATIONS`, CD `NEEDS_MORE_ITERATIONS`, CMy `NEEDS_MORE_ITERATIONS`, overall `NEEDS_MORE_ITERATIONS`, fallback=False, further iterations recommended=True.
- F1_D AoA 20: 12000 iterations, CL `NEEDS_MORE_ITERATIONS`, CD `NEEDS_MORE_ITERATIONS`, CMy `NEEDS_MORE_ITERATIONS`, overall `NEEDS_MORE_ITERATIONS`, fallback=False, further iterations recommended=True.
- F1_D AoA 25: 12000 iterations, CL `NEEDS_MORE_ITERATIONS`, CD `NEEDS_MORE_ITERATIONS`, CMy `NEEDS_MORE_ITERATIONS`, overall `NEEDS_MORE_ITERATIONS`, fallback=False, further iterations recommended=True.
- F1_D AoA 30: 12000 iterations, CL `PASS_STEADY`, CD `PASS_STEADY`, CMy `PASS_STEADY`, overall `PASS_STEADY`, fallback=False, further iterations recommended=False.
- F1_D AoA 35: 32000 iterations, CL `NEEDS_MORE_ITERATIONS`, CD `PASS_STEADY`, CMy `NEEDS_MORE_ITERATIONS`, overall `MIXED`, fallback=False, further iterations recommended=True.
- F2_D AoA 10: 12000 iterations, CL `PASS_STEADY`, CD `PASS_STEADY`, CMy `NEEDS_MORE_ITERATIONS`, overall `MIXED`, fallback=True, further iterations recommended=True.
- F2_D AoA 15: 12000 iterations, CL `PASS_STEADY`, CD `NEEDS_MORE_ITERATIONS`, CMy `NEEDS_MORE_ITERATIONS`, overall `MIXED`, fallback=True, further iterations recommended=True.
- F2_D AoA 20: 12000 iterations, CL `NEEDS_MORE_ITERATIONS`, CD `NEEDS_MORE_ITERATIONS`, CMy `NEEDS_MORE_ITERATIONS`, overall `NEEDS_MORE_ITERATIONS`, fallback=True, further iterations recommended=True.
- F2_D AoA 25: 12000 iterations, CL `NEEDS_MORE_ITERATIONS`, CD `NEEDS_MORE_ITERATIONS`, CMy `NEEDS_MORE_ITERATIONS`, overall `NEEDS_MORE_ITERATIONS`, fallback=True, further iterations recommended=True.
- F2_D AoA 30: 12000 iterations, CL `PASS_STEADY`, CD `PASS_STEADY`, CMy `NEEDS_MORE_ITERATIONS`, overall `MIXED`, fallback=True, further iterations recommended=True.
- F2_D AoA 35: 42000 iterations, CL `NEEDS_MORE_ITERATIONS`, CD `NEEDS_MORE_ITERATIONS`, CMy `NEEDS_MORE_ITERATIONS`, overall `NEEDS_MORE_ITERATIONS`, fallback=True, further iterations recommended=True.

ICC is advisory. Passing does not prove the exact grid solution, and failing does not invalidate a solution; a failure indicates more iterations may help.

## Surface FlowViz

Cp images complete: True. Cf images complete: True. Fallback scalar images: 12. Fixed camera and common Cp/Cf ranges are recorded in the FlowViz manifest.
Qualitative separation patterns should be interpreted from the images; no quantitative separation location is inferred here.

## Submission-file validation

All expected staged files present: True. Pointwise FM rows pass source validation: True. CMy is corrected once, CL/CD are unchanged from locked source rows, and checksums are recorded.
Staging path: `outputs/submission_validation/06_submission_files/relocked_staging/004_FlexCompute_Flow360/004_TC1_R_01`.
Active package update status: **not updated**. The staged files were not copied over the active clean package.

## Open issues

- No official executable numerical definition of 'essentially zero slope' was found; all ICC labels are PROVISIONAL_ICC.
- Boris maps to participant 005, but 005 remains excluded from primary plots per the prior user selection.
- Eduardo maps to both 027 Flow360 and 033 SU2; 027 is selected and 033 is not added without a unique request.
- All 12 FlowViz scalar images use completed ancestor surface archives because selected ICC leaf cases have no local surface archives.
- Locked force fallback: F2_D AoA 10 uses tc1_f4_F2_D_aoa10_icc10k (surface fallback: selected force case tc1_f4_F2_D_aoa10_icc10k has no local surface archive; used completed ancestor tc1_f4_F2_D_aoa10 from the same F2_D/AoA chain).
- Locked force fallback: F2_D AoA 15 uses tc1_f4_F2_D_aoa15_icc10k (surface fallback: selected force case tc1_f4_F2_D_aoa15_icc10k has no local surface archive; used completed ancestor tc1_f4_F2_D_aoa15 from the same F2_D/AoA chain).
- Locked force fallback: F2_D AoA 20 uses tc1_f4_F2_D_aoa20_icc10k (surface fallback: selected force case tc1_f4_F2_D_aoa20_icc10k has no local surface archive; used completed ancestor tc1_f4_F2_D_aoa20 from the same F2_D/AoA chain).
- Locked force fallback: F2_D AoA 25 uses tc1_f4_F2_D_aoa25_icc10k (surface fallback: selected force case tc1_f4_F2_D_aoa25_icc10k has no local surface archive; used completed ancestor tc1_f4_F2_D_aoa25 from the same F2_D/AoA chain).
- Locked force fallback: F2_D AoA 30 uses tc1_f4_F2_D_aoa30_icc10k (surface fallback: selected force case tc1_f4_F2_D_aoa30_icc10k has no local surface archive; used completed ancestor tc1_f4_F2_D_aoa30 from the same F2_D/AoA chain).
- Locked force fallback: F2_D AoA 35 uses tc1_f4_F2_D_aoa35_20k_icc10k (surface fallback: selected force case tc1_f4_F2_D_aoa35_20k_icc10k has no local surface archive; used completed ancestor tc1_f4_F2_D_aoa35_20k from the same F2_D/AoA chain).
- Non-flattening sequence: CL Pointwise F1 AoA 25.
- Non-flattening sequence: CL Pointwise F1 AoA 35.
- Non-flattening sequence: CL Pointwise F2 AoA 35.
- Non-flattening sequence: CD Pointwise F1 AoA 10.
- Non-flattening sequence: CD Pointwise F1 AoA 25.
- Non-flattening sequence: CD Pointwise F2 AoA 25.
- Non-flattening sequence: CMy Pointwise F1 AoA 25.
- Non-flattening sequence: CMy Pointwise F2 AoA 25.
- Non-flattening sequence: CMy Pointwise F2 AoA 35.
- FlowViz rendering was skipped in this run.

## Recommendation

**READY_WITH_DOCUMENTED_CAVEATS**

All package-level validation checks passed, but the provisional ICC interpretation, documented fallbacks, and any non-flattening/post-stall sequences must accompany submission review.
