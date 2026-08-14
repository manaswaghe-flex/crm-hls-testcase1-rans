# Selected Reference Force Sweep Summary

## Public Repository

- Latest official commit used: `566d364dc6d59091125c83ab20c58ded6f0c3a5b`
- Commit description: `566d364 Merge pull request #40 from elmiligui/main`
- Updated: `2026-07-28T11:36:31-04:00`
- Repository root parsed: `/tmp/HLPW6-TC1-latest`
- The dirty/diverged local checkout was not modified; a detached worktree was used.

## Exact Selections

- NASA FUN3D: `/tmp/HLPW6-TC1-latest/016_NASA_FUN3D/016_TC1_R_03/FM.dat`, zone `016 TC1, NOMINAL, GRID R.1.TC1.02 LEVEL E`.
  Evidence: prior audited comparison selected 016_TC1_R_03; current repository companion nominalgrid_iterative.dat N value [30840679] uniquely matches the FM.dat zone; source=016_NASA_FUN3D/016_TC1_R_03/FM.dat; zone=016 TC1, NOMINAL, GRID R.1.TC1.02 LEVEL E
- Embraer: `/tmp/HLPW6-TC1-latest/027_Embraer_Flow360/027_TC1_R_01/FM.dat`, zone `027 TC1, Embraer GRID 1`.
  Evidence: participant README identifies Eduardo Molina and RANS/SA-neg; companion nominalgrid_iterative.dat N value [60989187] uniquely matches the FM.dat zone; source=027_Embraer_Flow360/027_TC1_R_01/FM.dat; zone=027 TC1, Embraer GRID 1
- Boris reference identified but excluded from the figures: `/tmp/HLPW6-TC1-latest/005_NASA_USM3D/005_TC1_R_01/FM.dat`, zone `005 TC1 R.1.TC1.02 HL6_RANS_4f`.
  Exclusion: removed from the comparison figures by user request
- Eduardo: participant 027's README explicitly identifies Eduardo Molina, so the required Embraer 027 curve already represents that submission. It was not duplicated.
  Distinct-result status: duplicates the required Embraer participant-027 curve; no distinct presented result was identified unambiguously

## Flow360

- Source: `outputs/hlpw6_submission/004_FlexCompute_Flow360/004_TC1_R_01/FM.dat`
- Zone: `004 TC1, NOMINAL R.1.TC1.04.F2_D`
- Cases: `tc1_f4_F2_D_aoa10`, `tc1_f4_F2_D_aoa15`, `tc1_f4_F2_D_aoa20`, `tc1_f4_F2_D_aoa25`, `tc1_f4_F2_D_aoa30`, and `tc1_f4_F2_D_aoa35_20k`.
- Only Flow360 Family 4 / F2_D is plotted; Families 1, 2, and 3 are absent.
- CMy was corrected exactly once with `72 / 30 = 2.4`. The selected FM.dat was already corrected, so this script validated the ratio and did not scale it again.

## Missing Requested AoA Values

- Flow360 RANS — F2_D nominal: none
- NASA FUN3D — 016_TC1_R_03: none
- Embraer Flow360 — 027_TC1_R_01: none

## Outputs

- Three-panel PNG: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/flow360_F2_D_vs_selected_references_CL_CD_CMy.png`
- Three-panel PDF: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/flow360_F2_D_vs_selected_references_CL_CD_CMy.pdf`
- CL figure: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/flow360_F2_D_vs_selected_references_CL_vs_AoA.png`
- CD figure: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/flow360_F2_D_vs_selected_references_CD_vs_AoA.png`
- corrected CMy figure: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/flow360_F2_D_vs_selected_references_CMy_vs_AoA_corrected.png`
- public rows: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/latest_public_tc1_r_force_rows.csv`
- selections: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/selected_dan_reference_curves.csv`
- validation: `/home/manaswaghe/VScode/crm-hls-testcase1-rans/outputs/external_comparison/selected_reference_force_sweep_validation.csv`

## Interpretation

- The selected curves are closely grouped through low and moderate AoA, while the peak-lift behavior near AoA 30 depends more strongly on solver and representative grid.
- At AoA 35, the displayed CL range is 1.590 to 1.696, and the CD range is 0.586 to 0.597; this is the clearest separated-flow spread.
- Corrected CMy at AoA 35 spans 0.095 to 0.102. Flow360 is compared on the required 30-inch MAC basis.
- These are representative public zones with different grids, algorithms, and convergence histories, so the figure supports trend comparison rather than a claim of pointwise solver equivalence.

## Ambiguities

- No separate presentation asset tied an additional curve uniquely to Eduardo. Eduardo is explicitly tied to participant 027, which is already included. Participant 033 is also Eduardo-authored but was not guessed to be the requested presentation result.
- Boris is explicitly listed in participant 005. The selected 4f curve is identified by the companion nominalgrid N metadata and the existing audited selection; the current FM zone text itself omits the word NOMINAL.
- Parser warnings: 0.
- Validation failures: 0.
