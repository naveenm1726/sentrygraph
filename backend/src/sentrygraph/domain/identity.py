"""PackageIdentity -- what a package *is* (ADR-0001).

An aggregation concept, **not** a graph node. Graph nodes are
:class:`~sentrygraph.domain.instance.PackageInstance`. Never collapse two
instances merely because they share an identity.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from sentrygraph.domain._validation import (
    normalize_nfc,
    require_no_control_characters,
    require_not_blank,
    require_valid_package_name,
)
from sentrygraph.domain.errors import DomainValidationError

__all__ = ["ECOSYSTEM_NPM", "PackageIdentity"]

#: The only ecosystem supported in M1.
ECOSYSTEM_NPM: Final = "npm"

#: Separates ecosystem from name in ``identity_key``.
_ECOSYSTEM_SEPARATOR: Final = ":"

#: Separates name from version in ``identity_key``.
_VERSION_SEPARATOR: Final = "@"


def _validate_ecosystem(value: str) -> str:
    require_not_blank(value, "ecosystem")
    require_no_control_characters(value, "ecosystem")
    if _ECOSYSTEM_SEPARATOR in value:
        raise DomainValidationError(
            "ecosystem must not contain ':'",
            detail={"field": "ecosystem"},
        )
    return value


def _validate_version(value: str) -> str:
    """Validate a resolved version string.

    The domain does not parse semver -- that is ecosystem knowledge belonging to
    a later phase. It only enforces what ``identity_key`` needs to stay
    unambiguous, plus the shared safety checks.
    """
    require_not_blank(value, "version")
    require_no_control_characters(value, "version")
    if _VERSION_SEPARATOR in value:
        raise DomainValidationError(
            "version must not contain '@'",
            detail={"field": "version"},
        )
    if any(character.isspace() for character in value):
        raise DomainValidationError(
            "version must not contain whitespace",
            detail={"field": "version"},
        )
    return value


@dataclass(frozen=True, slots=True)
class PackageIdentity:
    """A logical package: ecosystem, normalized name, resolved version.

    Equality and hashing are structural and deterministic. ``identity_key`` is
    stable across processes and machines -- it is plain string construction, not
    a hash of anything.

    Normalization is Unicode NFC with **no case folding**: the npm registry
    rejects new uppercase names but legacy uppercase packages still exist and
    are distinct entities, so lowercasing would merge two different packages.
    """

    ecosystem: str
    name: str
    version: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "ecosystem", _validate_ecosystem(normalize_nfc(self.ecosystem)))
        object.__setattr__(
            self, "name", require_valid_package_name(normalize_nfc(self.name), "name")
        )
        object.__setattr__(self, "version", _validate_version(normalize_nfc(self.version)))

    @property
    def identity_key(self) -> str:
        """Stable textual identity, e.g. ``npm:debug@2.6.9``.

        Unambiguous because ``ecosystem`` and ``name`` exclude ``:`` and
        ``version`` excludes ``@``, so the key can be split back apart on the
        first ``:`` and the last ``@``.
        """
        return (
            f"{self.ecosystem}{_ECOSYSTEM_SEPARATOR}"
            f"{self.name}{_VERSION_SEPARATOR}{self.version}"
        )

    @classmethod
    def npm(cls, name: str, version: str) -> PackageIdentity:
        """Convenience constructor for the M1 ecosystem."""
        return cls(ecosystem=ECOSYSTEM_NPM, name=name, version=version)

    def to_canonical_data(self) -> dict[str, str]:
        """Deterministically ordered plain data for Phase 5 serialization."""
        return {
            "ecosystem": self.ecosystem,
            "name": self.name,
            "version": self.version,
        }

    def __str__(self) -> str:
        return self.identity_key
