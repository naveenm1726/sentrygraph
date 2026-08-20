"""The package skeleton imports cleanly and declares the ratified layers."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

pytestmark = pytest.mark.foundation

EXPECTED_LAYERS = [
    "sentrygraph.domain",
    "sentrygraph.graph",
    "sentrygraph.ecosystems",
    "sentrygraph.ecosystems.npm",
    "sentrygraph.ingestion",
    "sentrygraph.services",
    "sentrygraph.api",
]


def test_root_package_imports_and_declares_version() -> None:
    module = importlib.import_module("sentrygraph")
    assert module.__version__ == "0.1.0"


@pytest.mark.parametrize("layer", EXPECTED_LAYERS)
def test_each_layer_package_imports(layer: str) -> None:
    """Every ratified layer exists and is importable."""
    assert importlib.import_module(layer) is not None


def test_domain_layer_is_still_empty(src_root: Path) -> None:
    """Guard: Phase 1 (domain model) must not be implemented during Phase 0.

    If this fails because the domain model was implemented, delete this test as
    part of the Phase 1 change - do not weaken it silently.
    """
    domain_modules = [p for p in (src_root / "domain").glob("*.py") if p.name != "__init__.py"]
    assert domain_modules == [], f"Unexpected Phase 1 domain modules present: {domain_modules}"
