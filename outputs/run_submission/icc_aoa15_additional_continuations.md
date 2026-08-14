# AoA 15 Additional Continuations

Generated: 2026-07-15

## Submitted Cases

| Family | Grid | Parent | Child | Child case ID | Added steps | Initial status |
| --- | --- | --- | --- | --- | ---: | --- |
| 2 | 4c | `tc1_f2_4c_aoa15` | `tc1_f2_4c_aoa15_icc10k` | `case-10f859e1-01f9-4979-9caf-9776232f4029` | 10,000 | running |
| 4 | F2_D | `tc1_f4_F2_D_aoa15` | `tc1_f4_F2_D_aoa15_icc10k` | `case-34974f3f-cf10-45a2-92cd-312ae202d363` | 10,000 | pending |
| 4 | F2_A | `tc1_f4_F2_A_aoa15` | `tc1_f4_F2_A_aoa15_icc10k` | `case-f0d16a0a-7363-4cc8-87c1-d9e2331b4e15` | 10,000 | pending |

All children use convergence limiting factor 0.5 and preserve their parent's mesh, project, freestream, turbulence model, and AoA.

Family 2 `4c` was already part of the reviewed ICC batch because its CD history needed more iterations. Family 4 `F2_A` and `F2_D` were manual extensions requested after the audit; both original rows had passed the provisional ICC check. The `F2_D` child was submitted following the earlier F2_D correction and has been retained.

## Result Collection

Do not fork `tc1_f2_4c_aoa15_icc10k` again while it is running. After these cases complete, pull their histories with the existing plotting/result workflow:

```bash
.flow_env/bin/python scripts/plotting_analysis/plot_convergence_histories.py \
  --case-name-contains tc1_f2_4c_aoa15_icc10k \
  --case-name-contains tc1_f4_F2_A_aoa15_icc10k \
  --case-name-contains tc1_f4_F2_D_aoa15_icc10k \
  --plot-forces --plot-residuals --individual
```

Re-run the ICC audit after result collection. If Family 2 `4c` still fails, fork from the completed `tc1_f2_4c_aoa15_icc10k` child rather than from its baseline parent.

## Artifacts

- Case IDs and provenance: `outputs/run_submission/icc_aoa15_additional_continuations.csv`
- Initial status snapshot: `outputs/run_submission/icc_aoa15_additional_continuations_initial_status.txt`
- Active registry: `data/processed/case_registry.csv`
