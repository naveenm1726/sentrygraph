"""PackageInstance -- an installed copy of a package, and the graph's node type.

Two instances that share a :class:`~sentrygraph.domain.identity.PackageIdentity`
are still distinct nodes when their installation context differs. In a real
lockfile measured during the initial audit, ``debug@2.6.9`` was installed at four
separate paths; collapsing them would discard which dependent reaches which copy
(ADR-0001).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final

from sentrygraph.domain._validation import (
    normalize_nfc,
    require_no_control_characters,
    require_not_blank,
)
from sentrygraph.domain.errors import DomainValidationError
from sentrygraph.domain.identity import PackageIdentity

__all__ = [
    "MetadataAvailability",
    "PackageInstance",
    "PackageMetadata",
    "ResolutionContext",
    "ScopeFlags",
    "SourceKind",
    "SourceRef",
]

#: Separates the identity key from the install path in ``instance_id``.
_INSTANCE_SEPARATOR: Final = "#"


class SourceKind(StrEnum):
    """Where a package came from (ADR-0008).

    All kinds are representable so an ecosystem adapter can *name* what it found
    when refusing it. **Only** ``REGISTRY`` is supported for analysis in M1; the
    others are detected and rejected by the adapter (ADR-0007), not by this
    layer. The domain represents; the adapter enforces policy.
    """

    REGISTRY = "registry"
    GIT = "git"
    TARBALL = "tarball"
    FILE = "file"
    LINK = "link"


class MetadataAvailability(StrEnum):
    """Whether metadata is known, genuinely absent, or needs enrichment.

    Absent metadata is marked absent. It is never inferred, defaulted or
    invented (MVP section 6.4).
    """

    KNOWN = "known"
    ABSENT_FROM_SOURCE = "absent_from_source"
    REQUIRES_NETWORK_ENRICHMENT = "requires_network_enrichment"


@dataclass(frozen=True, slots=True)
class SourceRef:
    """Structured origin of a package (ADR-0008).

    ``reference`` is **inert metadata** -- typically a lockfile ``resolved``
    value. It is never fetched and never followed. The analysis path makes no
    network requests.
    """

    kind: SourceKind
    reference: str | None = None

    def __post_init__(self) -> None:
        if self.reference is not None:
            require_no_control_characters(self.reference, "source.reference")

    def to_canonical_data(self) -> dict[str, str | None]:
        return {"kind": str(self.kind), "reference": self.reference}


@dataclass(frozen=True, slots=True)
class ScopeFlags:
    """Dependency-scope booleans **as recorded on a lockfile entry**.

    npm omits these when false, so ``False`` faithfully represents "not
    recorded". These are raw recorded facts, not a derived answer.

    Deliberately absent: any ``is_production`` helper. Whether a package is
    genuinely a production dependency is a **reachability question over the
    graph**, not a flag lookup -- reading the flag alone is wrong for
    ``dev_optional`` and for anything reachable through more than one scope
    (``docs/architecture/npm-semantics.md`` section 6).
    """

    dev: bool = False
    optional: bool = False
    dev_optional: bool = False
    peer: bool = False

    def to_canonical_data(self) -> dict[str, bool]:
        return {
            "dev": self.dev,
            "dev_optional": self.dev_optional,
            "optional": self.optional,
            "peer": self.peer,
        }


@dataclass(frozen=True, slots=True)
class PackageMetadata:
    """Inert facts copied from a lockfile entry. Never fetched, never invented.

    ``None`` means the source did not state the value. It does not mean false,
    and it does not mean zero.

    ``has_install_script`` is captured although nothing in M1 acts on it: it is a
    supply-chain signal later milestones will want, and preserving it now costs
    nothing. ``integrity`` is captured verbatim but **not verified** -- verifying
    it would require fetching the tarball.
    """

    license_id: str | None = None
    engines: tuple[tuple[str, str], ...] = ()
    os: tuple[str, ...] = ()
    cpu: tuple[str, ...] = ()
    deprecated: str | None = None
    has_install_script: bool | None = None
    integrity: str | None = None
    is_bundled: bool | None = None

    def __post_init__(self) -> None:
        # Sort so equal metadata always serializes identically, regardless of
        # the order the source happened to list things in.
        object.__setattr__(self, "engines", tuple(sorted(self.engines)))
        object.__setattr__(self, "os", tuple(sorted(self.os)))
        object.__setattr__(self, "cpu", tuple(sorted(self.cpu)))

    @property
    def is_platform_conditional(self) -> bool:
        """True when the source constrained this package to platforms or CPUs.

        Such a package appears in the lockfile but is not installed everywhere,
        so it must never be reported as "installed".
        """
        return bool(self.os or self.cpu)

    def to_canonical_data(self) -> dict[str, object]:
        return {
            "cpu": list(self.cpu),
            "deprecated": self.deprecated,
            "engines": [list(pair) for pair in self.engines],
            "has_install_script": self.has_install_script,
            "integrity": self.integrity,
            "is_bundled": self.is_bundled,
            "license_id": self.license_id,
            "os": list(self.os),
        }


@dataclass(frozen=True, slots=True)
class ResolutionContext:
    """Why this instance is distinct from another instance of the same identity.

    ``peer_resolutions`` distinguishes three states deliberately:
    ``None`` means *not reconstructed* (the M1 limitation), whereas ``()`` means
    *reconstructed and empty*. M1 populates it only when the source states it;
    full peer-set reconstruction is deferred, and the field exists so adding it
    later is not a schema break.

    This layer does not derive ``depth`` or ``parent_path`` from the install
    path. Doing so would bake npm path semantics into the ecosystem-neutral
    core; populating them correctly is the resolver's job in Phase 4.
    """

    depth: int = 0
    parent_path: str | None = None
    is_peer_installed: bool = False
    peer_resolutions: tuple[tuple[str, str], ...] | None = None

    def __post_init__(self) -> None:
        if self.depth < 0:
            raise DomainValidationError(
                "resolution depth must not be negative",
                detail={"field": "depth", "value": self.depth},
            )
        if self.parent_path is not None:
            require_no_control_characters(self.parent_path, "parent_path")
        if self.peer_resolutions is not None:
            object.__setattr__(self, "peer_resolutions", tuple(sorted(self.peer_resolutions)))

    @property
    def peer_resolutions_reconstructed(self) -> bool:
        """False when peer resolutions were never reconstructed (not merely empty)."""
        return self.peer_resolutions is not None

    def to_canonical_data(self) -> dict[str, object]:
        return {
            "depth": self.depth,
            "is_peer_installed": self.is_peer_installed,
            "parent_path": self.parent_path,
            "peer_resolutions": (
                None
                if self.peer_resolutions is None
                else [list(pair) for pair in self.peer_resolutions]
            ),
        }


def _validate_install_path(value: str) -> str:
    """Validate an installation path.

    Rejects anything that would make ``instance_id`` ambiguous or that looks like
    an attempt to escape a directory. Paths use POSIX separators; the root
    project is not a ``PackageInstance``, so an empty path is invalid here.
    """
    require_not_blank(value, "install_path")
    require_no_control_characters(value, "install_path")

    if "\\" in value:
        raise DomainValidationError(
            "install_path must use POSIX separators and must not contain a backslash",
            detail={"field": "install_path"},
        )
    if _INSTANCE_SEPARATOR in value:
        raise DomainValidationError(
            "install_path must not contain '#'",
            detail={"field": "install_path"},
        )
    if value.startswith("/"):
        raise DomainValidationError(
            "install_path must be relative to the project root",
            detail={"field": "install_path"},
        )
    if ".." in value.split("/"):
        raise DomainValidationError(
            "install_path must not contain a path traversal segment",
            detail={"field": "install_path"},
        )
    return value


@dataclass(frozen=True, slots=True)
class PackageInstance:
    """An installed copy of a package. **This is the graph node type.**"""

    identity: PackageIdentity
    install_path: str
    scope_flags: ScopeFlags = field(default_factory=ScopeFlags)
    source: SourceRef = field(default_factory=lambda: SourceRef(kind=SourceKind.REGISTRY))
    resolution_context: ResolutionContext = field(default_factory=ResolutionContext)
    metadata: PackageMetadata = field(default_factory=PackageMetadata)
    metadata_availability: MetadataAvailability = MetadataAvailability.KNOWN

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "install_path", _validate_install_path(normalize_nfc(self.install_path))
        )

    @property
    def instance_id(self) -> str:
        """Deterministic node identifier: ``{identity_key}#{install_path}``.

        Example: ``npm:debug@2.6.9#node_modules/express/node_modules/debug``.

        Readable on purpose -- instance ids appear in API responses, dependency
        paths and error messages, and explainability is easier when the
        identifier is legible. Unambiguous because ``install_path`` excludes
        ``#`` and the identity key is itself unambiguous. Stable across
        processes, machines and hash seeds: it is string construction, not a
        hash.
        """
        return f"{self.identity.identity_key}{_INSTANCE_SEPARATOR}{self.install_path}"

    @property
    def sort_key(self) -> tuple[str, str, str, str]:
        """Canonical ordering key: ecosystem, name, version, install path."""
        return (
            self.identity.ecosystem,
            self.identity.name,
            self.identity.version,
            self.install_path,
        )

    def to_canonical_data(self) -> dict[str, object]:
        """Deterministically ordered plain data. No timestamps, no run ids."""
        return {
            "identity": self.identity.to_canonical_data(),
            "install_path": self.install_path,
            "instance_id": self.instance_id,
            "metadata": self.metadata.to_canonical_data(),
            "metadata_availability": str(self.metadata_availability),
            "resolution_context": self.resolution_context.to_canonical_data(),
            "scope_flags": self.scope_flags.to_canonical_data(),
            "source": self.source.to_canonical_data(),
        }

    def __str__(self) -> str:
        return self.instance_id
