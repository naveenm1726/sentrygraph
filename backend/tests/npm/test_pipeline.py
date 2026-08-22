"""npm parsing, resolution and graph construction over the committed fixture.

No network. The fixture is a real npm-generated lockfile committed to the repo.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from sentrygraph.domain import (
    DependencyGraph,
    MalformedLockfile,
    ResourceLimitExceeded,
    UnresolvedDependency,
    UnsupportedLockfileVersion,
    UnsupportedProject,
)
from sentrygraph.ecosystems.npm.lockfile import parse_lockfile
from sentrygraph.ecosystems.npm.manifest import parse_manifest
from sentrygraph.ecosystems.npm.resolver import resolve_project, resolve_scope_walk
from sentrygraph.graph.metrics import compute_metrics
from sentrygraph.graph.serialize import to_canonical_json
from sentrygraph.ingestion.json_input import decode_json_input
from sentrygraph.services.analysis import analyze

pytestmark = pytest.mark.npm

FIXTURES = Path(__file__).resolve().parents[3] / "benchmark" / "fixtures"
DEMO = FIXTURES / "demo"


def demo_bytes() -> tuple[bytes, bytes]:
    return (DEMO / "package.json").read_bytes(), (DEMO / "package-lock.json").read_bytes()


def demo_json() -> tuple[Any, Any]:
    """Decoded fixture documents. Typed loosely: these are raw JSON payloads."""
    manifest, lock = demo_bytes()
    return json.loads(manifest), json.loads(lock)


# -- fixture sanity ---------------------------------------------------------


def test_demo_fixture_is_committed_and_real() -> None:
    manifest, lock = demo_json()
    assert lock["lockfileVersion"] == 3
    assert len(lock["packages"]) > 50
    assert "express" in manifest["dependencies"]


# -- manifest ---------------------------------------------------------------


def test_manifest_parses() -> None:
    manifest, _ = demo_json()
    project, scopes = parse_manifest(manifest)
    assert project.name == "sentrygraph-demo-app"
    assert "express" in scopes.dependencies
    assert "rimraf" in scopes.dev_dependencies


def test_manifest_rejects_non_object() -> None:
    with pytest.raises(MalformedLockfile):
        parse_manifest(["not", "an", "object"])


def test_manifest_rejects_workspaces() -> None:
    with pytest.raises(UnsupportedProject):
        parse_manifest({"name": "x", "workspaces": ["packages/*"]})


@pytest.mark.parametrize(
    "spec",
    ["file:../local", "git+https://github.com/a/b.git", "https://example.com/x.tgz", "workspace:*"],
)
def test_manifest_rejects_unsupported_specifiers(spec: str) -> None:
    with pytest.raises(UnsupportedProject):
        parse_manifest({"name": "x", "dependencies": {"dep": spec}})


def test_manifest_accepts_npm_alias_specifier() -> None:
    _, scopes = parse_manifest({"name": "x", "dependencies": {"alias": "npm:lodash@^4"}})
    assert scopes.dependencies["alias"] == "npm:lodash@^4"


# -- lockfile ---------------------------------------------------------------


def test_v3_lockfile_parses() -> None:
    _, lock = demo_json()
    parsed = parse_lockfile(lock, max_package_entries=10_000)
    assert parsed.lockfile_version == 3
    assert "node_modules/express" in parsed.entries
    assert parsed.entries["node_modules/express"].version == "4.18.2"


def test_v2_lockfile_parses_using_the_packages_map() -> None:
    """v2 carries a legacy mirror that can disagree; only `packages` is read."""
    _, lock = demo_json()
    v2 = dict(lock)
    v2["lockfileVersion"] = 2
    v2["dependencies"] = {"express": {"version": "9.9.9-WRONG"}}
    parsed = parse_lockfile(v2, max_package_entries=10_000)
    assert parsed.lockfile_version == 2
    assert parsed.entries["node_modules/express"].version == "4.18.2"


@pytest.mark.parametrize("version", [1, 0, 4, "3", None, True])
def test_unsupported_lockfile_versions_are_rejected(version: object) -> None:
    _, lock = demo_json()
    bad = dict(lock)
    if version is None:
        bad.pop("lockfileVersion")
    else:
        bad["lockfileVersion"] = version
    with pytest.raises(UnsupportedLockfileVersion):
        parse_lockfile(bad, max_package_entries=10_000)


def test_lockfile_v1_is_explicitly_rejected() -> None:
    with pytest.raises(UnsupportedLockfileVersion) as caught:
        parse_lockfile({"lockfileVersion": 1, "dependencies": {}}, max_package_entries=10)
    assert caught.value.detail["found"] == 1


def test_missing_packages_map_is_malformed() -> None:
    with pytest.raises(MalformedLockfile):
        parse_lockfile({"lockfileVersion": 3}, max_package_entries=10)


def test_missing_root_entry_is_malformed() -> None:
    with pytest.raises(MalformedLockfile):
        parse_lockfile({"lockfileVersion": 3, "packages": {}}, max_package_entries=10)


def test_workspace_lockfile_is_rejected() -> None:
    lock = {"lockfileVersion": 3, "packages": {"": {"workspaces": ["packages/*"]}}}
    with pytest.raises(UnsupportedProject):
        parse_lockfile(lock, max_package_entries=10)


def test_link_entry_is_rejected() -> None:
    lock = {
        "lockfileVersion": 3,
        "packages": {"": {}, "node_modules/a": {"resolved": "packages/a", "link": True}},
    }
    with pytest.raises(UnsupportedProject):
        parse_lockfile(lock, max_package_entries=10)


@pytest.mark.parametrize(
    "resolved",
    ["git+https://github.com/a/b.git", "file:../local", "git://x/y.git"],
)
def test_non_registry_sources_are_rejected(resolved: str) -> None:
    lock = {
        "lockfileVersion": 3,
        "packages": {
            "": {},
            "node_modules/a": {"version": "1.0.0", "resolved": resolved, "integrity": "sha512-x"},
        },
    }
    with pytest.raises(UnsupportedProject):
        parse_lockfile(lock, max_package_entries=10)


def test_entry_limit_is_enforced() -> None:
    _, lock = demo_json()
    with pytest.raises(ResourceLimitExceeded):
        parse_lockfile(lock, max_package_entries=5)


def test_malformed_entry_version_is_rejected() -> None:
    lock = {
        "lockfileVersion": 3,
        "packages": {
            "": {},
            "node_modules/a": {
                "version": 123,
                "resolved": "https://registry.npmjs.org/a/-/a-1.tgz",
                "integrity": "sha512-x",
            },
        },
    }
    with pytest.raises(MalformedLockfile):
        parse_lockfile(lock, max_package_entries=10)


# -- resolution (the correctness-critical part) -----------------------------


def test_scope_walk_prefers_the_nested_copy() -> None:
    _, lock = demo_json()
    entries = parse_lockfile(lock, max_package_entries=10_000).entries
    target, examined = resolve_scope_walk(
        "node_modules/express", "debug", entries, max_steps=100
    )
    assert target == "node_modules/express/node_modules/debug"
    assert examined[0] == "node_modules/express/node_modules"


def test_scope_walk_falls_back_to_the_root_scope() -> None:
    _, lock = demo_json()
    entries = parse_lockfile(lock, max_package_entries=10_000).entries
    target, _ = resolve_scope_walk("node_modules/express", "qs", entries, max_steps=100)
    assert target == "node_modules/qs"


def test_scope_walk_returns_none_when_absent() -> None:
    _, lock = demo_json()
    entries = parse_lockfile(lock, max_package_entries=10_000).entries
    target, _ = resolve_scope_walk("", "not-a-real-package", entries, max_steps=100)
    assert target is None


def test_hoisting_assumption_would_have_been_wrong() -> None:
    """The measured failure mode: naive hoisting mis-targets real edges."""
    manifest, lock = demo_json()
    project, scopes = parse_manifest(manifest)
    parsed = parse_lockfile(lock, max_package_entries=10_000)
    result = resolve_project(
        project, scopes, parsed, max_dependency_depth=100, max_edge_count=10**6
    )

    wrong = 0
    for edge in result.edges:
        naive = f"node_modules/{edge.declared_name}"
        if naive in parsed.entries:
            naive_id = f"npm:{parsed.entries[naive].name}@{parsed.entries[naive].version}#{naive}"
            if naive_id != edge.target_id:
                wrong += 1
    assert wrong > 0, "fixture no longer exercises the nesting case"


def test_nested_and_hoisted_copies_are_distinct_instances() -> None:
    manifest, lock = demo_json()
    project, scopes = parse_manifest(manifest)
    parsed = parse_lockfile(lock, max_package_entries=10_000)
    result = resolve_project(
        project, scopes, parsed, max_dependency_depth=100, max_edge_count=10**6
    )

    debug = sorted(i.instance_id for i in result.instances if i.identity.name == "debug")
    assert len(debug) == 5
    assert len({i.identity.version for i in result.instances if i.identity.name == "debug"}) == 2


def test_unresolvable_production_dependency_fails_closed() -> None:
    manifest = {"name": "x", "dependencies": {"ghost": "^1.0.0"}}
    lock = {"lockfileVersion": 3, "packages": {"": {}}}
    project, scopes = parse_manifest(manifest)
    parsed = parse_lockfile(lock, max_package_entries=10)
    with pytest.raises(UnresolvedDependency):
        resolve_project(project, scopes, parsed, max_dependency_depth=10, max_edge_count=100)


def test_missing_optional_dependency_becomes_a_warning() -> None:
    manifest = {"name": "x", "optionalDependencies": {"fsevents": "^2.3.2"}}
    lock = {"lockfileVersion": 3, "packages": {"": {}}}
    project, scopes = parse_manifest(manifest)
    parsed = parse_lockfile(lock, max_package_entries=10)
    result = resolve_project(project, scopes, parsed, max_dependency_depth=10, max_edge_count=100)
    assert result.edges == ()
    assert len(result.warnings) == 1


def test_edge_limit_is_enforced() -> None:
    manifest, lock = demo_json()
    project, scopes = parse_manifest(manifest)
    parsed = parse_lockfile(lock, max_package_entries=10_000)
    with pytest.raises(ResourceLimitExceeded):
        resolve_project(project, scopes, parsed, max_dependency_depth=100, max_edge_count=5)


# -- graph, metrics, determinism -------------------------------------------


def build_demo_graph() -> DependencyGraph:
    manifest, lock = demo_json()
    project, scopes = parse_manifest(manifest)
    parsed = parse_lockfile(lock, max_package_entries=10_000)
    result = resolve_project(
        project, scopes, parsed, max_dependency_depth=100, max_edge_count=10**6
    )
    return DependencyGraph.build(project, result.instances, result.edges)


def test_graph_satisfies_its_invariants() -> None:
    graph = build_demo_graph()
    ids = {item.instance_id for item in graph.instances}
    for edge in graph.edges:
        assert edge.source_id == graph.project.node_id or edge.source_id in ids
        assert edge.target_id in ids


def test_metrics_are_derived_from_the_graph() -> None:
    graph = build_demo_graph()
    metrics = compute_metrics(graph)
    assert metrics.instance_count == len(graph.instances)
    assert metrics.edge_count == len(graph.edges)
    assert metrics.identity_count == len({i.identity.identity_key for i in graph.instances})
    assert (metrics.duplicate_version_count or 0) >= 1
    assert (metrics.max_depth or 0) >= 2
    assert metrics.direct_count == len(graph.direct_instance_ids())


def test_serialization_is_byte_identical_across_runs() -> None:
    assert to_canonical_json(build_demo_graph()) == to_canonical_json(build_demo_graph())


def test_serialization_has_no_run_specific_values() -> None:
    text = to_canonical_json(build_demo_graph())
    for forbidden in ("timestamp", "created_at", "analysis_id", "elapsed", "hostname"):
        assert forbidden not in text


def test_analysis_is_deterministic_end_to_end() -> None:
    manifest, lock = demo_bytes()
    first = analyze(manifest, lock)
    second = analyze(manifest, lock)
    assert to_canonical_json(first.graph) == to_canonical_json(second.graph)
    assert first.metrics == second.metrics
    assert first.analysis_id != second.analysis_id  # envelope varies, graph does not


# -- ingestion --------------------------------------------------------------


def test_oversized_input_is_rejected_before_parsing() -> None:
    with pytest.raises(ResourceLimitExceeded):
        decode_json_input(b'{"a": 1}', field="package.json", max_bytes=2)


def test_invalid_json_is_rejected() -> None:
    with pytest.raises(MalformedLockfile):
        decode_json_input(b'{"a": ', field="package.json", max_bytes=1000)


def test_empty_input_is_rejected() -> None:
    with pytest.raises(MalformedLockfile):
        decode_json_input(b"   ", field="package.json", max_bytes=1000)


def test_deeply_nested_json_is_rejected() -> None:
    payload = ("[" * 300) + ("]" * 300)
    with pytest.raises(ResourceLimitExceeded):
        decode_json_input(payload.encode(), field="package.json", max_bytes=10_000)


# -- service ----------------------------------------------------------------


def test_analyze_returns_a_complete_record() -> None:
    manifest, lock = demo_bytes()
    record = analyze(manifest, lock)
    assert record.lockfile_version == 3
    assert record.metrics.instance_count and record.metrics.instance_count > 50
    assert record.metrics.edge_count and record.metrics.edge_count > 50
    assert record.timings.total_ms > 0
