# HRLES Script Catalog

Run scripts from the repository root. `local` means no Flow360 access;
`cloud-read` queries or downloads existing cases; `cloud-write` creates cases.

| Script | Safety | Purpose |
| --- | --- | --- |
| `analyze_hrles_temporal_convergence.py` | local | Rebuild temporal-convergence metrics and figures from retained force histories |
| `cmy_normalization.py` | local library | Apply the 72-inch to 30-inch CMy conversion exactly once |
| `create_hrles_history_presentation.py` | local | Rebuild the force/residual history PPTX |
| `export_hlpw6_hybrid_fm_dat.py` | local | Export a staged hybrid FM file from a reviewed aggregate history |
| `fork_unsteady_extend_cases.py` | cloud-write | Fork selected configured cases; use `--dry-run` first |
| `plot_hrles_best_available_force_histories.py` | local | Plot stitched force histories and final-3-CT statistics |
| `plot_hrles_best_available_residual_histories.py` | local/cloud-read | Stitch local residuals or pull missing segments when explicitly requested |
| `plot_hrles_lift_with_cfvec_bubbles.py` | local | Build CL-vs-AoA with CfVec thumbnails |
| `plot_hrles_vs_rans_f4_mesh_d.py` | local | Compare nominal F2_D RANS and HRLES coefficients |
| `plot_hrles_vs_rans_f4_mesh_d_errorbars_last3ct.py` | local | Add HRLES last-3-CT ranges to the RANS comparison |
| `pull_new_results_and_regenerate_plots.py` | cloud-read/local | Pull configured results; use `--local-results-only` to avoid cloud access |
| `pv_render_cfvec_top.py` | local ParaView | ParaView-side renderer invoked by the orchestration script |
| `render_hrles_cfvec_top_paraview.py` | local ParaView | Render local VTU/PVTU top views with `pvpython` |
| `render_hrles_cfvec_top_views.py` | cloud-read/local ParaView | Find or download surface data and orchestrate top-view rendering |
| `run_unsteady_ddes_400tpc_meters_3500steps.py` | cloud-write | Reproduce the original six-case base submission; submits immediately |

The base submission script has no argument parser or dry-run guard. Do not run
it as a smoke test. Use `python -m py_compile` for syntax validation.
