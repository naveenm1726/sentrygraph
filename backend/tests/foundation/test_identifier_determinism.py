"""Canonical identifiers are stable across processes, machines and hash seeds.

MVP section 10 requires identical input to produce equivalent output, and the
implementation target is byte-identical (ADR-0004). An identifier that varied
with ``PYTHONHASHSEED`` would silently break that on a different machine or a
different run, so this is verified by launching **fresh interpreters** rather
than by reasoning about it.

Launching a subprocess here is not a violation of the "never execute analyzed
project code" rule: this runs *our own* interpreter with a fixed literal
argument list and never touches an analyzed project. The shipped package still
contains no subprocess capability at all, which
``test_security_invariants.py`` enforces.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.foundation

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
SRC_ROOT = BACKEND_ROOT / "src"

#: Builds one of every identifier kind and prints them in a fixed order.
PROBE = """
from sentrygraph.domain import (
    AliasInfo, DependencyEdge, DependencyGraph, DependencyScope,
    PackageIdentity, PackageInstance, ProjectNode,
)

identity = PackageIdentity.npm("@scope/pkg", "1.0.0-beta.1")
hoisted = PackageInstance(identity=identity, install_path="node_modules/@scope/pkg")
nested = PackageInstance(
    identity=identity, install_path="node_modules/express/node_modules/@scope/pkg"
)
project = ProjectNode(name="app", version="1.0.0")
edge = DependencyEdge(
    source_id=project.node_id,
    target_id=hoisted.instance_id,
    declared_name="aliased",
    declared_range="^1.0.0",
    scope=DependencyScope.PEER,
    alias=AliasInfo("aliased", "@scope/pkg"),
)
graph = DependencyGraph.build(project, [nested, hoisted], [edge])

print(identity.identity_key)
print(hoisted.instance_id)
print(nested.instance_id)
print(edge.edge_id)
print([i.instance_id for i in graph.instances])
print(graph.to_canonical_data())
"""


def _run_probe(hash_seed: str) -> str:
    """Run the probe in a fresh interpreter with a given PYTHONHASHSEED."""
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = hash_seed
    env["PYTHONPATH"] = str(SRC_ROOT)
    completed = subprocess.run(
        [sys.executable, "-c", PROBE],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(BACKEND_ROOT),
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, f"probe failed:\n{completed.stderr}"
    return completed.stdout


@pytest.mark.parametrize("hash_seed", ["0", "1", "42", "random"])
def test_identifiers_are_identical_across_processes_and_hash_seeds(hash_seed: str) -> None:
    """Every identifier and the canonical data must match a baseline run."""
    baseline = _run_probe("0")
    assert _run_probe(hash_seed) == baseline


def test_probe_output_matches_the_in_process_values() -> None:
    """The subprocess and this process agree, so nothing is environment-bound."""
    from sentrygraph.domain import PackageIdentity, PackageInstance

    identity = PackageIdentity.npm("@scope/pkg", "1.0.0-beta.1")
    hoisted = PackageInstance(identity=identity, install_path="node_modules/@scope/pkg")

    lines = _run_probe("0").splitlines()
    assert lines[0] == identity.identity_key
    assert lines[1] == hoisted.instance_id


def test_identifiers_contain_no_random_or_time_derived_values() -> None:
    """A second run in this process must reproduce the first exactly."""
    first = _run_probe("7")
    second = _run_probe("7")
    assert first == second
