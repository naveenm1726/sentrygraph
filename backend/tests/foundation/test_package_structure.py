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


def test_domain_layer_is_implemented(src_root: Path) -> None:
    """Phase 1 replaced the Phase 0 "domain must stay empty" tripwire.

    That guard existed to stop the domain model appearing early; it was removed
    as part of the authorized Phase 1 change rather than weakened.
    """
    modules = {p.stem for p in (src_root / "domain").glob("*.py")} - {"__init__"}
    assert {"errors", "identity", "instance", "edge", "project", "graph"} <= modules


def test_domain_exports_the_ratified_contracts() -> None:
    """The public surface matches docs/architecture/graph-model.md."""
    domain = importlib.import_module("sentrygraph.domain")
    for name in (
        "PackageIdentity",
        "PackageInstance",
        "DependencyEdge",
        "ProjectNode",
        "DependencyGraph",
        "GraphMetrics",
        "AppliedLimits",
        "SentryGraphError",
    ):
        assert hasattr(domain, name), f"domain does not export {name}"


def test_vertical_slice_modules_exist(src_root: Path) -> None:
    """The demo slice populated ecosystems, graph, ingestion and services.

    This replaces the Phase 1 "later layers must stay empty" tripwire, which was
    removed as part of the authorized slice rather than weakened.
    """
    expected = {
        "ecosystems/npm": {"manifest", "lockfile", "resolver"},
        "graph": {"metrics", "serialize"},
        "ingestion": {"json_input"},
        "services": {"analysis"},
    }
    for layer, modules in expected.items():
        found = {p.stem for p in (src_root / layer).glob("*.py")} - {"__init__"}
        assert modules <= found, f"{layer} missing {modules - found}"
