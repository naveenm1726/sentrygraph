"""Typed error taxonomy for SENTRYGRAPH (PRD section 18).

Every error carries a **stable machine-readable code** so later layers can map
it to an API response without string matching. Codes are part of the public
contract: renaming one is a breaking change.

Two rules govern error content:

1. **Fail closed.** An error is raised instead of returning a partial result.
   A caller must never be able to mistake a failure for a complete analysis.
2. **Never leak.** Public messages must not contain filesystem paths, file
   contents, credentials or internal stack details (PRD section 17.6, section 19).
   ``detail`` accepts only primitive scalars and flat sequences of them, so a
   ``Path``, an open file, an exception or a raw lockfile fragment cannot be
   attached even by accident.

This module contains no I/O, no formatting for HTTP, and no framework types.
FastAPI error handlers are built in Phase 8.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import StrEnum
from types import MappingProxyType
from typing import ClassVar, Final

__all__ = [
    "AnalysisTimeout",
    "DetailValue",
    "DomainValidationError",
    "ErrorCode",
    "GraphInvariantViolation",
    "InternalFailure",
    "InvalidProject",
    "MalformedLockfile",
    "MissingLockfile",
    "MissingManifest",
    "ResolutionAmbiguity",
    "ResourceLimitExceeded",
    "SentryGraphError",
    "UnavailableMetadata",
    "UnresolvedDependency",
    "UnsupportedLockfileVersion",
    "UnsupportedProject",
]


class ErrorCode(StrEnum):
    """Stable, machine-readable error codes.

    These strings appear in API responses and in logs. Treat them as a public
    contract.
    """

    INVALID_PROJECT = "invalid_project"
    MISSING_MANIFEST = "missing_manifest"
    MISSING_LOCKFILE = "missing_lockfile"
    UNSUPPORTED_LOCKFILE_VERSION = "unsupported_lockfile_version"
    UNSUPPORTED_PROJECT = "unsupported_project"
    MALFORMED_LOCKFILE = "malformed_lockfile"
    RESOLUTION_AMBIGUITY = "resolution_ambiguity"
    UNRESOLVED_DEPENDENCY = "unresolved_dependency"
    UNAVAILABLE_METADATA = "unavailable_metadata"
    ANALYSIS_TIMEOUT = "analysis_timeout"
    RESOURCE_LIMIT_EXCEEDED = "resource_limit_exceeded"
    INTERNAL_FAILURE = "internal_failure"
    GRAPH_INVARIANT_VIOLATION = "graph_invariant_violation"
    INVALID_DOMAIN_OBJECT = "invalid_domain_object"


#: Scalars permitted inside :attr:`SentryGraphError.detail`.
DetailScalar = str | int | float | bool | None

#: A detail value: a scalar, or a flat sequence of scalars.
DetailValue = DetailScalar | Sequence[DetailScalar]

_SCALAR_TYPES: Final[tuple[type, ...]] = (str, int, float, bool, type(None))


def _validate_detail(detail: Mapping[str, DetailValue]) -> dict[str, DetailValue]:
    """Reject anything that could smuggle sensitive or unserializable data.

    Only primitive scalars and flat sequences of scalars are allowed. This is a
    deliberate barrier: a ``Path`` would leak a host filesystem path, and an
    arbitrary object would leak whatever its ``repr`` exposes.
    """
    validated: dict[str, DetailValue] = {}
    for key, value in detail.items():
        if not isinstance(key, str):
            raise TypeError(f"error detail keys must be str, got {type(key).__name__}")
        if isinstance(value, _SCALAR_TYPES):
            validated[key] = value
            continue
        if isinstance(value, (list, tuple)):
            for item in value:
                if not isinstance(item, _SCALAR_TYPES):
                    raise TypeError(
                        f"error detail {key!r} may only contain primitive scalars, "
                        f"found {type(item).__name__}"
                    )
            validated[key] = tuple(value)
            continue
        raise TypeError(
            f"error detail {key!r} must be a primitive scalar or a flat sequence of "
            f"scalars, got {type(value).__name__}"
        )
    return validated


class SentryGraphError(Exception):
    """Base class for every SENTRYGRAPH error.

    Concrete subclasses must define a class-level :attr:`code`.
    """

    code: ClassVar[ErrorCode]

    def __init__(self, message: str, *, detail: Mapping[str, DetailValue] | None = None) -> None:
        super().__init__(message)
        self._message = message
        self._detail: Mapping[str, DetailValue] = MappingProxyType(
            _validate_detail(detail) if detail is not None else {}
        )

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if "code" not in cls.__dict__ and not hasattr(cls, "code"):
            raise TypeError(f"{cls.__name__} must define a class-level 'code'")

    @property
    def message(self) -> str:
        """Human-readable description, safe to show a caller."""
        return self._message

    @property
    def detail(self) -> Mapping[str, DetailValue]:
        """Read-only structured context. Never contains paths or secrets."""
        return self._detail

    def to_dict(self) -> dict[str, object]:
        """Return a plain, API-mappable representation.

        Phase 8 maps this onto an HTTP response body; the domain layer takes no
        opinion on status codes.
        """
        return {
            "code": str(self.code),
            "message": self._message,
            "detail": dict(self._detail),
        }

    def __str__(self) -> str:
        return f"[{self.code}] {self._message}"

    def __repr__(self) -> str:
        return f"{type(self).__name__}(code={str(self.code)!r}, message={self._message!r})"


# ---------------------------------------------------------------------------
# Input-facing errors (PRD section 18)
# ---------------------------------------------------------------------------


class InvalidProject(SentryGraphError):
    """The supplied project is not a valid analyzable project."""

    code: ClassVar[ErrorCode] = ErrorCode.INVALID_PROJECT


class MissingManifest(SentryGraphError):
    """No ``package.json`` was supplied."""

    code: ClassVar[ErrorCode] = ErrorCode.MISSING_MANIFEST


class MissingLockfile(SentryGraphError):
    """No ``package-lock.json`` was supplied.

    Resolved versions cannot be reconstructed from a manifest alone without
    contacting the registry, which the analysis path must never do.
    """

    code: ClassVar[ErrorCode] = ErrorCode.MISSING_LOCKFILE


class UnsupportedLockfileVersion(SentryGraphError):
    """The lockfile format version is not supported (ADR-0003).

    M1 supports lockfileVersion 3 and 2. Version 1 is explicitly unsupported.
    """

    code: ClassVar[ErrorCode] = ErrorCode.UNSUPPORTED_LOCKFILE_VERSION


class UnsupportedProject(SentryGraphError):
    """The project uses a shape M1 refuses to analyze (ADR-0007).

    Workspaces/monorepos and git, tarball or ``file:`` dependencies are detected
    and rejected rather than handled best-effort. A confidently wrong graph is
    worse than a refused one.
    """

    code: ClassVar[ErrorCode] = ErrorCode.UNSUPPORTED_PROJECT


class MalformedLockfile(SentryGraphError):
    """The lockfile is structurally invalid or internally inconsistent."""

    code: ClassVar[ErrorCode] = ErrorCode.MALFORMED_LOCKFILE


class ResolutionAmbiguity(SentryGraphError):
    """A declared dependency resolved to more than one candidate.

    Resolution must be total: exactly one result, or a typed failure.
    """

    code: ClassVar[ErrorCode] = ErrorCode.RESOLUTION_AMBIGUITY


class UnresolvedDependency(SentryGraphError):
    """A declared dependency resolved to no candidate.

    Silently dropping an unresolvable dependency is forbidden.
    """

    code: ClassVar[ErrorCode] = ErrorCode.UNRESOLVED_DEPENDENCY


class UnavailableMetadata(SentryGraphError):
    """Requested metadata is not obtainable from the supported inputs.

    Raised only when a caller demands metadata the lockfile cannot supply.
    Normal absence is represented by ``MetadataAvailability``, not an error --
    absent metadata is marked absent, never invented (MVP section 6.4).
    """

    code: ClassVar[ErrorCode] = ErrorCode.UNAVAILABLE_METADATA


class AnalysisTimeout(SentryGraphError):
    """The analysis exceeded its wall-clock budget."""

    code: ClassVar[ErrorCode] = ErrorCode.ANALYSIS_TIMEOUT


class ResourceLimitExceeded(SentryGraphError):
    """A configured resource bound was exceeded (ADR-0009).

    Every bounded loop, allocation and recursion draws its bound from
    configuration and raises this when the bound is breached. A breached limit
    never yields a partial graph presented as complete.
    """

    code: ClassVar[ErrorCode] = ErrorCode.RESOURCE_LIMIT_EXCEEDED


class InternalFailure(SentryGraphError):
    """An unexpected internal error. Never used to mask an input problem."""

    code: ClassVar[ErrorCode] = ErrorCode.INTERNAL_FAILURE


# ---------------------------------------------------------------------------
# Internal-consistency errors
# ---------------------------------------------------------------------------


class GraphInvariantViolation(InternalFailure):
    """A canonical graph invariant was violated during construction.

    A dangling edge or a duplicate instance id means the *builder* is wrong, not
    the input -- hence this specialises :class:`InternalFailure` rather than
    introducing a new public category.
    """

    code: ClassVar[ErrorCode] = ErrorCode.GRAPH_INVARIANT_VIOLATION


class DomainValidationError(SentryGraphError):
    """A domain object was constructed with invalid field values.

    Raised by the domain layer itself. Outer layers are expected to catch this
    and re-raise with input context -- an ecosystem adapter should translate it
    into :class:`MalformedLockfile` naming the offending entry, so the caller
    learns *which* input was bad rather than seeing a bare domain error.
    """

    code: ClassVar[ErrorCode] = ErrorCode.INVALID_DOMAIN_OBJECT
