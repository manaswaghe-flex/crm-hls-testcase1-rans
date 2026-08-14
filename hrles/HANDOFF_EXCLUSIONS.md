# HRLES Handoff Exclusions

The source workspace was approximately 13 GB. About 188 MB was imported into
this repository before Git compression.

## Deliberately Excluded

| Source category | Approximate size | Reason |
| --- | ---: | --- |
| `.flow_env/` | 647 MB | Machine-specific virtual environment; recreate from root requirements |
| `results/paraview_surfaces/` | 9.3 GB | Downloaded/extracted surface archives; recover from recorded case IDs |
| `skin friction/` | 2.4 GB | Raw VTU/PVTU time sequences; six reviewed PNGs are retained |
| Derived stitched residual CSV caches | 49 MB | Reproducible from retained raw residual segments |
| Derived physical-history CSV caches | 20 MB | Reproducible from retained raw force segments |
| Rendered presentation slide previews | 2.7 MB | Reproducible from the retained PPTX/PDF |
| `__pycache__/` and `.pyc` files | less than 1 MB | Interpreter cache |

No mesh file was present in the source workspace. The Flow360 project and mesh
IDs are recorded in `config/flow360_cases.yaml`.

## Scripts Not Imported

The following scripts were stale, incomplete, or superseded by retained tools:

- `generate_fm_dat.py`: superseded by `export_hlpw6_hybrid_fm_dat.py`.
- `pull_forces_results.py`: contained an incomplete/stale hardcoded case list.
- `run_unsteady_400tpc_aoa_sweep.py`: targeted the older inch-based project.
- `run_unsteady_400tpc_3500_from_2000_settings.py`: superseded base-run setup.
- `submit_case.py`: targeted the older inch-based project and submits directly.
- `upload_mesh.py`: referenced a mesh that is not present locally.

The original local source workspace remains at
`~/VScode/tc1-hrles-hybridrans` on the cleanup machine. It is not part of this
Git repository and should not be treated as a portable backup.
