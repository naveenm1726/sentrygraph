"""The domain layer stays pure: no I/O, no third-party code, no future layers.

Complements ``test_import_boundaries.py`` (which enforces layering) and
``test_security_invariants.py`` (which enforces no execution and no network) with
the two guarantees specific to the canonical model:

* the domain performs no filesystem access, and
* the domain contains no vulnerability, risk or remediation concepts.

The second is the concrete mechanism that stops later milestones redefining the
canonical graph (PRD section 21, graph-model section 9). Enrichment attaches via
overlays keyed by ``instance_id`` -- never by widening a domain type, not even
with an optional field defaulting to ``None``.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.foundation

_STDLIB = set(sys.stdlib_module_names) | {"__future__"}

#: Importing any of these implies filesystem access.
FILESYSTEM_MODULES = frozenset(
    {
        "pathlib",
        "os",
        "shutil",
        "tempfile",
        "glob",
        "fileinput",
        "sqlite3",
        "shelve",
        "dbm",
        "zipfile",
        "tarfile",
        "csv",
        "configparser",
    }
)

#: Serialization/deserialization that could execute code or load foreign state.
UNSAFE_SERIALIZATION_MODULES = frozenset({"pickle", "marshal", "shelve"})

#: Tokens that would signal a future enrichment layer leaking into the core.
ENRICHMENT_TOKENS = frozenset(
    {
        "vulnerability",
        "vulnerabilities",
        "cve",
        "cvss",
        "severity",
        "advisory",
        "exploit",
        "risk",
        "riskscore",
        "remediation",
        "remediate",
        "upgradecandidate",
        "fixversion",
        "patchversion",
        "epss",
        "kev",
    }
)

#: Layers that must remain pure. ``graph`` is the (currently empty) builder
#: package; the canonical model itself lives in ``domain``.
PURE_LAYERS = ("domain", "graph")


def _domain_sources(src_root: Path) -> list[tuple[Path, ast.Module]]:
    parsed: list[tuple[Path, ast.Module]] = []
    for layer in PURE_LAYERS:
        for path in sorted((src_root / layer).rglob("*.py")):
            parsed.append(
                (
                    path.relative_to(src_root),
                    ast.parse(path.read_text(encoding="utf-8"), str(path)),
                )
            )
    return parsed


def _imported_roots(tree: ast.Module) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_the_scan_actually_finds_domain_sources(src_root: Path) -> None:
    """Guard the guard: an empty scan would make every test below vacuous."""
    sources = _domain_sources(src_root)
    assert len(sources) >= 6, f"expected the domain modules, scanned {len(sources)} files"


def test_domain_has_no_filesystem_access(src_root: Path) -> None:
    violations = [
        f"{rel.as_posix()}: imports {sorted(_imported_roots(tree) & FILESYSTEM_MODULES)}"
        for rel, tree in _domain_sources(src_root)
        if _imported_roots(tree) & FILESYSTEM_MODULES
    ]
    assert not violations, "Filesystem access in the pure layers:\n  " + "\n  ".join(violations)


def test_domain_has_no_unsafe_serialization(src_root: Path) -> None:
    violations = [
        f"{rel.as_posix()}: imports {sorted(_imported_roots(tree) & UNSAFE_SERIALIZATION_MODULES)}"
        for rel, tree in _domain_sources(src_root)
        if _imported_roots(tree) & UNSAFE_SERIALIZATION_MODULES
    ]
    assert not violations, "Unsafe serialization in the pure layers:\n  " + "\n  ".join(violations)


def test_domain_imports_only_stdlib_and_itself(src_root: Path) -> None:
    violations: list[str] = []
    for rel, tree in _domain_sources(src_root):
        for root in _imported_roots(tree):
            if root not in _STDLIB and root != "sentrygraph":
                violations.append(f"{rel.as_posix()}: third-party import {root!r}")
    assert not violations, "Third-party imports in the pure layers:\n  " + "\n  ".join(violations)


def test_domain_declares_no_enrichment_fields_or_classes(src_root: Path) -> None:
    """No vulnerability, risk or remediation concept may appear in the core."""
    violations: list[str] = []
    for rel, tree in _domain_sources(src_root):
        for node in ast.walk(tree):
            name: str | None = None
            if isinstance(node, ast.ClassDef):
                name = node.name
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                name = node.target.id
            elif isinstance(node, ast.FunctionDef):
                name = node.name
            if name is None:
                continue
            flattened = name.replace("_", "").lower()
            for token in ENRICHMENT_TOKENS:
                if token in flattened:
                    violations.append(f"{rel.as_posix()}: {name!r} contains {token!r}")
    assert not violations, (
        "Future-layer enrichment concepts found in the canonical model:\n  "
        + "\n  ".join(violations)
    )


def test_domain_defines_no_network_or_fetch_helpers(src_root: Path) -> None:
    """A `fetch`/`download` helper would invite following a `resolved` URL."""
    forbidden = ("fetch", "download", "request", "urlopen")
    violations: list[str] = []
    for rel, tree in _domain_sources(src_root):
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                flattened = node.name.replace("_", "").lower()
                for token in forbidden:
                    if token in flattened:
                        violations.append(f"{rel.as_posix()}: {node.name!r}")
    assert not violations, (
        "Network-shaped helpers in the pure layers:\n  " + "\n  ".join(violations)
    )
