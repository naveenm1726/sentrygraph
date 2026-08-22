"""Error taxonomy: stable codes, safe detail, and API-mappable shape (PRD section 18)."""

from __future__ import annotations

import pathlib

import pytest

from sentrygraph.domain import (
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

pytestmark = pytest.mark.domain

#: Every public error class paired with the code it must carry. These codes are
#: a public contract - changing one is a breaking change.
ERROR_CLASSES = [
    (InvalidProject, ErrorCode.INVALID_PROJECT, "invalid_project"),
    (MissingManifest, ErrorCode.MISSING_MANIFEST, "missing_manifest"),
    (MissingLockfile, ErrorCode.MISSING_LOCKFILE, "missing_lockfile"),
    (
        UnsupportedLockfileVersion,
        ErrorCode.UNSUPPORTED_LOCKFILE_VERSION,
        "unsupported_lockfile_version",
    ),
    (UnsupportedProject, ErrorCode.UNSUPPORTED_PROJECT, "unsupported_project"),
    (MalformedLockfile, ErrorCode.MALFORMED_LOCKFILE, "malformed_lockfile"),
    (ResolutionAmbiguity, ErrorCode.RESOLUTION_AMBIGUITY, "resolution_ambiguity"),
    (UnresolvedDependency, ErrorCode.UNRESOLVED_DEPENDENCY, "unresolved_dependency"),
    (UnavailableMetadata, ErrorCode.UNAVAILABLE_METADATA, "unavailable_metadata"),
    (AnalysisTimeout, ErrorCode.ANALYSIS_TIMEOUT, "analysis_timeout"),
    (ResourceLimitExceeded, ErrorCode.RESOURCE_LIMIT_EXCEEDED, "resource_limit_exceeded"),
    (InternalFailure, ErrorCode.INTERNAL_FAILURE, "internal_failure"),
    (GraphInvariantViolation, ErrorCode.GRAPH_INVARIANT_VIOLATION, "graph_invariant_violation"),
    (DomainValidationError, ErrorCode.INVALID_DOMAIN_OBJECT, "invalid_domain_object"),
]


@pytest.mark.parametrize(("cls", "code", "code_text"), ERROR_CLASSES)
def test_each_error_carries_its_stable_code(
    cls: type[SentryGraphError], code: ErrorCode, code_text: str
) -> None:
    error = cls("something went wrong")
    assert error.code is code
    assert str(error.code) == code_text


@pytest.mark.parametrize(("cls", "code", "code_text"), ERROR_CLASSES)
def test_each_error_is_a_sentrygraph_error(
    cls: type[SentryGraphError], code: ErrorCode, code_text: str
) -> None:
    assert issubclass(cls, SentryGraphError)
    assert issubclass(cls, Exception)


@pytest.mark.parametrize(("cls", "code", "code_text"), ERROR_CLASSES)
def test_each_error_preserves_its_message(
    cls: type[SentryGraphError], code: ErrorCode, code_text: str
) -> None:
    error = cls("a useful human-readable message")
    assert error.message == "a useful human-readable message"
    assert "a useful human-readable message" in str(error)


@pytest.mark.parametrize(("cls", "code", "code_text"), ERROR_CLASSES)
def test_each_error_maps_to_a_dict(
    cls: type[SentryGraphError], code: ErrorCode, code_text: str
) -> None:
    error = cls("boom", detail={"field": "name"})
    assert error.to_dict() == {
        "code": code_text,
        "message": "boom",
        "detail": {"field": "name"},
    }


@pytest.mark.parametrize(("cls", "code", "code_text"), ERROR_CLASSES)
def test_each_error_is_catchable_as_the_base_class(
    cls: type[SentryGraphError], code: ErrorCode, code_text: str
) -> None:
    with pytest.raises(SentryGraphError):
        raise cls("boom")


def test_all_error_codes_are_covered_by_tests() -> None:
    """Adding a code without a test should fail here."""
    tested = {code for _, code, _ in ERROR_CLASSES}
    assert tested == set(ErrorCode)


def test_error_codes_are_unique() -> None:
    codes = [code for _, code, _ in ERROR_CLASSES]
    assert len(codes) == len(set(codes))


# -- inheritance ------------------------------------------------------------


def test_graph_invariant_violation_specialises_internal_failure() -> None:
    """A dangling edge is a builder bug, not an input problem."""
    assert issubclass(GraphInvariantViolation, InternalFailure)
    with pytest.raises(InternalFailure):
        raise GraphInvariantViolation("boom")


def test_domain_validation_error_is_not_an_internal_failure() -> None:
    """It is translated by outer layers into an input-facing error."""
    assert not issubclass(DomainValidationError, InternalFailure)


# -- detail safety ----------------------------------------------------------


def test_detail_defaults_to_empty() -> None:
    assert InvalidProject("boom").detail == {}


def test_detail_is_read_only() -> None:
    error = InvalidProject("boom", detail={"field": "name"})
    with pytest.raises(TypeError):
        error.detail["field"] = "other"  # type: ignore[index]


def test_detail_accepts_primitive_scalars() -> None:
    error = InvalidProject(
        "boom",
        detail={"text": "x", "count": 1, "ratio": 1.5, "flag": True, "nothing": None},
    )
    assert error.detail["count"] == 1


def test_detail_accepts_flat_sequences_of_scalars() -> None:
    error = InvalidProject("boom", detail={"parts": ["a", "b"]})
    assert error.detail["parts"] == ("a", "b")


def test_detail_rejects_a_filesystem_path() -> None:
    """The barrier that stops host paths leaking into an API response."""
    with pytest.raises(TypeError):
        InvalidProject(
            "boom",
            detail={"path": pathlib.Path("C:/Users/secret/project")},  # type: ignore[dict-item]
        )


def test_detail_rejects_arbitrary_objects() -> None:
    with pytest.raises(TypeError):
        InvalidProject("boom", detail={"exc": ValueError("inner")})  # type: ignore[dict-item]


def test_detail_rejects_nested_mappings() -> None:
    with pytest.raises(TypeError):
        InvalidProject("boom", detail={"nested": {"a": 1}})  # type: ignore[dict-item]


def test_detail_rejects_non_scalar_sequence_items() -> None:
    with pytest.raises(TypeError):
        InvalidProject("boom", detail={"parts": [pathlib.Path("/etc/passwd")]})  # type: ignore[list-item]


def test_str_includes_the_code_for_logs() -> None:
    assert str(InvalidProject("boom")) == "[invalid_project] boom"


def test_repr_does_not_include_detail() -> None:
    """detail may hold structured context; keep it out of incidental reprs."""
    error = InvalidProject("boom", detail={"field": "secret-ish"})
    assert "secret-ish" not in repr(error)


def test_subclass_without_a_code_is_rejected() -> None:
    with pytest.raises(TypeError):

        class NoCodeError(SentryGraphError):
            pass
