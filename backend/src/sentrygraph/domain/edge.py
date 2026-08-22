"""DependencyEdge -- a resolved dependency relationship between two instances.

Edges connect :class:`~sentrygraph.domain.instance.PackageInstance` nodes (or the
project root to an instance), never identities. This module defines the
*representation* only; resolving dependencies is Phase 4.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final

from sentrygraph.domain._validation import (
    normalize_nfc,
    require_no_control_characters,
    require_not_blank,
    require_valid_package_name,
)

__all__ = [
    "AliasInfo",
    "DependencyEdge",
    "DependencyScope",
    "RelationshipKind",
]

#: Byte separator for the edge-id preimage. Safe because every component is
#: validated to contain no control characters, and NUL is a control character.
_ID_SEPARATOR: Final = b"\x00"

_EDGE_ID_PREFIX: Final = "edge:"


class RelationshipKind(StrEnum):
    """The kind of relationship an edge represents. M1 has exactly one."""

    DEPENDS_ON = "depends_on"


class DependencyScope(StrEnum):
    """The scope under which a dependency was declared.

    ``PEER`` and ``DEV`` are distinct relationships even between the same pair of
    packages: a package may legitimately declare the same dependency in both
    ``peerDependencies`` and ``devDependencies``. That is why scope is part of
    the deduplication key (ADR-0002).
    """

    PROD = "prod"
    DEV = "dev"
    OPTIONAL = "optional"
    PEER = "peer"
    DEV_OPTIONAL = "dev_optional"


@dataclass(frozen=True, slots=True)
class AliasInfo:
    """Present when a dependent requested a package under a different name.

    For ``"aliased-lodash": "npm:lodash@^4.17.21"`` the requested name is
    ``aliased-lodash`` and the resolved name is ``lodash``. The alias belongs
    here, on the edge -- never on the identity. Deriving identity from an alias
    invents a package that does not exist on the registry.
    """

    requested_name: str
    resolved_name: str

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "requested_name",
            require_valid_package_name(normalize_nfc(self.requested_name), "requested_name"),
        )
        object.__setattr__(
            self,
            "resolved_name",
            require_valid_package_name(normalize_nfc(self.resolved_name), "resolved_name"),
        )

    def to_canonical_data(self) -> dict[str, str]:
        return {"requested_name": self.requested_name, "resolved_name": self.resolved_name}


@dataclass(frozen=True, slots=True)
class DependencyEdge:
    """A dependency relationship, with the context needed to keep it distinct.

    ``declared_range`` is the specifier **as written** (for example ``~1.3.8``),
    never the resolved version. An empty range is permitted: npm treats
    ``"dep": ""`` as "any version", so rejecting it would refuse a valid input.
    """

    source_id: str
    target_id: str
    declared_name: str
    declared_range: str
    scope: DependencyScope = DependencyScope.PROD
    relationship: RelationshipKind = RelationshipKind.DEPENDS_ON
    alias: AliasInfo | None = None
    resolution_path: tuple[str, ...] = field(default=())

    def __post_init__(self) -> None:
        require_not_blank(self.source_id, "source_id")
        require_no_control_characters(self.source_id, "source_id")
        require_not_blank(self.target_id, "target_id")
        require_no_control_characters(self.target_id, "target_id")
        object.__setattr__(
            self,
            "declared_name",
            require_valid_package_name(normalize_nfc(self.declared_name), "declared_name"),
        )
        # An empty declared_range is valid npm ("any version"), so only the
        # control-character check applies here.
        require_no_control_characters(self.declared_range, "declared_range")
        for step in self.resolution_path:
            require_no_control_characters(step, "resolution_path")

    @property
    def dedup_key(self) -> tuple[str, str, str, str, str]:
        """The ratified deduplication key (ADR-0002).

        ``(source_id, target_id, scope, declared_name, declared_range)``.

        Every component is load-bearing. Dropping ``scope`` merges peer and dev
        requirements; dropping ``declared_name`` merges two aliases; dropping
        ``declared_range`` merges two different constraints that compatibility
        analysis needs to tell apart.

        Note that ``resolution_path`` and ``alias`` are deliberately **not** in
        the key: they are evidence about a relationship, not what makes two
        relationships different.
        """
        return (
            self.source_id,
            self.target_id,
            str(self.scope),
            self.declared_name,
            self.declared_range,
        )

    @property
    def edge_id(self) -> str:
        """Deterministic identifier derived from :attr:`dedup_key`.

        A readable concatenation would be ambiguous because ``declared_range``
        is arbitrary text, so the key components are joined with NUL bytes --
        which cannot occur in any component, since all are validated to contain
        no control characters -- encoded as UTF-8 and hashed with SHA-256.

        SHA-256 over a fixed byte encoding is stable across processes, machines
        and Python hash seeds. No truncation, so no engineered-collision risk.
        """
        preimage = _ID_SEPARATOR.join(part.encode("utf-8") for part in self.dedup_key)
        return _EDGE_ID_PREFIX + hashlib.sha256(preimage).hexdigest()

    @property
    def sort_key(self) -> tuple[str, str, str, str, str]:
        """Canonical ordering key. Identical to the deduplication key."""
        return self.dedup_key

    @property
    def is_aliased(self) -> bool:
        return self.alias is not None

    def to_canonical_data(self) -> dict[str, object]:
        """Deterministically ordered plain data. No timestamps, no run ids."""
        return {
            "alias": None if self.alias is None else self.alias.to_canonical_data(),
            "declared_name": self.declared_name,
            "declared_range": self.declared_range,
            "edge_id": self.edge_id,
            "relationship": str(self.relationship),
            "resolution_path": list(self.resolution_path),
            "scope": str(self.scope),
            "source_id": self.source_id,
            "target_id": self.target_id,
        }

    def __str__(self) -> str:
        return f"{self.source_id} -[{self.scope}:{self.declared_name}]-> {self.target_id}"
