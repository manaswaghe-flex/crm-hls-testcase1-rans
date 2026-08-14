# Active Processed Data

- `run_matrix.csv`: intended TC1 baseline matrix. It includes optional 3g/4g
  rows that are not in the current submission lock.
- `case_registry.csv`: active Flow360 registry for baseline, continuation, and
  visualization cases.
- `final_submission_case_selection.csv`: immutable source lock for the current
  120-case submission selection.
- `final_submission_case_selection_metadata.json`: version metadata for that
  lock.
- `lift_coefficients.csv`: latest processed force summary used for analysis and
  validation.

Create a new versioned lock when selections change; do not edit individual lock
rows by hand.
