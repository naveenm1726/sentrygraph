"""Mechanical enforcement of the two hardest ratified security rules.

LOCKED rules being enforced:
  * Analyzed project code must NEVER be executed.
  * M1 runtime analysis performs NO network requests.

These are static (AST) checks over the shipped source. They cannot prove
absence of a runtime call reached by exotic indirection, but they close the
realistic path: someone adding ``import subprocess`` or ``import httpx`` to the
analysis path during a later milestone. Relaxing either list requires an ADR.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.foundation

#: Importing any of these anywhere in the shipped package implies the ability
#: to execute code. Forbidden across every layer, including the API.
EXECUTION_MODULES = frozenset(
    {"subprocess", "pty", "ctypes", "commands", "popen2", "multiprocessing"}
)

#: Callables that execute or compile arbitrary code.
EXECUTION_CALLS = frozenset({"eval", "exec", "compile"})

#: ``os`` members that spawn processes.
OS_EXECUTION_ATTRS = frozenset({"system", "popen", "execv", "execve", "execl", "execlp",
                                "execvp", "spawnl", "spawnv", "spawnve", "posix_spawn"})

#: Networking modules. Forbidden in the ANALYSIS path. The ``api`` layer is
#: excluded because serving HTTP is its purpose.
NETWORK_MODULES = frozenset(
    {"socket", "ssl", "http", "urllib", "urllib3", "requests", "httpx",
     "ftplib", "smtplib", "telnetlib", "xmlrpc", "webbrowser", "aiohttp"}
)

#: Layers that constitute the untrusted-input analysis path.
ANALYSIS_LAYERS = frozenset({"domain", "graph", "ecosystems", "ingestion", "services", "_root"})


def _layer_of(relative: Path) -> str:
    return relative.parts[0] if len(relative.parts) > 1 else "_root"


def _iter_sources(src_root: Path) -> list[tuple[Path, ast.Module]]:
    parsed: list[tuple[Path, ast.Module]] = []
    for path in sorted(src_root.rglob("*.py")):
        parsed.append(
            (path.relative_to(src_root), ast.parse(path.read_text(encoding="utf-8"), str(path)))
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


def test_no_process_execution_anywhere(src_root: Path) -> None:
    """No shipped module may import a process-spawning library."""
    violations = [
        f"{rel.as_posix()}: imports '{sorted(_imported_roots(tree) & EXECUTION_MODULES)}'"
        for rel, tree in _iter_sources(src_root)
        if _imported_roots(tree) & EXECUTION_MODULES
    ]
    assert not violations, (
        "Execution-capable imports found; analyzed project code must never be executed:\n  "
        + "\n  ".join(violations)
    )


def test_no_dynamic_code_execution_calls(src_root: Path) -> None:
    """No shipped module may call eval/exec/compile or os process-spawn helpers."""
    violations: list[str] = []
    for rel, tree in _iter_sources(src_root):
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if isinstance(func, ast.Name) and func.id in EXECUTION_CALLS:
                violations.append(f"{rel.as_posix()}:{node.lineno}: calls {func.id}()")
            elif isinstance(func, ast.Attribute) and func.attr in OS_EXECUTION_ATTRS:
                violations.append(f"{rel.as_posix()}:{node.lineno}: calls .{func.attr}()")
    assert not violations, "Dynamic execution calls found:\n  " + "\n  ".join(violations)


def test_analysis_path_has_no_network_imports(src_root: Path) -> None:
    """The analysis path must be network-free (the API layer is exempt)."""
    violations: list[str] = []
    for rel, tree in _iter_sources(src_root):
        if _layer_of(rel) not in ANALYSIS_LAYERS:
            continue
        offending = _imported_roots(tree) & NETWORK_MODULES
        if offending:
            violations.append(f"{rel.as_posix()}: imports {sorted(offending)}")
    assert not violations, (
        "Network imports in the analysis path; M1 analysis must be network-free:\n  "
        + "\n  ".join(violations)
    )
