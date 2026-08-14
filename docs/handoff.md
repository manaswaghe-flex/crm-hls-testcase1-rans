# Test Case 1 Handoff

## Current State

The active submission selection was relocked on 2026-08-10 after the pitching
moment normalization correction and the post-ICC continuation campaign. The
lock contains 120 cases: six AoAs for each of six Family 1 grids, six Family 2
grids, four Pointwise F1 grids, and four Pointwise F2 grids.

The optional HeldenMesh 3g and 4g rows remain in `run_matrix.csv`, but they are
not part of the locked submission selection. Do not silently add them to an
export without a new review and lock.

The durable state is:

- `data/processed/case_registry.csv`: 371 cloud cases, including continuations
  and one-step visualization forks.
- `data/processed/final_submission_case_selection.csv`: exact selected case,
  parent chain, history path, final coefficients, ICC gates, and mesh size for
  every submitted condition.
- `outputs/convergence/csv/`: only the 240 histories referenced by the lock.
- `outputs/hlpw6_submission/`: canonical deliverables and FlowViz images.
- `outputs/submission_validation/`: plots, manifests, ICC tables, source audits,
  presentation, and staged copies used to validate the submission.
- `outputs/run_submission/`: records of continuation and visualization forks.

## HRLES/DDES Continuation Workspace

The repository also contains a curated HRLES handoff under `hrles/`. It keeps
the nominal F2_D project/mesh IDs, base and continuation chains, raw force and
residual segments, temporal-convergence evidence, CfVec views, hybrid history
deck, and extension/time-step-study ledger.

The HRLES snapshot is not equivalent to the locked RANS submission:

- completed local histories cover 17.5 CT for AoA 10-30 and 31.25 CT for AoA
  35;
- the reviewed plots report final-3-CT statistics;
- production extensions for AoA 20, 25, 30, and 35 and matched AoA 35
  200/400/800-steps-per-CT branches were documented as pending on 2026-08-11;
- the retained hybrid `004_TC1_H_01/FM.dat` was generated from shorter
  histories and is clearly marked as a historical draft.

Read `hrles/README.md` and recheck all cloud statuses before promoting any new
case or replacing the hybrid FM draft.

## Important Technical Decisions

### Pitching moment

Flow360 histories use a 72-inch moment reference while the requested HLPW6
reference is 30 inches. Corrected values use:

```text
CMy_30in = CMy_72in * (72 / 30) = CMy_72in * 2.4
```

Use `scripts/cmy_normalization.py`; do not duplicate this arithmetic in another
script. The correction changes absolute CMy but does not change relative ICC
pass/fail gates.

### Case selection

Do not select a case merely because its name contains the largest iteration
count. Use `scripts/submission_selection.py` and the locked selection file.
Selection accounts for terminal leaves, corrupt or incomplete histories,
fallbacks, and reviewed continuation chains.

### Iterative convergence

The lock records mean agreement, normalized W20 slope, and standard-deviation
requirements. The exact numerical interpretation of "essentially zero slope"
was not supplied as an executable workshop threshold, so related failures are
labeled provisional. ICC is guidance for whether more iterations may help, not
a grading rule.

## What Is Not In Git

- Volume meshes
- Flow360 credentials
- Raw or extracted surface archives
- Raw or extracted volume archives
- VTK/PVTU/VTU files
- Broad regenerable plot directories
- HRLES ParaView archives and raw VTU/PVTU time sequences

The excluded RANS products accounted for more than 48 GB; their original local
copies are temporarily quarantined under
`.local/handoff_archive/2026-08-14/`. The excluded HRLES surface/ParaView data
remain in the separate local source workspace and can also be recovered from
the recorded cloud case IDs.

## Recommended Next Work

1. Confirm the new owner can authenticate to the same Flow360 organization and
   access representative case IDs from the registry.
2. Run `make check` in a fresh environment.
3. Verify the four canonical `.dat` checksums and inspect the submission
   readiness summary.
4. Treat `final_submission_case_selection.csv` as immutable until a deliberate
   new lock is created.
5. If more iterations are run, create children with the generic continuation
   operation, update the registry, pull histories, rerun the selection/audit,
   and create a new lock version. Never overwrite the old cloud case.
6. Re-download surface or volume data only for a specific analysis. Keep those
   caches outside Git.
7. For HRLES, query the pending production/time-step cases, pull completed
   histories, rerun temporal convergence, and create a reviewed hybrid lock
   before submission.

## Local Cleanup Record

The handoff cleanup did not irreversibly delete the excluded material. It moved
it to `.local/handoff_archive/2026-08-14/`, which is ignored by Git. Once the
published repository has been cloned and validated elsewhere, that quarantine
can be deleted manually to reclaim disk space.
