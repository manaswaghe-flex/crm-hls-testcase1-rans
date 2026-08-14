# Configuration Files

These YAML files define the reusable Test Case 1 setup. They contain no
credentials or cloud case IDs.

| File | Purpose |
| --- | --- |
| `testcase1.yaml` | Freestream, reference geometry, solver, and output defaults |
| `boundaries.yaml` | Flow360 boundary-name and boundary-type mapping |
| `grids.yaml` | Four family definitions, grid metadata, and mesh references |
| `aoa_sweep.yaml` | Requested 10, 15, 20, 25, 30, and 35 degree sweep |

Mesh paths are local inputs and the mesh files themselves are intentionally not
stored in Git. Current cloud mesh/project/case IDs live in
`data/processed/case_registry.csv`, not in these reusable definitions.
