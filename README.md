# CRM-HLS Test Case 1 RANS Workflow

This repository contains the Python/Flow360 workflow for running CRM-HLS / HLPW6 Test Case 1 RANS simulations across multiple grid families and angles of attack.

The workflow supports:

- Local `.b8.ugrid` volume mesh uploads to Flow360
- Full-scale inch-based CRM-HLS reference geometry
- AoA sweeps from `10` to `35` degrees
- Forked AoA chains to reduce runtime
- Family-level sequential submission
- Case registry tracking
- Lift coefficient extraction from Flow360 total force outputs
- CL vs AoA plotting
- Flow360 convergence history download and plotting

---

## Convergence History Plots

Plot all convergence histories for all cases and all AoAs:

```bash
python scripts/plot_convergence_histories.py
```

Plot only largest meshes across all AoAs:

```bash
python scripts/plot_convergence_histories.py --largest-only
```

Plot largest meshes at AoA 35:

```bash
python scripts/plot_convergence_histories.py --largest-only --aoa 35
```

Plot combined CL force convergence for largest meshes at each AoA:

```bash
python scripts/plot_convergence_histories.py \
  --largest-only \
  --plot-forces \
  --combined \
  --force-fields CL
```

Plot combined CL force convergence for Pointwise meshes at each AoA:

```bash
python scripts/plot_convergence_histories.py \
  --families 3 4 \
  --plot-forces \
  --combined \
  --force-fields CL
```

Plot combined CL, CD, and CMy force convergence on the same Pointwise figure for each AoA:

```bash
python scripts/plot_convergence_histories.py \
  --families 3 4 \
  --plot-forces \
  --combined \
  --force-fields CL CD CMy \
  --combine-force-fields
```

Plot raw Pointwise force histories explicitly:

```bash
python scripts/plot_convergence_histories.py \
  --families 3 4 \
  --plot-forces \
  --combined \
  --force-fields CL CD CMy \
  --combine-force-fields \
  --force-convergence-mode raw
```

Plot Pointwise force convergence as absolute relative change from each final value:

```bash
python scripts/plot_convergence_histories.py \
  --families 3 4 \
  --plot-forces \
  --combined \
  --force-fields CL CD CMy \
  --combine-force-fields \
  --force-convergence-mode abs-relative-final
```

Compare the AoA 25 Pointwise B-grid 10k reruns against their baselines:

```bash
python scripts/plot_convergence_histories.py \
  --case-name-contains _10k \
  --compare-baseline \
  --plot-forces \
  --combined \
  --force-fields CL CD CMy \
  --combine-force-fields \
  --force-convergence-mode subtract-final
```

Compare the F2_B CLF 0.5 sweep against its baseline cases:

```bash
python scripts/plot_convergence_histories.py \
  --case-name-contains _clf05 \
  --compare-baseline \
  --plot-forces \
  --combined \
  --force-fields CL CD CMy \
  --combine-force-fields \
  --force-convergence-mode subtract-final
```

Compare the Family 4 F2_D AoA 35 2k, 10k, and 20k force histories:

```bash
python scripts/plot_convergence_histories.py \
  --family 4 \
  --grid-id F2_D \
  --aoa 35 \
  --plot-forces \
  --combined \
  --force-fields CL CD CMy \
  --combine-force-fields \
  --force-convergence-mode subtract-final \
  --compare-step-counts
```

Plot only density/continuity and turbulence residuals for largest meshes, all AoAs:

```bash
python scripts/plot_convergence_histories.py \
  --largest-only \
  --plot-residuals \
  --residual-fields cont nuHat
```

The residual field names also match Flow360-prefixed dataframe columns such as `0_cont` and `5_nuHat`.

Plot only density/continuity and turbulence residuals for largest meshes at AoA 35:

```bash
python scripts/plot_convergence_histories.py \
  --largest-only \
  --aoa 35 \
  --plot-residuals \
  --residual-fields cont nuHat
```

Plot one grid across all AoAs:

```bash
python scripts/plot_convergence_histories.py --family 1 --grid-id 3g
```

Plot one case:

```bash
python scripts/plot_convergence_histories.py --case-id case-xxx
```

---

## Surface Output Export

Export one case:

```bash
python scripts/export_surface_outputs.py --case-id case-xxx
```

Export one mesh chain, all AoAs:

```bash
python scripts/export_surface_outputs.py --family 1 --grid-id 3e
```

Export one mesh at one AoA:

```bash
python scripts/export_surface_outputs.py --family 1 --grid-id 3e --aoa 35
```

Export largest meshes, all AoAs:

```bash
python scripts/export_surface_outputs.py --largest-only
```

Export largest meshes at AoA 35:

```bash
python scripts/export_surface_outputs.py --largest-only --aoa 35
```

List what would be exported:

```bash
python scripts/export_surface_outputs.py --largest-only --list-only
```

Extract already-downloaded files only:

```bash
python scripts/export_surface_outputs.py --largest-only --extract-only
```

Open the `paraview_file` path from `outputs/surface_outputs/surface_output_index.csv` in ParaView. Use Surface coloring by `CfVec` or `Cf`. For separation visualization, use `CfVec` magnitude or LIC/vector visualization if available.

---

## Repository Layout

```text
crm-hls-testcase1-rans/
  README.md
  .gitignore

  configs/
    grids.yaml
    testcase1.yaml
    aoa_sweep.yaml
    boundaries.yaml

  scripts/
    list_run_matrix.py
    inspect_mesh.py
    submit_cases.py
    submit_aoa_chain.py
    submit_family_chain.py
    run_grid_pipeline.py
    check_case_status.py
    collect_lift_coefficients.py
    plot_lift_coefficients.py

  docs/
    assumptions.md

  src/
    crm_hls_tc1/

  data/
    processed/

  outputs/
    lift_coefficients/

  meshes/
    Grid_Family_1/
    Grid_Family_2/
    Grid_Family_3/
    Grid_Family_4/
