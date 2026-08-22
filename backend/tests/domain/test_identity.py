"""PackageIdentity: normalization, validation, equality and stable keys."""

from __future__ import annotations

import pytest

from sentrygraph.domain import ECOSYSTEM_NPM, DomainValidationError, PackageIdentity

pytestmark = pytest.mark.domain


def test_valid_identity_round_trips() -> None:
    identity = PackageIdentity(ecosystem="npm", name="debug", version="2.6.9")
    assert identity.ecosystem == "npm"
    assert identity.name == "debug"
    assert identity.version == "2.6.9"


def test_npm_convenience_constructor() -> None:
    assert PackageIdentity.npm("debug", "2.6.9").ecosystem == ECOSYSTEM_NPM


def test_identity_key_format() -> None:
    assert PackageIdentity.npm("debug", "2.6.9").identity_key == "npm:debug@2.6.9"


def test_identity_key_for_scoped_name() -> None:
    assert PackageIdentity.npm("@scope/pkg", "1.0.0").identity_key == "npm:@scope/pkg@1.0.0"


def test_str_is_the_identity_key() -> None:
    identity = PackageIdentity.npm("debug", "2.6.9")
    assert str(identity) == identity.identity_key


# -- normalization ----------------------------------------------------------


#: "cafe" + U+0301 COMBINING ACUTE ACCENT -- the decomposed (NFD) spelling.
#: Written as an escape so no editor or tool can silently normalize it away.
_NAME_NFD = "café"
#: "caf" + U+00E9 LATIN SMALL LETTER E WITH ACUTE -- the composed (NFC) spelling.
_NAME_NFC = "café"


def test_the_two_spellings_really_do_differ() -> None:
    """Guard the guard: if these ever became equal, the NFC tests would be vacuous."""
    assert _NAME_NFD != _NAME_NFC
    assert len(_NAME_NFD) == 5
    assert len(_NAME_NFC) == 4


def test_nfc_normalization_is_applied() -> None:
    """A decomposed name normalizes to its composed form."""
    assert PackageIdentity.npm(_NAME_NFD, "1.0.0").name == _NAME_NFC


def test_nfc_equal_names_produce_equal_identities() -> None:
    """Two spellings of one name must not become two packages."""
    a = PackageIdentity.npm(_NAME_NFD, "1.0.0")
    b = PackageIdentity.npm(_NAME_NFC, "1.0.0")
    assert a == b
    assert a.identity_key == b.identity_key
    assert hash(a) == hash(b)


def test_names_are_not_case_folded() -> None:
    """Legacy uppercase npm packages are distinct entities; never lowercase them."""
    identity = PackageIdentity.npm("MyPackage", "1.0.0")
    assert identity.name == "MyPackage"
    assert identity != PackageIdentity.npm("mypackage", "1.0.0")
    assert identity.identity_key == "npm:MyPackage@1.0.0"


def test_versions_are_not_case_folded() -> None:
    assert PackageIdentity.npm("pkg", "1.0.0-Beta").version == "1.0.0-Beta"


# -- equality and hashing ---------------------------------------------------


def test_equality_is_structural() -> None:
    assert PackageIdentity.npm("debug", "2.6.9") == PackageIdentity.npm("debug", "2.6.9")


def test_inequality_across_versions() -> None:
    assert PackageIdentity.npm("debug", "2.6.9") != PackageIdentity.npm("debug", "4.4.3")


def test_inequality_across_names() -> None:
    assert PackageIdentity.npm("debug", "2.6.9") != PackageIdentity.npm("ms", "2.6.9")


def test_inequality_across_ecosystems() -> None:
    a = PackageIdentity(ecosystem="npm", name="pkg", version="1.0.0")
    b = PackageIdentity(ecosystem="pypi", name="pkg", version="1.0.0")
    assert a != b


def test_equal_identities_hash_equally() -> None:
    a = PackageIdentity.npm("debug", "2.6.9")
    b = PackageIdentity.npm("debug", "2.6.9")
    assert hash(a) == hash(b)
    assert len({a, b}) == 1


def test_identity_is_immutable() -> None:
    identity = PackageIdentity.npm("debug", "2.6.9")
    with pytest.raises((AttributeError, TypeError)):
        identity.name = "other"  # type: ignore[misc]


# -- validation -------------------------------------------------------------


@pytest.mark.parametrize("name", ["", " ", "\t"])
def test_blank_names_are_rejected(name: str) -> None:
    with pytest.raises(DomainValidationError):
        PackageIdentity.npm(name, "1.0.0")


@pytest.mark.parametrize("name", [" debug", "debug ", "\tdebug"])
def test_surrounding_whitespace_is_rejected_not_stripped(name: str) -> None:
    """Stripping would silently collapse two different inputs into one value."""
    with pytest.raises(DomainValidationError):
        PackageIdentity.npm(name, "1.0.0")


def test_bidirectional_override_in_name_is_rejected() -> None:
    """U+202E can make a hostile package name render as a benign one."""
    with pytest.raises(DomainValidationError) as caught:
        PackageIdentity.npm("bad‮name", "1.0.0")
    assert caught.value.detail["code_point"] == "U+202E"


def test_null_byte_in_name_is_rejected() -> None:
    with pytest.raises(DomainValidationError):
        PackageIdentity.npm("bad\x00name", "1.0.0")


@pytest.mark.parametrize(
    "name",
    [
        "back\\slash",
        "has:colon",
        "..",
        ".",
        "a/../b",
        "unscoped/slash",
        "not@scoped",
        "@",
        "@scope",
        "@scope/",
        "@/name",
        "@scope/a/b",
    ],
)
def test_structurally_invalid_names_are_rejected(name: str) -> None:
    with pytest.raises(DomainValidationError):
        PackageIdentity.npm(name, "1.0.0")


@pytest.mark.parametrize("name", ["debug", "@scope/pkg", "a-b.c_d", "@a/b-c"])
def test_structurally_valid_names_are_accepted(name: str) -> None:
    assert PackageIdentity.npm(name, "1.0.0").name == name


@pytest.mark.parametrize("version", ["", " ", "1.0.0 ", "1.0 .0", "1.0.0@x", "1.0\x00"])
def test_invalid_versions_are_rejected(version: str) -> None:
    with pytest.raises(DomainValidationError):
        PackageIdentity.npm("pkg", version)


@pytest.mark.parametrize("version", ["1.0.0", "1.0.0-beta.1", "1.0.0+build.5", "0.0.0"])
def test_valid_versions_are_accepted(version: str) -> None:
    assert PackageIdentity.npm("pkg", version).version == version


def test_ecosystem_with_colon_is_rejected() -> None:
    """A ':' in the ecosystem would make identity_key ambiguous."""
    with pytest.raises(DomainValidationError):
        PackageIdentity(ecosystem="np:m", name="pkg", version="1.0.0")


def test_identity_key_remains_splittable() -> None:
    """The key can be parsed back apart: first ':' and last '@'."""
    identity = PackageIdentity.npm("@scope/pkg", "1.0.0-beta.1")
    ecosystem, _, remainder = identity.identity_key.partition(":")
    name, _, version = remainder.rpartition("@")
    assert (ecosystem, name, version) == ("npm", "@scope/pkg", "1.0.0-beta.1")


def test_to_canonical_data_is_ordered_and_complete() -> None:
    data = PackageIdentity.npm("debug", "2.6.9").to_canonical_data()
    assert list(data) == ["ecosystem", "name", "version"]
    assert data == {"ecosystem": "npm", "name": "debug", "version": "2.6.9"}
