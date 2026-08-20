"""Shared pytest fixtures and repository-location helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
SRC_ROOT = BACKEND_ROOT / "src" / "sentrygraph"


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Absolute path to the repository root."""
    return REPO_ROOT


@pytest.fixture(scope="session")
def src_root() -> Path:
    """Absolute path to the ``sentrygraph`` package source."""
    return SRC_ROOT
