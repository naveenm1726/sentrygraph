"""Architectural boundary enforcement.

The ratified layering is::

    api -> services -> ingestion / ecosystems -> graph -> domain

Dependencies point INWARD only, and the two innermost layers (``domain``,
``graph``) import no third-party package at all. This test turns that principle
into a build failure so it cannot erode across milestones (PRD section 4/21).

Widening a rule here is an architectural change and requires an ADR.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.foundation

#: Modules that belong to the standard library (plus ``__future__``).
_STDLIB = set(sys.stdlib_module_names) | {"__future__"}

#: layer -> (first-party layers it may import, third-party roots it may import)
LAYER_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # The canonical graph core: pure, framework-free, dependency-free.
    "domain": (frozenset(), frozenset()),
    # Graph construction. Phase 5 may add a networkx adapter, but only under
    # graph/adapters/ and only by amending this rule via ADR.
    "graph": (frozenset({"domain"}), frozenset()),
    # Pure-Python parsing and resolution (ADR-0010: no subprocess, no npm).
    "ecosystems": (frozenset({"domain"}), frozenset()),
    "ingestion": (frozenset({"domain", "_root"}), frozenset()),
    "services": (
        frozenset({"domain", "graph", "ecosystems", "ingestion", "_root"}),
        frozenset(),
    ),
    # Only the outermost layer may touch the web framework.
    "api": (
        frozenset({"domain", "graph", "services", "ingestion", "_root"}),
        frozenset({"fastapi", "pydantic", "starlette"}),
    ),
    # Top-level modules such as config.py.
    "_root": (frozenset(), frozenset({"pydantic", "pydantic_settings"})),
}


def _layer_of(relative_path: Path) -> str:
    """Return the layer name for a source file relative to the package root."""
    return relative_path.parts[0] if len(relative_path.parts) > 1 else "_root"


def _layer_of_module(dotted: str) -> str:
    """Return the layer for a first-party ``sentrygraph.*`` module path.

    Anything that is not one of the declared layer packages is a top-level
    module such as ``sentrygraph.config``, which belongs to the ``_root`` layer.
    """
    parts = dotted.split(".")
    if len(parts) > 1 and parts[1] in LAYER_RULES:
        return parts[1]
    return "_root"


def _absolute_module(node: ast.ImportFrom, file_module_parts: list[str]) -> str:
    """Resolve a possibly-relative ``from ... import ...`` to an absolute module."""
    if not node.level:
        return node.module or ""
    base = file_module_parts[: len(file_module_parts) - node.level + 1]
    return ".".join([*base, node.module]) if node.module else ".".join(base)


def _imported_roots(tree: ast.AST, file_module_parts: list[str]) -> list[str]:
    """Collect every imported module path in a parsed source file."""
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            resolved = _absolute_module(node, file_module_parts)
            if resolved:
                found.append(resolved)
    return found


def _source_files(src_root: Path) -> list[Path]:
    return sorted(src_root.rglob("*.py"))


def test_layer_rules_cover_every_package(src_root: Path) -> None:
    """Every package directory must have an explicit rule (no silent defaults)."""
    relative_paths = (f.relative_to(src_root) for f in _source_files(src_root))
    packages = {p.parts[0] for p in relative_paths if len(p.parts) > 1}
    # ecosystems/npm is governed by the "ecosystems" rule.
    undeclared = packages - set(LAYER_RULES)
    assert not undeclared, f"Packages without a declared boundary rule: {sorted(undeclared)}"


def test_no_layer_violations(src_root: Path) -> None:
    """No source file may import outside its layer's allowlist."""
    violations: list[str] = []

    for path in _source_files(src_root):
        relative = path.relative_to(src_root)
        layer = _layer_of(relative)
        allowed_first_party, allowed_third_party = LAYER_RULES[layer]
        module_parts = ["sentrygraph", *relative.with_suffix("").parts]

        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for imported in _imported_roots(tree, module_parts):
            root = imported.split(".")[0]

            if root in _STDLIB:
                continue

            if root == "sentrygraph":
                target_layer = _layer_of_module(imported)
                if target_layer != layer and target_layer not in allowed_first_party:
                    violations.append(
                        f"{relative.as_posix()}: layer '{layer}' imports "
                        f"first-party layer '{target_layer}' ({imported})"
                    )
                continue

            if root not in allowed_third_party:
                violations.append(
                    f"{relative.as_posix()}: layer '{layer}' imports "
                    f"third-party '{root}' ({imported})"
                )

    assert not violations, "Architectural boundary violations:\n  " + "\n  ".join(violations)


def test_domain_and_graph_are_dependency_free(src_root: Path) -> None:
    """Explicit, separately-named guard on the two purest layers."""
    for layer in ("domain", "graph"):
        for path in sorted((src_root / layer).rglob("*.py")):
            relative = path.relative_to(src_root)
            module_parts = ["sentrygraph", *relative.with_suffix("").parts]
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for imported in _imported_roots(tree, module_parts):
                root = imported.split(".")[0]
                assert root in _STDLIB or root == "sentrygraph", (
                    f"{relative.as_posix()} imports non-stdlib '{root}'; "
                    f"the '{layer}' layer must stay dependency-free"
                )
