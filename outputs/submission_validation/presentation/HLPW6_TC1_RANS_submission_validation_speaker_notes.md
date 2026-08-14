# HLPW6 TC1 RANS Submission-Validation Speaker Notes

Selection lock: `outputs/submission_validation/final_submission_case_selection.csv`
Readiness: **READY WITH DOCUMENTED CAVEATS**

## Slide 1: HLPW6 Test Case 1 RANS Submission Validation

**Purpose:** Frame the deck as a package-validation review, not a new CFD study.

**Talking points:**
- The data are already locked and reconciled.
- The presentation follows force, grid, ICC, FlowViz, and package evidence.

**Transition:** Start with the evidence streams that define completeness.

**Interpretation caution:** Use the readiness wording exactly: ready with documented caveats.

## Slide 2: Validation scope

**Purpose:** Show the six validation streams and their common provenance requirement.

**Talking points:**
- Every display is tied to the same selection lock.
- The scope covers both aerodynamic outputs and package mechanics.

**Transition:** The common data lock is the organizing principle for the rest of the deck.

**Interpretation caution:** Do not introduce optional HeldenMesh evidence into the minimum package.

## Slide 3: One authoritative case selection

**Purpose:** Quantify the lock and explain the corrected moment normalization.

**Talking points:**
- The lock has 120 selected rows and 48 primary Pointwise rows.
- Four fallbacks are explicit and zero selections are ambiguous.
- CMy is rescaled once by 72/30 = 2.4; no CFD case was rerun and no raw history was edited.

**Transition:** With one lock and one normalization, the force sweeps can be read consistently.

**Interpretation caution:** The correction changes normalization, not the underlying aerodynamic trend.

## Slide 4: Lift versus AoA: Pointwise F1/F2 and RANS references

**Purpose:** Review the validated lift sweep.

**Talking points:**
- Pointwise F1/F2 branches agree closely through the pre-stall sweep.
- AoA 35 produces the largest branch and solver spread.

**Transition:** Drag shows the same regime change more strongly.

**Interpretation caution:** AoA 35 is post-stall and branch-sensitive; ICC assesses iterative stability, not uniqueness of the physical branch.

## Slide 5: Drag versus AoA: Pointwise F1/F2 and RANS references

**Purpose:** Review the validated drag sweep.

**Talking points:**
- CD separates more clearly across grids and reference solvers at high AoA.
- The displayed points are exact lock-selected values with no interpolation.

**Transition:** The corrected moment sweep tests the normalization change directly.

**Interpretation caution:** AoA 35 is post-stall and branch-sensitive; do not interpret spread as a single convergence error.

## Slide 6: Corrected pitching moment versus AoA

**Purpose:** Show corrected pitching moment on the HLPW6 MAC basis.

**Talking points:**
- Flow360 CMy uses the 30-inch MAC normalization.
- The trend is preserved while the magnitude is placed on the workshop reference basis.

**Transition:** The next three slides examine the same coefficients across grid refinement.

**Interpretation caution:** AoA 35 is post-stall and branch-sensitive; compare trends without claiming branch uniqueness.

## Slide 7: Lift grid convergence across all AoA

**Purpose:** Assess CL behavior over the F1/F2 grid sequences.

**Talking points:**
- Finer grids are on the left because N^(-1/3) decreases with refinement.
- Pre-stall behavior is easier to assess than the high-AoA branch.

**Transition:** CD reveals stronger grid sensitivity in the wall and wake problem.

**Interpretation caution:** At AoA 35, grid flattening is harder to judge because the flow is post-stall and branch-sensitive.

## Slide 8: Drag grid convergence across all AoA

**Purpose:** Assess CD behavior over the F1/F2 grid sequences.

**Talking points:**
- Drag is more sensitive than lift to near-wall, wake, and off-body resolution.
- External TC1_R sequences provide context but are not used to claim formal asymptotic convergence.

**Transition:** Corrected CMy completes the coefficient-level grid review.

**Interpretation caution:** AoA 35 remains post-stall; flattening and branch consistency must be interpreted cautiously.

## Slide 9: Corrected CMy grid convergence across all AoA

**Purpose:** Assess corrected moment behavior over the F1/F2 grid sequences.

**Talking points:**
- The 30-inch MAC normalization is applied consistently to all Flow360 grid points.
- External public CMy is not rescaled.

**Transition:** Grid behavior and iterative convergence answer different questions; ICC addresses the latter.

**Interpretation caution:** AoA 35 is post-stall and branch-sensitive; ICC cannot establish a unique physical branch.

## Slide 10: HLPW iterative convergence criteria

**Purpose:** Explain the arithmetic used for the workshop ICC review.

**Talking points:**
- Mean, slope, and standard deviation are evaluated over W20, W10, and W5.
- CL, CD, and CMy determine ICC; residuals are supporting monitoring evidence.
- CLF denotes convergence limiting factor; the baseline AoA chain used 0.25 and later ICC extensions used 0.5.
- Coverage is complete for 12 cases and 36 coefficient rows.

**Transition:** The next slides show the complete histories behind those window statistics.

**Interpretation caution:** The near-zero W20 slope threshold remains provisional because no official executable value was supplied.

## Slide 11: Complete iterative history: AoA 10

**Purpose:** Show the complete AoA 10 cumulative force and residual history.

**Talking points:**
- AoA 10 is the initial AoA case, with no prior-AoA parent.
- The baseline used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.
- The initial transient and residual drop are retained on one cumulative pseudo-step axis.

**Transition:** AoA 15 provides the next low-AoA convergence check.

**Interpretation caution:** Residual convergence is monitored but is not an ICC gate.

## Slide 12: Complete iterative history: AoA 15

**Purpose:** Show the complete AoA 15 cumulative force and residual history.

**Talking points:**
- The base AoA 15 cases were forked from the corresponding AoA 10 cases.
- The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.
- Continuation boundaries and late-iteration behavior remain visible.

**Transition:** AoA 20 begins the moderate-AoA progression.

**Interpretation caution:** Residual convergence is monitored but is not an ICC gate.

## Slide 13: Complete iterative history: AoA 20

**Purpose:** Show the complete AoA 20 cumulative force and residual history.

**Talking points:**
- The base AoA 20 cases were forked from the corresponding AoA 15 cases.
- The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.
- The full cumulative axis avoids hiding early transients or continuation boundaries.

**Transition:** AoA 25 shows the next increase in wake interaction.

**Interpretation caution:** ICC describes iterative behavior on the selected branch; it does not grade the solution.

## Slide 14: Complete iterative history: AoA 25

**Purpose:** Show the complete AoA 25 cumulative force and residual history.

**Talking points:**
- The base AoA 25 cases were forked from the corresponding AoA 20 cases.
- The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.
- Both F1_D and F2_D remain traceable across continuation boundaries.

**Transition:** AoA 30 moves into the high-AoA regime.

**Interpretation caution:** ICC describes iterative behavior on the selected branch; it does not grade the solution.

## Slide 15: Complete iterative history: AoA 30

**Purpose:** Show the complete AoA 30 cumulative force and residual history.

**Talking points:**
- The base AoA 30 cases were forked from the corresponding AoA 25 cases.
- The baseline fork used CLF 0.25; the same-AoA ICC extension changed to CLF 0.5.
- High-AoA behavior remains traceable over the complete continuation chain.

**Transition:** AoA 35 is the most demanding post-stall history.

**Interpretation caution:** ICC assesses iterative behavior on the selected branch, not uniqueness of the physical branch.

## Slide 16: Complete iterative history: AoA 35

**Purpose:** Show the complete AoA 35 cumulative force and residual history.

**Talking points:**
- The base AoA 35 cases were forked from the corresponding AoA 30 cases at CLF 0.25.
- The plotted F2_D history includes the later CLF 0.5 ICC extension; F1_D retains its valid baseline/10k/20k chain because the newer extension was rejected by source validation.
- Both families remain traceable across continuation boundaries.

**Transition:** Surface fields provide physical context for the post-stall force behavior.

**Interpretation caution:** AoA 35 is post-stall and branch-sensitive; ICC assesses iterative stability, not uniqueness, and grid flattening is harder to judge.

## Slide 17: Nominal F2_D pressure distributions: top and bottom

**Purpose:** Show nominal-grid top and bottom pressure evolution across AoA.

**Talking points:**
- All twelve views use matched cameras and robust AoA/view-specific Cp limits.
- Each colorbar records its exact range; compare values through the scale rather than assuming identical colors.

**Transition:** Skin friction reveals the corresponding surface-flow progression.

**Interpretation caution:** The surface archives use documented completed-ancestor fallbacks where selected-leaf outputs are unavailable.

## Slide 18: Nominal F2_D scalar Cf distributions: top and bottom

**Purpose:** Show nominal-grid top and bottom scalar-Cf evolution across AoA.

**Talking points:**
- The displayed variable is scalar Cf, not an ambiguously labeled vector quantity.
- Matched top/bottom cameras and a common scale expose separation and reattachment changes.

**Transition:** The final evidence is package-level reconciliation.

**Interpretation caution:** The same documented completed-ancestor surface fallback applies.

## Slide 19: Submission package consistency

**Purpose:** Demonstrate that the plots and exports are one consistent package.

**Talking points:**
- All four .dat files were regenerated from the lock.
- All 252 reconciliation rows pass.
- Active, clean, and relocked staging copies are byte-identical.

**Transition:** Close by separating completed requirements from nonblocking caveats.

**Interpretation caution:** The old staging package is provenance only and is not the current package.

## Slide 20: Submission-validation conclusions

**Purpose:** Summarize completion and preserve the documented caveats.

**Talking points:**
- Force sweeps, grid products, histories, ICC, top/bottom F2_D FlowViz, and submission files are complete.
- Four fallbacks remain explicit and traceable.
- The minimum package does not rely on optional HeldenMesh or F1_D FlowViz.

**Transition:** End on the readiness label and move to questions.

**Interpretation caution:** AoA 35 is post-stall and branch-sensitive; do not overstate formal grid convergence or physical-branch uniqueness.
