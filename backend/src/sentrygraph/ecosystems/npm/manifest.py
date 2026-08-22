"""package.json reading and validation. Pure data in, domain values out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from sentrygraph.domain import (
    DeclaredDependencies,
    DomainValidationError,
    InvalidProject,
    MalformedLockfile,
    ProjectNode,
    UnsupportedProject,
)

__all__ = ["ManifestScopes", "parse_manifest"]

#: Range prefixes that denote a project shape M1 refuses (ADR-0007).
_UNSUPPORTED_RANGE_PREFIXES: Final = (
    "file:",
    "link:",
    "workspace:",
    "git+",
    "git:",
    "github:",
    "gitlab:",
    "bitbucket:",
)


@dataclass(frozen=True, slots=True)
class ManifestScopes:
    """The four declared dependency maps, keyed by scope name."""

    dependencies: dict[str, str]
    dev_dependencies: dict[str, str]
    optional_dependencies: dict[str, str]
    peer_dependencies: dict[str, str]


def _require_mapping(value: object, field: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise MalformedLockfile(
            f"{field} must be a JSON object",
            detail={"field": field, "found_type": type(value).__name__},
        )
    return value


def _string_map(raw: object, field: str) -> dict[str, str]:
    """Coerce a declared-dependency map, rejecting anything non-textual."""
    if raw is None:
        return {}
    mapping = _require_mapping(raw, field)
    result: dict[str, str] = {}
    for name, spec in mapping.items():
        if not isinstance(name, str) or not isinstance(spec, str):
            raise MalformedLockfile(
                f"{field} entries must map string to string",
                detail={"field": field},
            )
        result[name] = spec
    return result


def assert_supported_ranges(scopes: ManifestScopes) -> None:
    """Reject git, tarball, file and workspace dependency specifiers (ADR-0007).

    ``npm:`` aliases are supported and deliberately not rejected here.
    """
    for scope_name, mapping in (
        ("dependencies", scopes.dependencies),
        ("devDependencies", scopes.dev_dependencies),
        ("optionalDependencies", scopes.optional_dependencies),
        ("peerDependencies", scopes.peer_dependencies),
    ):
        for name, spec in mapping.items():
            lowered = spec.lower()
            if lowered.startswith(_UNSUPPORTED_RANGE_PREFIXES):
                raise UnsupportedProject(
                    "dependency specifier type is not supported in M1",
                    detail={"scope": scope_name, "package": name, "specifier": spec},
                )
            if lowered.startswith(("http://", "https://")):
                raise UnsupportedProject(
                    "tarball URL dependencies are not supported in M1",
                    detail={"scope": scope_name, "package": name},
                )


def parse_manifest(data: object) -> tuple[ProjectNode, ManifestScopes]:
    """Validate a decoded ``package.json`` and build the project root node."""
    manifest = _require_mapping(data, "package.json")

    if "workspaces" in manifest:
        raise UnsupportedProject(
            "npm workspaces / monorepos are not supported in M1",
            detail={"reason": "workspaces key present in package.json"},
        )

    name = manifest.get("name")
    version = manifest.get("version")
    if name is not None and not isinstance(name, str):
        raise InvalidProject("package.json 'name' must be a string", detail={"field": "name"})
    if version is not None and not isinstance(version, str):
        raise InvalidProject("package.json 'version' must be a string", detail={"field": "version"})

    scopes = ManifestScopes(
        dependencies=_string_map(manifest.get("dependencies"), "dependencies"),
        dev_dependencies=_string_map(manifest.get("devDependencies"), "devDependencies"),
        optional_dependencies=_string_map(
            manifest.get("optionalDependencies"), "optionalDependencies"
        ),
        peer_dependencies=_string_map(manifest.get("peerDependencies"), "peerDependencies"),
    )
    assert_supported_ranges(scopes)

    try:
        declared = DeclaredDependencies(
            dependencies=tuple(scopes.dependencies.items()),
            dev_dependencies=tuple(scopes.dev_dependencies.items()),
            optional_dependencies=tuple(scopes.optional_dependencies.items()),
            peer_dependencies=tuple(scopes.peer_dependencies.items()),
        )
        project = ProjectNode(name=name, version=version, declared=declared)
    except DomainValidationError as exc:
        raise InvalidProject(
            "package.json contains an invalid declaration",
            detail=dict(exc.detail),
        ) from exc

    return project, scopes
