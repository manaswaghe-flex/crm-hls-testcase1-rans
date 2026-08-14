# Submission-Validation Presentation

The PPTX and PDF in this directory are the final technical handoff deck. The
slide montage, outline, speaker notes, build validation, and asset manifest
document its contents.

The manifest's `source_path` column points to the tracked figure or table used
for each slide. Its `copied_asset_path` column records the temporary build copy
that existed when the deck was generated. Those duplicate assets and rendered
slide previews are intentionally ignored because the source files and embedded
PPTX media are already retained.

Regenerate with:

```bash
source .flow_env/bin/activate
python scripts/plotting_analysis/build_submission_validation_presentation.py
```
