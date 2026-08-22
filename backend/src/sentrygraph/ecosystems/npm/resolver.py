"""npm dependency resolution via the node_modules scope walk.

**Never assume hoisting.** An entry's ``dependencies`` field holds declared
ranges, not links. To resolve ``A -> name`` you start at A's install path and
walk outward: try ``<path>/node_modules/<name>``; if absent, strip the innermost
``node_modules/<pkg>`` segment and try again, up to the root.

The initial audit measured the cost of getting this wrong: on a real
five-dependency lockfile, assuming everything is hoisted pointed 8 of 164 edges
(4.9%) at the wrong *version* of a real package -- with no crash and no warning.

Resolution is **total**: every declared dependency either resolves to exactly
one entry or produces a typed failure. Optional and peer dependencies are the
one legitimate exception -- npm genuinely omits them (a platform-specific
optional package, an unmet optional peer) -- so those become warnings rather
than errors, and are recorded rather than silently dropped.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sentrygraph.domain import (
    AliasInfo,
    DependencyEdge,
    DependencyScope,
    DomainValidationError,
    MalformedLockfile,
    PackageIdentity,
    PackageInstance,
    PackageMetadata,
    ProjectNode,
    ResolutionContext,
    ResourceLimitExceeded,
    ScopeFlags,
    SourceRef,
    UnresolvedDependency,
)
from sentrygraph.ecosystems.npm.lockfile import LockEntry, ParsedLockfile
from sentrygraph.ecosystems.npm.manifest import ManifestScopes

__all__ = ["ResolutionResult", "resolve_project", "resolve_scope_walk"]

_NODE_MODULES = "node_modules"


@dataclass(frozen=True, slots=True)
class ResolutionResult:
    instances: tuple[PackageInstance, ...]
    edges: tuple[DependencyEdge, ...]
    warnings: tuple[str, ...] = field(default=())


def resolve_scope_walk(
    from_path: str, name: str, entries: dict[str, LockEntry], *, max_steps: int
) -> tuple[str | None, list[str]]:
    """Resolve ``name`` as seen from ``from_path``. Returns (path, walked scopes).

    ``from_path`` is ``""`` for the project root. The returned list is the
    sequence of directories examined, retained as explainability evidence.
    """
    parts = [segment for segment in from_path.split("/") if segment] if from_path else []
    examined: list[str] = []

    for _ in range(max_steps + 1):
        scope = "/".join([*parts, _NODE_MODULES]) if parts else _NODE_MODULES
        candidate = f"{scope}/{name}"
        examined.append(scope)
        if candidate in entries:
            return candidate, examined
        if _NODE_MODULES not in parts:
            return None, examined
        parts = parts[: len(parts) - 1 - parts[::-1].index(_NODE_MODULES)]

    raise ResourceLimitExceeded(
        "dependency scope walk exceeded the configured depth limit",
        detail={"from_path": from_path, "package": name, "limit": max_steps},
    )


def _depth_of(install_path: str) -> int:
    return install_path.split("/").count(_NODE_MODULES)


def _parent_path_of(install_path: str) -> str | None:
    parts = install_path.split("/")
    if _NODE_MODULES not in parts:
        return None
    index = len(parts) - 1 - parts[::-1].index(_NODE_MODULES)
    parent = "/".join(parts[:index])
    return parent or None


def _build_instance(entry: LockEntry) -> PackageInstance:
    try:
        identity = PackageIdentity.npm(entry.name, entry.version)
        return PackageInstance(
            identity=identity,
            install_path=entry.install_path,
            scope_flags=ScopeFlags(
                dev=entry.dev,
                optional=entry.optional,
                dev_optional=entry.dev_optional,
                peer=entry.peer,
            ),
            source=SourceRef(kind=entry.source_kind, reference=entry.resolved),
            resolution_context=ResolutionContext(
                depth=_depth_of(entry.install_path),
                parent_path=_parent_path_of(entry.install_path),
                is_peer_installed=entry.peer,
            ),
            metadata=PackageMetadata(
                license_id=entry.license_id,
                engines=entry.engines,
                os=entry.os,
                cpu=entry.cpu,
                deprecated=entry.deprecated,
                has_install_script=entry.has_install_script,
                integrity=entry.integrity,
            ),
        )
    except DomainValidationError as exc:
        raise MalformedLockfile(
            "lockfile entry produced an invalid package identity",
            detail={"install_path": entry.install_path, **dict(exc.detail)},
        ) from exc


def resolve_project(
    project: ProjectNode,
    manifest_scopes: ManifestScopes,
    lockfile: ParsedLockfile,
    *,
    max_dependency_depth: int,
    max_edge_count: int,
) -> ResolutionResult:
    """Build package instances and resolved dependency edges."""
    entries = lockfile.entries
    instances = [_build_instance(entry) for entry in entries.values()]
    instance_id_by_path = {item.install_path: item.instance_id for item in instances}

    edges: list[DependencyEdge] = []
    seen_keys: set[tuple[str, str, str, str, str]] = set()
    warnings: list[str] = []

    def add_edge(
        source_id: str,
        from_path: str,
        declared_name: str,
        declared_range: str,
        scope: DependencyScope,
        tolerate_missing: bool,
    ) -> None:
        target_path, examined = resolve_scope_walk(
            from_path, declared_name, entries, max_steps=max_dependency_depth
        )
        if target_path is None:
            if tolerate_missing:
                warnings.append(
                    f"{scope} dependency '{declared_name}' declared by "
                    f"'{from_path or 'the project root'}' is not installed in this lockfile"
                )
                return
            raise UnresolvedDependency(
                "declared dependency could not be resolved in the lockfile",
                detail={
                    "declared_by": from_path or "project root",
                    "package": declared_name,
                    "range": declared_range,
                    "scope": str(scope),
                },
            )

        target_entry = entries[target_path]
        alias = (
            AliasInfo(requested_name=declared_name, resolved_name=target_entry.name)
            if target_entry.name != declared_name
            else None
        )
        try:
            edge = DependencyEdge(
                source_id=source_id,
                target_id=instance_id_by_path[target_path],
                declared_name=declared_name,
                declared_range=declared_range,
                scope=scope,
                alias=alias,
                resolution_path=(*examined, target_path),
            )
        except DomainValidationError as exc:
            raise MalformedLockfile(
                "lockfile produced an invalid dependency edge",
                detail={"declared_by": from_path or "project root", **dict(exc.detail)},
            ) from exc

        if edge.dedup_key in seen_keys:
            return
        seen_keys.add(edge.dedup_key)
        if len(edges) >= max_edge_count:
            raise ResourceLimitExceeded(
                "dependency graph exceeded the configured edge limit",
                detail={"limit": max_edge_count},
            )
        edges.append(edge)

    # Root declarations, from the manifest (the authoritative declaration site).
    for scope, mapping, tolerate in (
        (DependencyScope.PROD, manifest_scopes.dependencies, False),
        (DependencyScope.DEV, manifest_scopes.dev_dependencies, False),
        (DependencyScope.OPTIONAL, manifest_scopes.optional_dependencies, True),
        (DependencyScope.PEER, manifest_scopes.peer_dependencies, True),
    ):
        for declared_name, declared_range in mapping.items():
            add_edge(project.node_id, "", declared_name, declared_range, scope, tolerate)

    # Every installed package's own declarations.
    for entry in entries.values():
        source_id = instance_id_by_path[entry.install_path]
        for scope, mapping, tolerate in (
            (DependencyScope.PROD, entry.dependencies, False),
            (DependencyScope.OPTIONAL, entry.optional_dependencies, True),
            (DependencyScope.PEER, entry.peer_dependencies, True),
        ):
            for declared_name, declared_range in mapping.items():
                add_edge(
                    source_id,
                    entry.install_path,
                    declared_name,
                    declared_range,
                    scope,
                    tolerate,
                )

    return ResolutionResult(
        instances=tuple(instances), edges=tuple(edges), warnings=tuple(warnings)
    )
