"""package-lock.json parsing for lockfileVersion 2 and 3 (ADR-0003).

Only the ``packages`` map is read. For v2 the legacy ``dependencies`` mirror is
ignored entirely: the two representations can disagree, and reading one source
removes that whole class of bug.

This module parses. It does **not** resolve: an entry's ``dependencies`` field
holds declared ranges, not links. Resolution is ``resolver.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from sentrygraph.domain import (
    MalformedLockfile,
    SourceKind,
    UnsupportedLockfileVersion,
    UnsupportedProject,
)

__all__ = ["SUPPORTED_LOCKFILE_VERSIONS", "LockEntry", "ParsedLockfile", "parse_lockfile"]

SUPPORTED_LOCKFILE_VERSIONS: Final = (2, 3)

_GIT_PREFIXES: Final = ("git+", "git:", "github:", "gitlab:", "bitbucket:")


@dataclass(frozen=True, slots=True)
class LockEntry:
    """One ``packages`` entry, normalized but not resolved."""

    install_path: str
    name: str
    version: str
    resolved: str | None
    integrity: str | None
    source_kind: SourceKind
    dependencies: dict[str, str] = field(default_factory=dict)
    optional_dependencies: dict[str, str] = field(default_factory=dict)
    peer_dependencies: dict[str, str] = field(default_factory=dict)
    is_alias: bool = False
    dev: bool = False
    optional: bool = False
    dev_optional: bool = False
    peer: bool = False
    license_id: str | None = None
    deprecated: str | None = None
    has_install_script: bool | None = None
    engines: tuple[tuple[str, str], ...] = ()
    os: tuple[str, ...] = ()
    cpu: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ParsedLockfile:
    lockfile_version: int
    root: dict[str, object]
    entries: dict[str, LockEntry]


def _require_mapping(value: object, field_name: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise MalformedLockfile(
            f"{field_name} must be a JSON object",
            detail={"field": field_name, "found_type": type(value).__name__},
        )
    return value


def _string_map(raw: object, field_name: str) -> dict[str, str]:
    if raw is None:
        return {}
    mapping = _require_mapping(raw, field_name)
    for name, spec in mapping.items():
        if not isinstance(name, str) or not isinstance(spec, str):
            raise MalformedLockfile(
                f"{field_name} entries must map string to string",
                detail={"field": field_name},
            )
    return dict(mapping)  # type: ignore[arg-type]


def _string_tuple(raw: object, field_name: str) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise MalformedLockfile(
            f"{field_name} must be a list of strings", detail={"field": field_name}
        )
    return tuple(raw)


def _path_basename(install_path: str) -> str:
    """Package name implied by an install path, honouring scoped names."""
    marker = "node_modules/"
    index = install_path.rfind(marker)
    tail = install_path[index + len(marker) :] if index >= 0 else install_path
    return tail


def _classify_source(install_path: str, entry: dict[str, object]) -> SourceKind:
    """Determine where a package came from, failing closed on anything odd."""
    if entry.get("link") is True:
        raise UnsupportedProject(
            "workspace link entries are not supported in M1",
            detail={"install_path": install_path},
        )
    resolved = entry.get("resolved")
    if resolved is None:
        if entry.get("inBundle") is True:
            raise UnsupportedProject(
                "bundled dependencies are not supported in M1",
                detail={"install_path": install_path},
            )
        raise UnsupportedProject(
            "package entry has no resolved source",
            detail={"install_path": install_path},
        )
    if not isinstance(resolved, str):
        raise MalformedLockfile(
            "'resolved' must be a string", detail={"install_path": install_path}
        )
    lowered = resolved.lower()
    if lowered.startswith(_GIT_PREFIXES):
        raise UnsupportedProject(
            "git dependencies are not supported in M1",
            detail={"install_path": install_path},
        )
    if lowered.startswith("file:"):
        raise UnsupportedProject(
            "file: dependencies are not supported in M1",
            detail={"install_path": install_path},
        )
    if not lowered.startswith(("http://", "https://")):
        raise UnsupportedProject(
            "only registry dependencies are supported in M1",
            detail={"install_path": install_path},
        )
    if entry.get("integrity") is None:
        raise UnsupportedProject(
            "registry entry has no integrity hash; treated as an unsupported source",
            detail={"install_path": install_path},
        )
    return SourceKind.REGISTRY


def parse_lockfile(data: object, *, max_package_entries: int) -> ParsedLockfile:
    """Validate and normalize a decoded ``package-lock.json``."""
    lock = _require_mapping(data, "package-lock.json")

    raw_version = lock.get("lockfileVersion")
    if not isinstance(raw_version, int) or isinstance(raw_version, bool):
        raise UnsupportedLockfileVersion(
            "lockfileVersion is missing or not an integer",
            detail={"supported": list(SUPPORTED_LOCKFILE_VERSIONS)},
        )
    if raw_version not in SUPPORTED_LOCKFILE_VERSIONS:
        raise UnsupportedLockfileVersion(
            f"lockfileVersion {raw_version} is not supported in M1",
            detail={"found": raw_version, "supported": list(SUPPORTED_LOCKFILE_VERSIONS)},
        )

    packages = lock.get("packages")
    if packages is None:
        raise MalformedLockfile(
            "lockfile has no 'packages' map",
            detail={"lockfile_version": raw_version},
        )
    packages = _require_mapping(packages, "packages")

    root_entry = packages.get("")
    if root_entry is None:
        raise MalformedLockfile("lockfile has no root ('') package entry")
    root = _require_mapping(root_entry, "packages['']")
    if "workspaces" in root:
        raise UnsupportedProject(
            "npm workspaces / monorepos are not supported in M1",
            detail={"reason": "workspaces key present in lockfile root"},
        )

    if len(packages) > max_package_entries:
        from sentrygraph.domain import ResourceLimitExceeded

        raise ResourceLimitExceeded(
            "lockfile contains more package entries than the configured limit",
            detail={"entries": len(packages), "limit": max_package_entries},
        )

    entries: dict[str, LockEntry] = {}
    for install_path, raw_entry in packages.items():
        if install_path == "":
            continue
        if not isinstance(install_path, str):
            raise MalformedLockfile("package keys must be strings")
        entry = _require_mapping(raw_entry, f"packages[{install_path!r}]")

        if not install_path.startswith("node_modules/") and "/node_modules/" not in install_path:
            raise UnsupportedProject(
                "package entry outside node_modules is not supported in M1",
                detail={"install_path": install_path},
            )

        source_kind = _classify_source(install_path, entry)

        version = entry.get("version")
        if not isinstance(version, str):
            raise MalformedLockfile(
                "package entry has no string 'version'",
                detail={"install_path": install_path},
            )

        basename = _path_basename(install_path)
        declared_name = entry.get("name")
        if declared_name is not None and not isinstance(declared_name, str):
            raise MalformedLockfile(
                "package entry 'name' must be a string",
                detail={"install_path": install_path},
            )
        # In v3 an alias shows up as a 'name' that differs from the path basename.
        real_name = declared_name if isinstance(declared_name, str) else basename
        is_alias = real_name != basename

        resolved_raw = entry.get("resolved")
        integrity = entry.get("integrity")
        license_id = entry.get("license")
        deprecated = entry.get("deprecated")
        engines_raw = entry.get("engines")
        engines: tuple[tuple[str, str], ...] = ()
        if isinstance(engines_raw, dict):
            engines = tuple(
                (str(key), str(value))
                for key, value in engines_raw.items()
                if isinstance(key, str)
            )

        entries[install_path] = LockEntry(
            install_path=install_path,
            name=real_name,
            version=version,
            resolved=resolved_raw if isinstance(resolved_raw, str) else None,
            integrity=integrity if isinstance(integrity, str) else None,
            source_kind=source_kind,
            dependencies=_string_map(entry.get("dependencies"), "dependencies"),
            optional_dependencies=_string_map(
                entry.get("optionalDependencies"), "optionalDependencies"
            ),
            peer_dependencies=_string_map(entry.get("peerDependencies"), "peerDependencies"),
            is_alias=is_alias,
            dev=entry.get("dev") is True,
            optional=entry.get("optional") is True,
            dev_optional=entry.get("devOptional") is True,
            peer=entry.get("peer") is True,
            license_id=license_id if isinstance(license_id, str) else None,
            deprecated=deprecated if isinstance(deprecated, str) else None,
            has_install_script=True if entry.get("hasInstallScript") is True else None,
            engines=engines,
            os=_string_tuple(entry.get("os"), "os"),
            cpu=_string_tuple(entry.get("cpu"), "cpu"),
        )

    return ParsedLockfile(lockfile_version=raw_version, root=root, entries=entries)
