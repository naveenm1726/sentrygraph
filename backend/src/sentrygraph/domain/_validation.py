"""Shared field validation for domain value objects.

Private to ``sentrygraph.domain``. Standard library only.

These checks are security controls as much as correctness ones. Package names
and install paths originate in an untrusted lockfile and flow into identifiers,
log lines and UI labels, so control characters (which can hide content),
bidirectional overrides (which can spoof a name visually) and path separators
(which could reach a filesystem) are rejected at the domain boundary rather
than somewhere downstream.
"""

from __future__ import annotations

import unicodedata

from sentrygraph.domain.errors import DomainValidationError

__all__ = [
    "normalize_nfc",
    "require_no_control_characters",
    "require_non_empty",
    "require_not_blank",
    "require_valid_package_name",
]


def require_non_empty(value: str, field: str) -> str:
    """Reject an empty string."""
    if not value:
        raise DomainValidationError(
            f"{field} must not be empty",
            detail={"field": field},
        )
    return value


def require_not_blank(value: str, field: str) -> str:
    """Reject a value that is empty or has leading/trailing whitespace.

    Surrounding whitespace is rejected rather than stripped: silently altering
    an identifier would make two different inputs collapse to one value.
    """
    require_non_empty(value, field)
    if value != value.strip():
        raise DomainValidationError(
            f"{field} must not have leading or trailing whitespace",
            detail={"field": field},
        )
    return value


def require_no_control_characters(value: str, field: str) -> str:
    """Reject control, format, surrogate, private-use and unassigned code points.

    Unicode general categories beginning with ``C`` cover all of these. That
    includes U+202E RIGHT-TO-LEFT OVERRIDE and friends, which are the classic
    way to make a hostile package name render as a benign one.
    """
    for position, character in enumerate(value):
        if unicodedata.category(character)[0] == "C":
            raise DomainValidationError(
                f"{field} contains a disallowed control or format character",
                detail={
                    "field": field,
                    "position": position,
                    "code_point": f"U+{ord(character):04X}",
                },
            )
    return value


def normalize_nfc(value: str) -> str:
    """Apply Unicode NFC normalization.

    NFC only. Case is deliberately preserved -- see
    ``docs/architecture/graph-model.md`` section 2.1.
    """
    return unicodedata.normalize("NFC", value)


def require_valid_package_name(value: str, field: str = "name") -> str:
    """Validate a package name, allowing scoped names such as ``@scope/name``.

    The ratified rule rejects "path separators", but a scoped npm name
    legitimately contains one forward slash. The precise structural rule is
    therefore: either an unscoped name containing no ``/`` and no ``@``, or a
    scoped name of exactly the form ``@scope/name`` with both parts non-empty
    and neither containing ``/`` or ``@``.

    Backslashes, ``:`` and path-traversal segments are rejected outright --
    ``:`` because it separates the ecosystem in ``identity_key``, the others
    because a name must never be usable as a filesystem path. See ADR-0014.
    """
    require_not_blank(value, field)
    require_no_control_characters(value, field)

    if "\\" in value:
        raise DomainValidationError(
            f"{field} must not contain a backslash",
            detail={"field": field},
        )
    if ":" in value:
        raise DomainValidationError(
            f"{field} must not contain ':'",
            detail={"field": field},
        )
    if any(segment in {".", ".."} for segment in value.split("/")):
        raise DomainValidationError(
            f"{field} must not contain a path traversal segment",
            detail={"field": field},
        )

    if value.startswith("@"):
        scope, separator, unscoped = value[1:].partition("/")
        if not separator or not scope or not unscoped:
            raise DomainValidationError(
                f"{field} must be a scoped name of the form '@scope/name'",
                detail={"field": field},
            )
        if "/" in unscoped or "@" in scope or "@" in unscoped:
            raise DomainValidationError(
                f"{field} must contain exactly one '/' and one leading '@'",
                detail={"field": field},
            )
        return value

    if "/" in value:
        raise DomainValidationError(
            f"unscoped {field} must not contain '/'",
            detail={"field": field},
        )
    if "@" in value:
        raise DomainValidationError(
            f"{field} may only contain '@' as a leading scope marker",
            detail={"field": field},
        )
    return value
