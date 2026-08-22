"""DependencyGraph: invariants, canonical ordering, immutability, derived views."""

from __future__ import annotations

import pytest

from sentrygraph.domain import (
    SCHEMA_VERSION,
    AppliedLimits,
    DependencyEdge,
    DependencyGraph,
    DependencyScope,
    GraphInvariantViolation,
    GraphMetrics,
    InternalFailure,
    PackageIdentity,
    PackageInstance,
    ProjectNode,
)

pytestmark = pytest.mark.domain

PROJECT = ProjectNode(name="app", version="1.0.0")

DEBUG_HOISTED = PackageInstance(
    identity=PackageIdentity.npm("debug", "4.4.3"), install_path="node_modules/debug"
)
DEBUG_NESTED = PackageInstance(
    identity=PackageIdentity.npm("debug", "2.6.9"),
    install_path="node_modules/express/node_modules/debug",
)
EXPRESS = PackageInstance(
    identity=PackageIdentity.npm("express", "4.18.2"), install_path="node_modules/express"
)


def edge(source: str, target: str, **overrides: object) -> DependencyEdge:
    kwargs: dict[str, object] = {
        "source_id": source,
        "target_id": target,
        "declared_name": "debug",
        "declared_range": "2.6.9",
    }
    kwargs.update(overrides)
    return DependencyEdge(**kwargs)  # type: ignore[arg-type]


# -- construction -----------------------------------------------------------


def test_empty_graph_has_a_root() -> None:
    graph = DependencyGraph.build(PROJECT)
    assert graph.project.node_id == "project:root"
    assert graph.instances == ()
    assert graph.edges == ()
    assert graph.schema_version == SCHEMA_VERSION


def test_ecosystem_is_taken_from_the_project() -> None:
    assert DependencyGraph.build(PROJECT).ecosystem == "npm"


def test_graph_holds_instances_and_edges() -> None:
    graph = DependencyGraph.build(
        PROJECT, [EXPRESS, DEBUG_NESTED], [edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id)]
    )
    assert len(graph.instances) == 2
    assert len(graph.edges) == 1


# -- invariants -------------------------------------------------------------


def test_duplicate_instance_id_is_rejected() -> None:
    duplicate = PackageInstance(
        identity=PackageIdentity.npm("debug", "4.4.3"), install_path="node_modules/debug"
    )
    with pytest.raises(GraphInvariantViolation) as caught:
        DependencyGraph.build(PROJECT, [DEBUG_HOISTED, duplicate])
    assert caught.value.detail["instance_id"] == DEBUG_HOISTED.instance_id


def test_edge_with_unknown_source_is_rejected() -> None:
    with pytest.raises(GraphInvariantViolation) as caught:
        DependencyGraph.build(
            PROJECT,
            [DEBUG_NESTED],
            [edge("npm:ghost@1.0.0#node_modules/ghost", DEBUG_NESTED.instance_id)],
        )
    assert "source" in caught.value.message


def test_edge_with_unknown_target_is_rejected() -> None:
    with pytest.raises(GraphInvariantViolation) as caught:
        DependencyGraph.build(
            PROJECT, [EXPRESS], [edge(EXPRESS.instance_id, "npm:ghost@1.0.0#node_modules/ghost")]
        )
    assert "target" in caught.value.message


def test_edge_from_the_project_root_is_allowed() -> None:
    graph = DependencyGraph.build(
        PROJECT, [DEBUG_HOISTED], [edge(PROJECT.node_id, DEBUG_HOISTED.instance_id)]
    )
    assert len(graph.edges) == 1


def test_duplicate_edge_is_rejected_rather_than_silently_collapsed() -> None:
    """Deduplication is the builder's job; collapsing here would hide its bug."""
    one = edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id)
    two = edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id)
    with pytest.raises(GraphInvariantViolation):
        DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_NESTED], [one, two])


def test_edges_differing_only_by_scope_are_both_kept() -> None:
    graph = DependencyGraph.build(
        PROJECT,
        [EXPRESS, DEBUG_NESTED],
        [
            edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id, scope=DependencyScope.PEER),
            edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id, scope=DependencyScope.DEV),
        ],
    )
    assert len(graph.edges) == 2


def test_mismatched_ecosystem_is_rejected() -> None:
    foreign = PackageInstance(
        identity=PackageIdentity(ecosystem="pypi", name="requests", version="2.0.0"),
        install_path="site-packages/requests",
    )
    with pytest.raises(GraphInvariantViolation):
        DependencyGraph.build(PROJECT, [foreign])


def test_invariant_violation_is_an_internal_failure() -> None:
    """It signals a builder bug, not bad input, so it maps to internal failure."""
    assert issubclass(GraphInvariantViolation, InternalFailure)


def test_two_instances_of_one_identity_are_never_merged() -> None:
    same_identity_two_paths = [
        PackageInstance(identity=PackageIdentity.npm("debug", "2.6.9"), install_path=path)
        for path in ("node_modules/a/node_modules/debug", "node_modules/b/node_modules/debug")
    ]
    graph = DependencyGraph.build(PROJECT, same_identity_two_paths)
    assert len(graph.instances) == 2
    assert len(graph.identity_index()["npm:debug@2.6.9"]) == 2


# -- canonical ordering -----------------------------------------------------


def test_instance_order_is_independent_of_insertion_order() -> None:
    forward = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_HOISTED, DEBUG_NESTED])
    reverse = DependencyGraph.build(PROJECT, [DEBUG_NESTED, DEBUG_HOISTED, EXPRESS])
    assert [i.instance_id for i in forward.instances] == [i.instance_id for i in reverse.instances]
    assert forward == reverse


def test_instances_sort_by_ecosystem_name_version_path() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_NESTED, DEBUG_HOISTED])
    assert [i.sort_key for i in graph.instances] == sorted(i.sort_key for i in graph.instances)


def test_edge_order_is_independent_of_insertion_order() -> None:
    first = edge(PROJECT.node_id, EXPRESS.instance_id, declared_name="express")
    second = edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id)
    forward = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_NESTED], [first, second])
    reverse = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_NESTED], [second, first])
    assert [e.edge_id for e in forward.edges] == [e.edge_id for e in reverse.edges]
    assert forward == reverse


def test_canonical_data_is_identical_regardless_of_insertion_order() -> None:
    forward = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_HOISTED])
    reverse = DependencyGraph.build(PROJECT, [DEBUG_HOISTED, EXPRESS])
    assert forward.to_canonical_data() == reverse.to_canonical_data()


# -- immutability -----------------------------------------------------------


def test_graph_is_immutable() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS])
    with pytest.raises((AttributeError, TypeError)):
        graph.instances = ()  # type: ignore[misc]


def test_instances_by_id_view_cannot_be_mutated() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS])
    with pytest.raises(TypeError):
        graph.instances_by_id["x"] = EXPRESS  # type: ignore[index]


def test_identity_index_view_cannot_be_mutated() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS])
    with pytest.raises(TypeError):
        graph.identity_index()["x"] = ()  # type: ignore[index]


def test_instances_and_edges_are_tuples() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS])
    assert isinstance(graph.instances, tuple)
    assert isinstance(graph.edges, tuple)


# -- accessors and derived views --------------------------------------------


def test_instance_lookup() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS])
    assert graph.instance(EXPRESS.instance_id) == EXPRESS
    assert graph.instance("npm:missing@1.0.0#node_modules/missing") is None


def test_contains_node_covers_root_and_instances() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS])
    assert graph.contains_node(PROJECT.node_id)
    assert graph.contains_node(EXPRESS.instance_id)
    assert not graph.contains_node("nope")


def test_direct_instance_ids_derive_is_direct() -> None:
    graph = DependencyGraph.build(
        PROJECT,
        [EXPRESS, DEBUG_NESTED],
        [
            edge(PROJECT.node_id, EXPRESS.instance_id, declared_name="express"),
            edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id),
        ],
    )
    assert graph.direct_instance_ids() == frozenset({EXPRESS.instance_id})


def test_direct_and_transitive_sets_may_overlap() -> None:
    """A package can be both directly declared and transitively required."""
    graph = DependencyGraph.build(
        PROJECT,
        [EXPRESS, DEBUG_HOISTED],
        [
            edge(PROJECT.node_id, DEBUG_HOISTED.instance_id, declared_range="^4.0.0"),
            edge(PROJECT.node_id, EXPRESS.instance_id, declared_name="express"),
            edge(EXPRESS.instance_id, DEBUG_HOISTED.instance_id, declared_range="^4.0.0"),
        ],
    )
    direct = graph.direct_instance_ids()
    transitive = {e.target_id for e in graph.edges if e.source_id != PROJECT.node_id}
    assert DEBUG_HOISTED.instance_id in direct
    assert DEBUG_HOISTED.instance_id in transitive
    assert len(direct) + len(transitive) != len(graph.instances)


def test_edges_from_and_to() -> None:
    outgoing = edge(EXPRESS.instance_id, DEBUG_NESTED.instance_id)
    graph = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_NESTED], [outgoing])
    assert graph.edges_from(EXPRESS.instance_id) == (outgoing,)
    assert graph.edges_to(DEBUG_NESTED.instance_id) == (outgoing,)
    assert graph.edges_from(DEBUG_NESTED.instance_id) == ()


def test_identity_index_groups_instances_without_collapsing_them() -> None:
    graph = DependencyGraph.build(PROJECT, [DEBUG_HOISTED, DEBUG_NESTED])
    index = graph.identity_index()
    assert index["npm:debug@4.4.3"] == (DEBUG_HOISTED.instance_id,)
    assert index["npm:debug@2.6.9"] == (DEBUG_NESTED.instance_id,)
    assert len(graph.instances) == 2


# -- metrics and limits -----------------------------------------------------


def test_metrics_default_to_not_calculated() -> None:
    """None means "not calculated" - distinct from a calculated zero."""
    metrics = DependencyGraph.build(PROJECT, [EXPRESS]).metrics
    assert metrics.is_calculated is False
    assert metrics.instance_count is None
    assert metrics.edge_count is None


def test_calculated_zero_is_distinguishable_from_not_calculated() -> None:
    assert GraphMetrics(edge_count=0).is_calculated is True
    assert GraphMetrics(edge_count=0).edge_count == 0
    assert GraphMetrics.not_calculated().edge_count is None


def test_graph_does_not_auto_populate_metrics() -> None:
    """Phase 1 defines the structure; Phase 5 computes the values."""
    graph = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_NESTED])
    assert graph.metrics.instance_count is None


def test_limits_default_to_not_recorded() -> None:
    limits = DependencyGraph.build(PROJECT).limits
    assert limits.is_recorded is False
    assert limits.max_package_entries is None


def test_limits_can_be_recorded() -> None:
    limits = AppliedLimits(max_package_entries=50_000)
    graph = DependencyGraph.build(PROJECT, limits=limits)
    assert graph.limits.is_recorded is True
    assert graph.limits.max_package_entries == 50_000


# -- no enrichment fields ---------------------------------------------------


def test_graph_has_no_vulnerability_risk_or_remediation_fields() -> None:
    forbidden = {
        "vulnerability",
        "vulnerabilities",
        "cve",
        "cvss",
        "severity",
        "risk",
        "risk_score",
        "advisory",
        "exploit",
        "remediation",
        "patch",
        "fix_version",
    }
    for cls in (DependencyGraph, PackageInstance, DependencyEdge, ProjectNode, GraphMetrics):
        assert not (set(cls.__dataclass_fields__) & forbidden), cls.__name__


# -- canonical data ---------------------------------------------------------


def test_to_canonical_data_shape() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS])
    data = graph.to_canonical_data()
    assert list(data) == sorted(data)
    assert set(data) == {
        "ecosystem",
        "edges",
        "instances",
        "limits",
        "metrics",
        "project",
        "schema_version",
    }


def test_to_canonical_data_contains_no_run_specific_values() -> None:
    text = repr(DependencyGraph.build(PROJECT, [EXPRESS]).to_canonical_data())
    for forbidden in ("timestamp", "created_at", "generated_at", "hostname", "duration", "elapsed"):
        assert forbidden not in text


def test_to_canonical_data_is_stable_across_calls() -> None:
    graph = DependencyGraph.build(PROJECT, [EXPRESS, DEBUG_NESTED])
    assert graph.to_canonical_data() == graph.to_canonical_data()
