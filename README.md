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