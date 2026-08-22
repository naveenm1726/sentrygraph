"""Pure domain model -- the canonical dependency graph core.

Standard library only. No framework, no I/O, no network, no filesystem, no
ecosystem-specific parsing. Enforced by
``backend/tests/foundation/test_import_boundaries.py`` and
``test_security_invariants.py``.

The model has two levels (ADR-0001):

* :class:`PackageIdentity` -- what a package *is*. An aggregation key.
* :class:`PackageInstance` -- an installed copy in a specific context.
  **Graph nodes are instances.**

Two instances sharing an identity are never collapsed. Contracts are specified
in ``docs/architecture/graph-model.md``; this package implements them.

This layer contains no vulnerability, risk, remediation or UI concepts, and must
never gain any -- later milestones attach enrichment via overlays keyed by
``instance_id``.
"""

from __future__ import annotations

from sentrygraph.domain.edge import (
    AliasInfo,
    DependencyEdge,
    DependencyScope,
    RelationshipKind,
)
from sentrygraph.domain.errors import (
    AnalysisTimeout,
    DomainValidationError,
    ErrorCode,
    GraphInvariantViolation,
    InternalFailure,
    InvalidProject,
    MalformedLockfile,
    MissingLockfile,
    MissingManifest,
    ResolutionAmbiguity,
    ResourceLimitExceeded,
    SentryGraphError,
    UnavailableMetadata,
    UnresolvedDependency,
    UnsupportedLockfileVersion,
    UnsupportedProject,
)
from sentrygraph.domain.graph import (
    SCHEMA_VERSION,
    AppliedLimits,
    DependencyGraph,
    GraphMetrics,
)
from sentrygraph.domain.identity import ECOSYSTEM_NPM, PackageIdentity
from sentrygraph.domain.instance import (
    MetadataAvailability,
    PackageInstance,
    PackageMetadata,
    ResolutionContext,
    ScopeFlags,
    SourceKind,
    SourceRef,
)
from sentrygraph.domain.project import (
    PROJECT_ROOT_ID,
    DeclaredDependencies,
    NodeKind,
    ProjectNode,
)

__all__ = [
    "ECOSYSTEM_NPM",
    "PROJECT_ROOT_ID",
    "SCHEMA_VERSION",
    "AliasInfo",
    "AnalysisTimeout",
    "AppliedLimits",
    "DeclaredDependencies",
    "DependencyEdge",
    "DependencyGraph",
    "DependencyScope",
    "DomainValidationError",
    "ErrorCode",
    "GraphInvariantViolation",
    "GraphMetrics",
    "InternalFailure",
    "InvalidProject",
    "MalformedLockfile",
    "MetadataAvailability",
    "MissingLockfile",
    "MissingManifest",
    "NodeKind",
    "PackageIdentity",
    "PackageInstance",
    "PackageMetadata",
    "ProjectNode",
    "RelationshipKind",
    "ResolutionAmbiguity",
    "ResolutionContext",
    "ResourceLimitExceeded",
    "ScopeFlags",
    "SentryGraphError",
    "SourceKind",
    "SourceRef",
    "UnavailableMetadata",
    "UnresolvedDependency",
    "UnsupportedLockfileVersion",
    "UnsupportedProject",
]
