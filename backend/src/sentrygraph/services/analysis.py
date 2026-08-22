"""Analysis orchestration and the in-memory result store (ADR-0005).

Synchronous execution behind an async-shaped contract. No subprocess, no
network, no filesystem access to the analyzed project -- the two decoded JSON
documents are the only input.
"""

from __future__ import annotations

import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from enum import StrEnum

from sentrygraph.config import Settings, get_settings
from sentrygraph.domain import AppliedLimits, DependencyGraph, GraphMetrics
from sentrygraph.ecosystems.npm.lockfile import parse_lockfile
from sentrygraph.ecosystems.npm.manifest import parse_manifest
from sentrygraph.ecosystems.npm.resolver import resolve_project
from sentrygraph.graph.metrics import compute_metrics
from sentrygraph.ingestion.json_input import decode_json_input

__all__ = ["AnalysisRecord", "AnalysisStatus", "AnalysisStore", "analyze", "get_store"]


class AnalysisStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Timings:
    """Measured durations, in milliseconds. Part of the envelope, not the graph."""

    parse_ms: float
    resolve_ms: float
    metrics_ms: float
    total_ms: float


@dataclass(frozen=True, slots=True)
class AnalysisRecord:
    """One completed analysis. The graph itself carries no run-specific values."""

    analysis_id: str
    status: AnalysisStatus
    graph: DependencyGraph
    metrics: GraphMetrics
    timings: Timings
    lockfile_version: int
    warnings: tuple[str, ...] = field(default=())
    created_at: float = 0.0


class AnalysisStore:
    """Bounded in-memory store with TTL eviction. No persistence (ADR-0005)."""

    def __init__(self, max_entries: int, ttl_seconds: float) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._records: OrderedDict[str, AnalysisRecord] = OrderedDict()

    def put(self, record: AnalysisRecord) -> None:
        self._evict_expired()
        self._records[record.analysis_id] = record
        self._records.move_to_end(record.analysis_id)
        while len(self._records) > self._max_entries:
            self._records.popitem(last=False)

    def get(self, analysis_id: str) -> AnalysisRecord | None:
        self._evict_expired()
        return self._records.get(analysis_id)

    def _evict_expired(self) -> None:
        cutoff = time.time() - self._ttl_seconds
        expired = [key for key, value in self._records.items() if value.created_at < cutoff]
        for key in expired:
            del self._records[key]


_STORE: AnalysisStore | None = None


def get_store(settings: Settings | None = None) -> AnalysisStore:
    """Return the process-wide analysis store."""
    global _STORE
    if _STORE is None:
        resolved = settings if settings is not None else get_settings()
        _STORE = AnalysisStore(
            max_entries=resolved.limits.max_retained_analyses,
            ttl_seconds=resolved.limits.analysis_ttl_seconds,
        )
    return _STORE


def analyze(
    manifest_bytes: bytes,
    lockfile_bytes: bytes,
    *,
    settings: Settings | None = None,
) -> AnalysisRecord:
    """Run one full analysis: decode, parse, resolve, build, measure."""
    resolved_settings = settings if settings is not None else get_settings()
    limits = resolved_settings.limits
    started = time.perf_counter()

    manifest_data = decode_json_input(
        manifest_bytes, field="package.json", max_bytes=limits.max_json_input_bytes
    )
    lockfile_data = decode_json_input(
        lockfile_bytes, field="package-lock.json", max_bytes=limits.max_json_input_bytes
    )

    project, scopes = parse_manifest(manifest_data)
    parsed_lock = parse_lockfile(lockfile_data, max_package_entries=limits.max_package_entries)
    parse_done = time.perf_counter()

    resolution = resolve_project(
        project,
        scopes,
        parsed_lock,
        max_dependency_depth=limits.max_dependency_depth,
        max_edge_count=limits.max_edge_count,
    )
    resolve_done = time.perf_counter()

    graph = DependencyGraph.build(
        project,
        resolution.instances,
        resolution.edges,
        limits=AppliedLimits(
            max_json_input_bytes=limits.max_json_input_bytes,
            max_package_entries=limits.max_package_entries,
            max_edge_count=limits.max_edge_count,
            max_dependency_depth=limits.max_dependency_depth,
            max_analysis_seconds=limits.max_analysis_seconds,
        ),
    )
    metrics = compute_metrics(graph)
    finished = time.perf_counter()

    return AnalysisRecord(
        analysis_id=uuid.uuid4().hex,
        status=AnalysisStatus.COMPLETED,
        graph=graph,
        metrics=metrics,
        timings=Timings(
            parse_ms=(parse_done - started) * 1000,
            resolve_ms=(resolve_done - parse_done) * 1000,
            metrics_ms=(finished - resolve_done) * 1000,
            total_ms=(finished - started) * 1000,
        ),
        lockfile_version=parsed_lock.lockfile_version,
        warnings=resolution.warnings,
        created_at=time.time(),
    )
