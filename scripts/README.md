# Script Catalog

All commands are intended to run from the repository root. Shared path and CMy
logic live at the top of `scripts/`; user-facing commands are grouped by role.

Safety labels:

- **Local:** reads/writes repository files only.
- **Cloud read:** queries or downloads an existing Flow360 resource.
- **Cloud write:** can create a project, case, continuation, or registry row.
- **Promotion:** can replace canonical submission products.

## Shared Modules And Orchestration

| Script | Safety | Purpose |
| --- | --- | --- |
| `common_paths.py` | Local library | Finds the repository root and defines data/config/output paths. |
| `cmy_normalization.py` | Local library | Applies and audits the 72-inch to 30-inch CMy factor. |
| `submission_selection.py` | Local library | Validates terminal leaves and resolves reviewed best-available cases. |
| `run_grid_pipeline.py` | Cloud write with `--submit` | Runs the AoA-chain wrapper, then collection and plotting. Defaults to a dry run. |

## Flow360 Operations

| Script | Safety | Purpose |
| --- | --- | --- |
| `operations/check_case_status.py` | Cloud read | Looks up a registered case and prints current status. |
| `operations/export_surface_outputs.py` | Cloud read/local write | Selects, downloads, indexes, and extracts surface archives. |
| `operations/register_cloud_cases_auto.py` | Cloud read/local write | Discovers cloud cases and updates the active registry. |
| `operations/register_manual_case.py` | Cloud read/local write | Adds one explicitly identified cloud case to the registry. |
| `operations/submit_cases.py` | Cloud write | Core Flow360 case-construction and submission functions. |
| `operations/submit_aoa_chain.py` | Cloud write | Submits a sequential AoA continuation chain for one grid. |
| `operations/submit_family_chain.py` | Cloud write | Runs configured grid chains across a family. |
| `operations/submit_fork_from_case.py` | Cloud write | Generic continuation/visualization fork command with registry and summary logging. |

## HLPW6 Exporters

| Script | Safety | Purpose |
| --- | --- | --- |
| `export/export_hlpw6_fm_dat.py` | Local | Builds `FM.dat` from the locked force selection. |
| `export/export_hlpw6_gridconvergence_fm_dat.py` | Local | Builds the grid-convergence FM layout. |
| `export/export_hlpw6_nominalgrid_iterative_dat.py` | Local | Builds iterative histories for the nominal grid. |
| `export/export_hlpw6_nominalgrid_cpcf_dat.py` | Local | Samples surface data at workshop pressure rows and builds CPCF output. |

Exporters should target staging. Canonical files are promoted only after
checksum, row-manifest, and CMy-sidecar review.

## Core Analysis

| Script | Safety | Purpose |
| --- | --- | --- |
| `plotting_analysis/collect_lift_coeffs.py` | Cloud read/local write | Collects final force values into `lift_coefficients.csv`. |
| `plotting_analysis/collect_skin_friction.py` | Cloud read/local write | Collects surface/skin-friction data and summaries. |
| `plotting_analysis/plot_convergence_histories.py` | Local; optional cloud read | Plots force/residual histories and can fetch missing histories when requested. |
| `plotting_analysis/plot_lift_coeffs.py` | Local | Generates all-family and best-available CL curves. |
| `plotting_analysis/plot_lift_coeffs_family.py` | Local | Generates one-family lift curves. |
| `plotting_analysis/plot_finest_family_alpha_sweeps.py` | Local | Produces finest-grid CL/CD/CMy AoA sweeps. |
| `plotting_analysis/plot_finest_family_icc_comparison.py` | Local | Compares pre- and post-ICC finest-family values. |
| `plot_grid_c_convergence_families3_4.py` | Local; optional cloud read | Selects and plots Family 3/4 Grid C histories. |
| `plotting_analysis/generate_aoa35_stitched_force_convergence.py` | Local | Builds stitched AoA 35 force histories and convergence annotations. |
| `plotting_analysis/generate_presentation_force_histories.py` | Local | Builds presentation-ready force and residual history figures. |
| `plotting_analysis/audit_hlpw6_icc_gcc.py` | Local | Computes HLPW ICC windows and grid-convergence audit tables. |

## Public And Cross-Solver Comparisons

| Script | Safety | Purpose |
| --- | --- | --- |
| `plotting_analysis/plot_external_hlpw6_cl_comparison.py` | Local | Broad participant-colored CL comparison from parsed public FM files. |
| `plotting_analysis/plot_external_hlpw6_selected_solvers.py` | Local | Deterministically selects a compact established-solver comparison. |
| `plotting_analysis/plot_external_hlpw6_rans_only_solvers.py` | Local | Enforces external `TC1_R` filtering and produces the audited RANS plot. |
| `plotting_analysis/plot_flow360_vs_embraer_rans_hrles.py` | Local | Builds Flow360/Embraer RANS and scale-resolving comparisons. |
| `plotting_analysis/plot_grid_convergence_hlpw6_comparison.py` | Local | Parses public grid-convergence data and plots Flow360 against participants. |
| `plotting_analysis/plot_selected_reference_force_sweeps.py` | Local | Builds selected-reference CL/CD/corrected-CMy sweeps. |

These scripts require a separate public `HLPW6-TC1` clone or an already parsed
CSV. They do not alter that public repository.

## FlowViz, Volume Slices, And Presentations

| Script | Safety | Purpose |
| --- | --- | --- |
| `plotting_analysis/render_largest_mesh_cfvec_views.py` | Local; optional cloud read | Renders top/bottom CfVec views from selected surface files. |
| `plotting_analysis/render_submission_validation_flowviz.py` | Local | Renders the corrected F2_D Cp/Cf validation set. |
| `plotting_analysis/plot_family4_lift_with_cfvec_bubbles.py` | Local | Composes a Family 4 lift curve with CfVec thumbnails. |
| `plotting_analysis/render_aoa15_d_grid_volume_slices_paraview.py` | Local/ParaView | Renders AoA 15 Mach and mesh slices with `pvpython`. |
| `plotting_analysis/compose_aoa15_d_grid_volume_slices.py` | Local | Composes individual ParaView renders into contact sheets. |
| `plotting_analysis/build_aoa15_helden_pointwise_volume_slice_presentation.py` | Local | Builds the separated HeldenMesh D / Pointwise A deck. |
| `plotting_analysis/build_submission_validation_presentation.py` | Local | Builds the technical submission-validation presentation. |

## Validation Lock And Staging

| Script | Safety | Purpose |
| --- | --- | --- |
| `plotting_analysis/build_submission_validation_package.py` | Local | Rebuilds the complete locked validation package. |
| `plotting_analysis/relock_submission_validation.py` | Local | Creates a reviewed replacement selection lock and regenerated staging set. |

The historical one-shot promotion helper was retired during handoff cleanup
because it depended on obsolete package paths. Treat `outputs/hlpw6_submission/
004_FlexCompute_Flow360/004_TC1_R_01/` as canonical. Review the relocked staging
diff, row manifest, checksums, and CMy sidecars before manually replacing any
canonical file.
