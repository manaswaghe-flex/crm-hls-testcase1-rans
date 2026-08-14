"""Shared path helpers for scripts that may live in nested directories."""

from __future__ import annotations

from pathlib import Path


def find_repo_root(start: Path | None = None) -> Path:
    """Find the CRM-HLS repo root by walking upward from a script path."""
    start = (start or Path(__file__)).resolve()
    candidates = [start if start.is_dir() else start.parent, *start.parents]
    for path in candidates:
        if (path / "data").is_dir() and (path / "scripts").is_dir():
            return path
    raise RuntimeError(f"Could not find repo root from {start}")


REPO_ROOT = find_repo_root()
DATA_DIR = REPO_ROOT / "data"
OUTPUTS_DIR = REPO_ROOT / "outputs"
CONFIGS_DIR = REPO_ROOT / "configs" if (REPO_ROOT / "configs").exists() else REPO_ROOT / "config"


def repo_path(*parts: str) -> Path:
    return REPO_ROOT.joinpath(*parts)
