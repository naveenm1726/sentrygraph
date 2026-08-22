"""DependencyGraph -- the immutable canonical graph.

Nodes are :class:`~sentrygraph.domain.instance.PackageInstance` objects plus one
:class:`~sentrygraph.domain.project.ProjectNode` root. Edges connect node ids.

The graph validates its own invariants at construction and canonically orders
its contents, so two graphs built from the same data are equal and will
serialize identically regardless of the order a builder supplied things in.

This module contains **no** vulnerability, risk, remediation or UI concepts, and
must never gain any. Later milestones attach enrichment through overlays keyed
by ``instance_id`` (PRD section 21, graph-model section 9).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final

from sentrygraph.domain.edge import DependencyEdge
from sentrygraph.domain.errors import GraphInvariantViolation
from sentrygraph.domain.instance import PackageInstance
from sentrygraph.domain.project import ProjectNode

__all__ = ["SCHEMA_VERSION", "AppliedLimits", "DependencyGraph", "GraphMetrics"]

#: Canonical-format version. Bumping this is a breaking change.
SCHEMA_VERSION: Final = "1.0"


@dataclass(frozen=True, slots=True)
class GraphMetrics:
    """Graph statistics (graph-model section 7.2).

    Every field is ``None`` by default, meaning **not calculated**. That is
    deliberately distinct from ``0``, which would mean "calculated, and the
    answer is zero". Phase 5 computes these; Phase 1 must not invent them.

    ``direct_count`` and ``transitive_count`` describe **overlapping sets**: a
    package can be both directly declared and transitively required, so they do
    not sum to ``instance_count`` (ADR-0013 section 3).
    """

    instance_count: int | None = None
    edge_count: int | None = None
    identity_count: int | None = None
    distinct_package_names: int | None = None
    duplicate_version_count: int | None = None
    max_depth: int | None = None
    cycle_count: int | None = None
    direct_count: int | None = None
    transitive_count: int | None = None
    both_direct_and_transitive_count: int | None = None

    @classmethod
    def not_calculated(cls) -> GraphMetrics:
        """Explicit constructor for "no metrics have been computed"."""
        return cls()

    @property
    def is_calculated(self) -> bool:
        """True only when at least one metric has actually been computed."""
        return any(
            getattr(self, name) is not None for name in self.__dataclass_fields__
        )

    def to_canonical_data(self) -> dict[str, int | None]:
        return {name: getattr(self, name) for name in sorted(self.__dataclass_fields__)}


@dataclass(frozen=True, slots=True)
class AppliedLimits:
    """The resource bounds in force for the analysis that produced a graph.

    ``None`` means **not recorded**, which is the correct state for a graph not
    produced by a real analysis run. Values are plain numbers: the domain cannot
    import configuration, so services populate this from
    ``sentrygraph.config`` (ADR-0009).
    """

    max_json_input_bytes: int | None = None
    max_package_entries: int | None = None
    max_edge_count: int | None = None
    max_dependency_depth: int | None = None
    max_analysis_seconds: float | None = None

    @classmethod
    def not_recorded(cls) -> AppliedLimits:
        """Explicit constructor for "no limits were recorded"."""
        return cls()

    @property
    def is_recorded(self) -> bool:
        return any(getattr(self, name) is not None for name in self.__dataclass_fields__)

    def to_canonical_data(self) -> dict[str, float | None]:
        return {name: getattr(self, name) for name in sorted(self.__dataclass_fields__)}


@dataclass(frozen=True, slots=True)
class DependencyGraph:
    """The canonical dependency graph. Immutable once constructed.

    Instances and edges are canonically ordered at construction, so insertion
    order cannot affect equality or serialization.
    """

    project: ProjectNode
    instances: tuple[PackageInstance, ...] = ()
    edges: tuple[DependencyEdge, ...] = ()
    metrics: GraphMetrics = field(default_factory=GraphMetrics.not_calculated)
    limits: AppliedLimits = field(default_factory=AppliedLimits.not_recorded)
    schema_version: str = SCHEMA_VERSION
    _instances_by_id: Mapping[str, PackageInstance] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        ordered_instances = tuple(sorted(self.instances, key=lambda item: item.sort_key))
        object.__setattr__(self, "instances", ordered_instances)
        object.__setattr__(self, "edges", tuple(sorted(self.edges, key=lambda item: item.sort_key)))

        index: dict[str, PackageInstance] = {}
        for instance in ordered_instances:
            instance_id = instance.instance_id
            if instance_id in index:
                raise GraphInvariantViolation(
                    "duplicate package instance id in graph",
                    detail={"instance_id": instance_id},
                )
            index[instance_id] = instance
        object.__setattr__(self, "_instances_by_id", MappingProxyType(index))

        self._validate_ecosystem_consistency()
        self._validate_edges(index)

    # -- invariants ---------------------------------------------------------

    def _validate_ecosystem_consistency(self) -> None:
        for instance in self.instances:
            if instance.identity.ecosystem != self.project.ecosystem:
                raise GraphInvariantViolation(
                    "package instance ecosystem does not match the project ecosystem",
                    detail={
                        "instance_id": instance.instance_id,
                        "instance_ecosystem": instance.identity.ecosystem,
                        "project_ecosystem": self.project.ecosystem,
                    },
                )

    def _validate_edges(self, index: Mapping[str, PackageInstance]) -> None:
        root_id = self.project.node_id
        seen_edge_ids: set[str] = set()
        for edge in self.edges:
            if edge.source_id != root_id and edge.source_id not in index:
                raise GraphInvariantViolation(
                    "edge source does not exist in the graph",
                    detail={"edge_id": edge.edge_id, "source_id": edge.source_id},
                )
            if edge.target_id not in index:
                raise GraphInvariantViolation(
                    "edge target does not exist in the graph",
                    detail={"edge_id": edge.edge_id, "target_id": edge.target_id},
                )
            edge_id = edge.edge_id
            if edge_id in seen_edge_ids:
                # Deduplication is the builder's responsibility. Two edges with
                # the same key reaching this point means the builder is wrong,
                # and silently collapsing them here would hide that.
                raise GraphInvariantViolation(
                    "duplicate dependency edge in graph",
                    detail={"edge_id": edge_id, "dedup_key": list(edge.dedup_key)},
                )
            seen_edge_ids.add(edge_id)

    # -- accessors ----------------------------------------------------------

    @property
    def ecosystem(self) -> str:
        """The graph's ecosystem, taken from the project root."""
        return self.project.ecosystem

    @property
    def instances_by_id(self) -> Mapping[str, PackageInstance]:
        """Read-only ``instance_id -> PackageInstance`` view, canonically ordered."""
        return self._instances_by_id

    def instance(self, instance_id: str) -> PackageInstance | None:
        """Return an instance by id, or ``None`` when absent."""
        return self._instances_by_id.get(instance_id)

    def contains_node(self, node_id: str) -> bool:
        """True when ``node_id`` is the project root or a known instance."""
        return node_id == self.project.node_id or node_id in self._instances_by_id

    def identity_index(self) -> Mapping[str, tuple[str, ...]]:
        """Aggregation view: ``identity_key -> (instance_id, ...)``.

        The supported way to ask identity-level questions ("every place
        ``lodash@4.18.1`` is installed") **without** collapsing the graph.
        """
        grouped: dict[str, list[str]] = {}
        for instance in self.instances:
            grouped.setdefault(instance.identity.identity_key, []).append(instance.instance_id)
        return MappingProxyType({key: tuple(value) for key, value in sorted(grouped.items())})

    def direct_instance_ids(self) -> frozenset[str]:
        """Instances with an inbound edge from the project root.

        This is the ratified derivation of ``is_direct``, which is why the flag
        is not stored on the instance (graph-model section 7.1). Note that a
        direct instance may *also* be reachable transitively -- the direct and
        transitive sets overlap.
        """
        root_id = self.project.node_id
        return frozenset(edge.target_id for edge in self.edges if edge.source_id == root_id)

    def edges_from(self, node_id: str) -> tuple[DependencyEdge, ...]:
        """Outgoing edges of a node, in canonical order."""
        return tuple(edge for edge in self.edges if edge.source_id == node_id)

    def edges_to(self, node_id: str) -> tuple[DependencyEdge, ...]:
        """Incoming edges of a node, in canonical order."""
        return tuple(edge for edge in self.edges if edge.target_id == node_id)

    # -- serialization ------------------------------------------------------

    def to_canonical_data(self) -> dict[str, object]:
        """Deterministically ordered plain data.

        Establishes the field ordering Phase 5's serializer will use. Contains
        no timestamps, durations, hostnames, absolute paths or run identifiers:
        a run-specific value here would break byte-determinism by construction
        (ADR-0004).
        """
        return {
            "ecosystem": self.ecosystem,
            "edges": [edge.to_canonical_data() for edge in self.edges],
            "instances": [instance.to_canonical_data() for instance in self.instances],
            "limits": self.limits.to_canonical_data(),
            "metrics": self.metrics.to_canonical_data(),
            "project": self.project.to_canonical_data(),
            "schema_version": self.schema_version,
        }

    @classmethod
    def build(
        cls,
        project: ProjectNode,
        instances: Iterable[PackageInstance] = (),
        edges: Iterable[DependencyEdge] = (),
        *,
        metrics: GraphMetrics | None = None,
        limits: AppliedLimits | None = None,
    ) -> DependencyGraph:
        """Construct from any iterables, applying canonical ordering.

        A convenience over the dataclass constructor, which requires tuples.
        """
        return cls(
            project=project,
            instances=tuple(instances),
            edges=tuple(edges),
            metrics=metrics if metrics is not None else GraphMetrics.not_calculated(),
            limits=limits if limits is not None else AppliedLimits.not_recorded(),
        )

    def __str__(self) -> str:
        return (
            f"DependencyGraph(schema={self.schema_version}, "
            f"instances={len(self.instances)}, edges={len(self.edges)})"
        )
