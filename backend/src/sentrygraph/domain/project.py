"""ProjectNode -- the analyzed project, represented explicitly as the graph root.

MVP section 5 requires the project to be a real node so dependency paths can be
traced from the project to a package.

This type is deliberately narrow. It carries no HTTP or request fields, no
timestamps, and no analysis-lifecycle state: ``analysis_status`` and
``created_at`` are run-specific and live in the analysis envelope that wraps the
graph, never inside the canonical structure (ADR-0004, ADR-0013 section 6).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final

from sentrygraph.domain._validation import (
    normalize_nfc,
    require_no_control_characters,
    require_not_blank,
    require_valid_package_name,
)
from sentrygraph.domain.identity import ECOSYSTEM_NPM

__all__ = ["PROJECT_ROOT_ID", "DeclaredDependencies", "NodeKind", "ProjectNode"]

#: The root node identifier. Constant for M1, which analyzes one project at a
#: time. It cannot collide with an instance id, which always contains '#'.
PROJECT_ROOT_ID: Final = "project:root"


class NodeKind(StrEnum):
    """Discriminates the two node types a graph contains."""

    PROJECT = "project"
    PACKAGE_INSTANCE = "package_instance"


def _normalize_pairs(pairs: tuple[tuple[str, str], ...], field_name: str) -> tuple[
    tuple[str, str], ...
]:
    """Validate and canonically sort declared ``name -> range`` pairs."""
    for name, declared_range in pairs:
        require_valid_package_name(name, f"{field_name}.name")
        # An empty range is valid npm ("any version"); only reject unsafe text.
        require_no_control_characters(declared_range, f"{field_name}.range")
    return tuple(sorted(pairs))


@dataclass(frozen=True, slots=True)
class DeclaredDependencies:
    """The root manifest's dependency maps, recorded verbatim.

    These are *declarations*, not resolutions: the values are version ranges as
    written. Turning them into edges is the resolver's job in Phase 4.
    """

    dependencies: tuple[tuple[str, str], ...] = ()
    dev_dependencies: tuple[tuple[str, str], ...] = ()
    optional_dependencies: tuple[tuple[str, str], ...] = ()
    peer_dependencies: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        for attribute in (
            "dependencies",
            "dev_dependencies",
            "optional_dependencies",
            "peer_dependencies",
        ):
            value: tuple[tuple[str, str], ...] = getattr(self, attribute)
            object.__setattr__(self, attribute, _normalize_pairs(value, attribute))

    @property
    def total_declared(self) -> int:
        """Count of declared entries across all scopes.

        Scopes may legitimately overlap (a package can appear in both
        ``peerDependencies`` and ``devDependencies``), so this is a count of
        declarations, not of distinct packages.
        """
        return (
            len(self.dependencies)
            + len(self.dev_dependencies)
            + len(self.optional_dependencies)
            + len(self.peer_dependencies)
        )

    def to_canonical_data(self) -> dict[str, object]:
        return {
            "dependencies": [list(pair) for pair in self.dependencies],
            "dev_dependencies": [list(pair) for pair in self.dev_dependencies],
            "optional_dependencies": [list(pair) for pair in self.optional_dependencies],
            "peer_dependencies": [list(pair) for pair in self.peer_dependencies],
        }


@dataclass(frozen=True, slots=True)
class ProjectNode:
    """The analyzed project, as the explicit root of the dependency graph."""

    name: str | None = None
    version: str | None = None
    ecosystem: str = ECOSYSTEM_NPM
    declared: DeclaredDependencies = field(default_factory=DeclaredDependencies)

    def __post_init__(self) -> None:
        require_not_blank(self.ecosystem, "ecosystem")
        require_no_control_characters(self.ecosystem, "ecosystem")
        # The root is not a published registry package, so its name is checked
        # only for safety, not for registry name structure. Private roots
        # legitimately carry names that would be invalid on the registry, and
        # rejecting those would refuse a project we can analyze perfectly well.
        if self.name is not None:
            object.__setattr__(self, "name", normalize_nfc(self.name))
            require_not_blank(self.name, "project.name")
            require_no_control_characters(self.name, "project.name")
        if self.version is not None:
            object.__setattr__(self, "version", normalize_nfc(self.version))
            require_not_blank(self.version, "project.version")
            require_no_control_characters(self.version, "project.version")

    @property
    def node_id(self) -> str:
        """Stable root identifier. Always ``project:root`` in M1."""
        return PROJECT_ROOT_ID

    @property
    def kind(self) -> NodeKind:
        return NodeKind.PROJECT

    def to_canonical_data(self) -> dict[str, object]:
        """Deterministically ordered plain data. No timestamps, no run ids."""
        return {
            "declared": self.declared.to_canonical_data(),
            "ecosystem": self.ecosystem,
            "kind": str(self.kind),
            "name": self.name,
            "node_id": self.node_id,
            "version": self.version,
        }

    def __str__(self) -> str:
        label = self.name or "<unnamed project>"
        return f"{self.node_id} ({label})"
