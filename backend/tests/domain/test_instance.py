"""PackageInstance: instance identity, context, immutability and validation.

The central rule under test: two instances sharing a PackageIdentity are still
distinct nodes when their installation context differs (ADR-0001).
"""

from __future__ import annotations

import pytest

from sentrygraph.domain import (
    DomainValidationError,
    MetadataAvailability,
    PackageIdentity,
    PackageInstance,
    PackageMetadata,
    ResolutionContext,
    ScopeFlags,
    SourceKind,
    SourceRef,
)

pytestmark = pytest.mark.domain

DEBUG_269 = PackageIdentity.npm("debug", "2.6.9")
HOISTED = "node_modules/debug"
NESTED = "node_modules/express/node_modules/debug"


def instance(path: str, **kwargs: object) -> PackageInstance:
    return PackageInstance(identity=DEBUG_269, install_path=path, **kwargs)  # type: ignore[arg-type]


# -- instance identity ------------------------------------------------------


def test_instance_id_format() -> None:
    assert instance(HOISTED).instance_id == "npm:debug@2.6.9#node_modules/debug"


def test_same_identity_and_path_gives_same_instance_id() -> None:
    assert instance(HOISTED).instance_id == instance(HOISTED).instance_id


def test_same_identity_and_path_are_equal_and_hash_equally() -> None:
    a, b = instance(HOISTED), instance(HOISTED)
    assert a == b
    assert hash(a) == hash(b)
    assert len({a, b}) == 1


def test_same_identity_different_path_is_a_distinct_instance() -> None:
    """The core ADR-0001 rule: never collapse on shared identity."""
    hoisted, nested = instance(HOISTED), instance(NESTED)
    assert hoisted.identity == nested.identity
    assert hoisted.instance_id != nested.instance_id
    assert hoisted != nested
    assert len({hoisted, nested}) == 2


def test_the_four_measured_debug_copies_stay_four_instances() -> None:
    """Reproduces the real lockfile case that motivated the two-level model."""
    paths = [
        "node_modules/body-parser/node_modules/debug",
        "node_modules/express/node_modules/debug",
        "node_modules/finalhandler/node_modules/debug",
        "node_modules/send/node_modules/debug",
    ]
    instances = [instance(path) for path in paths]
    assert len({item.identity for item in instances}) == 1
    assert len({item.instance_id for item in instances}) == 4


def test_different_identity_same_path_is_distinct() -> None:
    a = PackageInstance(identity=DEBUG_269, install_path=HOISTED)
    b = PackageInstance(identity=PackageIdentity.npm("debug", "4.4.3"), install_path=HOISTED)
    assert a.instance_id != b.instance_id


def test_instance_id_is_plain_string_construction() -> None:
    """No hashing, so it is trivially stable across processes and hash seeds."""
    item = instance(NESTED)
    assert item.instance_id == f"{item.identity.identity_key}#{item.install_path}"


def test_str_is_the_instance_id() -> None:
    item = instance(HOISTED)
    assert str(item) == item.instance_id


def test_sort_key_orders_by_ecosystem_name_version_path() -> None:
    assert instance(HOISTED).sort_key == ("npm", "debug", "2.6.9", HOISTED)


# -- install path validation ------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "",
        " ",
        "node_modules\\debug",
        "/abs/node_modules/debug",
        "node_modules/../etc/passwd",
        "..",
        "node_modules/deb#ug",
        "node_modules/\x00debug",
    ],
)
def test_invalid_install_paths_are_rejected(path: str) -> None:
    with pytest.raises(DomainValidationError):
        instance(path)


@pytest.mark.parametrize(
    "path",
    ["node_modules/debug", NESTED, "node_modules/@scope/pkg", "packages/app-b"],
)
def test_valid_install_paths_are_accepted(path: str) -> None:
    assert instance(path).install_path == path


def test_install_path_with_hash_is_rejected_to_keep_ids_unambiguous() -> None:
    with pytest.raises(DomainValidationError):
        instance("node_modules/a#b")


# -- immutability -----------------------------------------------------------


def test_instance_is_immutable() -> None:
    item = instance(HOISTED)
    with pytest.raises((AttributeError, TypeError)):
        item.install_path = "other"  # type: ignore[misc]


def test_collections_exposed_are_immutable_tuples() -> None:
    metadata = PackageMetadata(os=("darwin",), engines=(("node", ">=8"),))
    assert isinstance(metadata.os, tuple)
    assert isinstance(metadata.engines, tuple)
    with pytest.raises((AttributeError, TypeError)):
        metadata.os = ("linux",)  # type: ignore[misc]


# -- defaults and context ---------------------------------------------------


def test_defaults_are_conservative() -> None:
    item = instance(HOISTED)
    assert item.scope_flags == ScopeFlags()
    assert item.source.kind is SourceKind.REGISTRY
    assert item.metadata_availability is MetadataAvailability.KNOWN
    assert item.resolution_context.depth == 0


def test_scope_flags_default_to_false() -> None:
    """npm omits these when false, so False faithfully means "not recorded"."""
    flags = ScopeFlags()
    assert (flags.dev, flags.optional, flags.dev_optional, flags.peer) == (
        False,
        False,
        False,
        False,
    )


def test_scope_flags_have_no_is_production_helper() -> None:
    """Production status is a graph reachability question, not a flag lookup."""
    assert not hasattr(ScopeFlags(), "is_production")


def test_distinct_resolution_contexts_remain_distinguishable() -> None:
    a = instance(
        NESTED,
        resolution_context=ResolutionContext(depth=2, parent_path="node_modules/express"),
    )
    b = instance(
        NESTED,
        resolution_context=ResolutionContext(depth=2, parent_path="node_modules/send"),
    )
    assert a != b
    assert a.resolution_context != b.resolution_context


def test_negative_depth_is_rejected() -> None:
    with pytest.raises(DomainValidationError):
        ResolutionContext(depth=-1)


def test_peer_resolutions_distinguishes_unreconstructed_from_empty() -> None:
    """None means "never reconstructed"; () means "reconstructed and empty"."""
    unreconstructed = ResolutionContext()
    empty = ResolutionContext(peer_resolutions=())
    assert unreconstructed.peer_resolutions is None
    assert unreconstructed.peer_resolutions_reconstructed is False
    assert empty.peer_resolutions == ()
    assert empty.peer_resolutions_reconstructed is True
    assert unreconstructed != empty


def test_peer_resolutions_are_canonically_sorted() -> None:
    a = ResolutionContext(peer_resolutions=(("b", "2"), ("a", "1")))
    b = ResolutionContext(peer_resolutions=(("a", "1"), ("b", "2")))
    assert a == b
    assert a.peer_resolutions == (("a", "1"), ("b", "2"))


# -- metadata ---------------------------------------------------------------


def test_absent_metadata_is_none_not_a_default_value() -> None:
    """None means "the source did not say"; it is not False and not zero."""
    metadata = PackageMetadata()
    assert metadata.has_install_script is None
    assert metadata.deprecated is None
    assert metadata.integrity is None
    assert metadata.is_bundled is None
    assert metadata.license_id is None


def test_metadata_is_canonically_sorted() -> None:
    a = PackageMetadata(os=("linux", "darwin"), cpu=("x64", "arm64"))
    b = PackageMetadata(os=("darwin", "linux"), cpu=("arm64", "x64"))
    assert a == b


def test_platform_conditional_detection() -> None:
    assert PackageMetadata(os=("darwin",)).is_platform_conditional is True
    assert PackageMetadata(cpu=("arm64",)).is_platform_conditional is True
    assert PackageMetadata().is_platform_conditional is False


def test_metadata_availability_states() -> None:
    assert {str(state) for state in MetadataAvailability} == {
        "known",
        "absent_from_source",
        "requires_network_enrichment",
    }


def test_source_reference_is_inert_metadata() -> None:
    source = SourceRef(kind=SourceKind.REGISTRY, reference="https://registry.npmjs.org/x/-/x.tgz")
    assert source.reference is not None
    assert not hasattr(source, "fetch")
    assert not hasattr(source, "resolve")


def test_all_source_kinds_are_representable() -> None:
    """Adapters must be able to name a rejected kind (ADR-0007)."""
    assert {str(kind) for kind in SourceKind} == {
        "registry",
        "git",
        "tarball",
        "file",
        "link",
    }


# -- canonical data ---------------------------------------------------------


def test_to_canonical_data_is_sorted_and_has_no_timestamps() -> None:
    data = instance(HOISTED).to_canonical_data()
    assert list(data) == sorted(data)
    text = repr(data)
    for forbidden in ("timestamp", "created_at", "generated_at", "duration"):
        assert forbidden not in text


def test_to_canonical_data_is_stable_across_calls() -> None:
    item = instance(NESTED)
    assert item.to_canonical_data() == item.to_canonical_data()
