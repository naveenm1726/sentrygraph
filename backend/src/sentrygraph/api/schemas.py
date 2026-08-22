"""API response shapes.

Pydantic lives only at this boundary. The domain stays framework-free.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from sentrygraph.domain import DependencyGraph, GraphMetrics
from sentrygraph.services.analysis import AnalysisRecord

__all__ = ["AnalysisResponse", "ErrorResponse", "build_analysis_response"]


class ErrorDetail(BaseModel):
    code: str
    message: str
    detail: dict[str, object] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    analysis_id: str | None = None
    status: str = "failed"
    errors: list[ErrorDetail] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class GraphNode(BaseModel):
    id: str
    kind: str
    name: str
    version: str | None = None
    install_path: str | None = None
    depth: int | None = None
    is_direct: bool = False
    is_transitive: bool = False
    dev: bool = False
    optional: bool = False
    peer: bool = False
    deprecated: str | None = None
    license_id: str | None = None
    has_install_script: bool | None = None
    platform_conditional: bool = False


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    declared_name: str
    declared_range: str
    scope: str
    alias_requested_name: str | None = None
    alias_resolved_name: str | None = None


class GraphPayload(BaseModel):
    schema_version: str
    ecosystem: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class ProjectPayload(BaseModel):
    node_id: str
    name: str | None
    version: str | None
    ecosystem: str
    declared_dependency_count: int


class MetricsPayload(BaseModel):
    instance_count: int | None
    identity_count: int | None
    edge_count: int | None
    distinct_package_names: int | None
    duplicate_version_count: int | None
    max_depth: int | None
    cycle_count: int | None
    direct_count: int | None
    transitive_count: int | None
    both_direct_and_transitive_count: int | None


class TimingsPayload(BaseModel):
    parse_ms: float
    resolve_ms: float
    metrics_ms: float
    total_ms: float


class AnalysisResponse(BaseModel):
    analysis_id: str
    status: str
    lockfile_version: int
    project: ProjectPayload
    graph: GraphPayload
    metrics: MetricsPayload
    timings: TimingsPayload
    warnings: list[str] = Field(default_factory=list)
    errors: list[ErrorDetail] = Field(default_factory=list)


def _metrics_payload(metrics: GraphMetrics) -> MetricsPayload:
    return MetricsPayload(
        instance_count=metrics.instance_count,
        identity_count=metrics.identity_count,
        edge_count=metrics.edge_count,
        distinct_package_names=metrics.distinct_package_names,
        duplicate_version_count=metrics.duplicate_version_count,
        max_depth=metrics.max_depth,
        cycle_count=metrics.cycle_count,
        direct_count=metrics.direct_count,
        transitive_count=metrics.transitive_count,
        both_direct_and_transitive_count=metrics.both_direct_and_transitive_count,
    )


def _graph_payload(graph: DependencyGraph) -> GraphPayload:
    root_id = graph.project.node_id
    direct = graph.direct_instance_ids()
    transitive = {edge.target_id for edge in graph.edges if edge.source_id != root_id}

    nodes: list[GraphNode] = [
        GraphNode(
            id=root_id,
            kind="project",
            name=graph.project.name or "(unnamed project)",
            version=graph.project.version,
            depth=0,
        )
    ]
    for item in graph.instances:
        nodes.append(
            GraphNode(
                id=item.instance_id,
                kind="package_instance",
                name=item.identity.name,
                version=item.identity.version,
                install_path=item.install_path,
                depth=item.resolution_context.depth,
                is_direct=item.instance_id in direct,
                is_transitive=item.instance_id in transitive,
                dev=item.scope_flags.dev or item.scope_flags.dev_optional,
                optional=item.scope_flags.optional,
                peer=item.scope_flags.peer,
                deprecated=item.metadata.deprecated,
                license_id=item.metadata.license_id,
                has_install_script=item.metadata.has_install_script,
                platform_conditional=item.metadata.is_platform_conditional,
            )
        )

    edges = [
        GraphEdge(
            id=edge.edge_id,
            source=edge.source_id,
            target=edge.target_id,
            declared_name=edge.declared_name,
            declared_range=edge.declared_range,
            scope=str(edge.scope),
            alias_requested_name=edge.alias.requested_name if edge.alias else None,
            alias_resolved_name=edge.alias.resolved_name if edge.alias else None,
        )
        for edge in graph.edges
    ]

    return GraphPayload(
        schema_version=graph.schema_version,
        ecosystem=graph.ecosystem,
        nodes=nodes,
        edges=edges,
    )


def build_analysis_response(record: AnalysisRecord) -> AnalysisResponse:
    """Project a completed analysis onto the wire format."""
    graph = record.graph
    return AnalysisResponse(
        analysis_id=record.analysis_id,
        status=str(record.status),
        lockfile_version=record.lockfile_version,
        project=ProjectPayload(
            node_id=graph.project.node_id,
            name=graph.project.name,
            version=graph.project.version,
            ecosystem=graph.ecosystem,
            declared_dependency_count=graph.project.declared.total_declared,
        ),
        graph=_graph_payload(graph),
        metrics=_metrics_payload(record.metrics),
        timings=TimingsPayload(
            parse_ms=round(record.timings.parse_ms, 3),
            resolve_ms=round(record.timings.resolve_ms, 3),
            metrics_ms=round(record.timings.metrics_ms, 3),
            total_ms=round(record.timings.total_ms, 3),
        ),
        warnings=list(record.warnings),
    )
