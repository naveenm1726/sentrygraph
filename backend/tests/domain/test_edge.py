"""DependencyEdge: context preservation, deduplication key and stable edge ids."""

from __future__ import annotations

import pytest

from sentrygraph.domain import (
    AliasInfo,
    DependencyEdge,
    DependencyScope,
    DomainValidationError,
    RelationshipKind,
)

pytestmark = pytest.mark.domain

SOURCE = "npm:express@4.18.2#node_modules/express"
TARGET = "npm:debug@2.6.9#node_modules/express/node_modules/debug"


def edge(**overrides: object) -> DependencyEdge:
    kwargs: dict[str, object] = {
        "source_id": SOURCE,
        "target_id": TARGET,
        "declared_name": "debug",
        "declared_range": "2.6.9",
    }
    kwargs.update(overrides)
    return DependencyEdge(**kwargs)  # type: ignore[arg-type]


# -- basic contract ---------------------------------------------------------


def test_edge_records_endpoints_and_context() -> None:
    item = edge()
    assert item.source_id == SOURCE
    assert item.target_id == TARGET
    assert item.declared_name == "debug"
    assert item.declared_range == "2.6.9"
    assert item.scope is DependencyScope.PROD
    assert item.relationship is RelationshipKind.DEPENDS_ON


def test_declared_range_is_the_range_not_the_resolved_version() -> None:
    item = edge(declared_range="~1.3.8")
    assert item.declared_range == "~1.3.8"


def test_empty_declared_range_is_accepted() -> None:
    """npm treats "dep": "" as "any version"; rejecting it would refuse valid input."""
    assert edge(declared_range="").declared_range == ""


def test_only_relationship_kind_is_depends_on() -> None:
    assert {str(kind) for kind in RelationshipKind} == {"depends_on"}


def test_all_five_scopes_exist() -> None:
    assert {str(scope) for scope in DependencyScope} == {
        "prod",
        "dev",
        "optional",
        "peer",
        "dev_optional",
    }


# -- deduplication key ------------------------------------------------------


def test_dedup_key_is_the_ratified_tuple() -> None:
    assert edge().dedup_key == (SOURCE, TARGET, "prod", "debug", "2.6.9")


def test_identical_edges_share_an_edge_id() -> None:
    assert edge().edge_id == edge().edge_id


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("source_id", "npm:other@1.0.0#node_modules/other"),
        ("target_id", "npm:debug@4.4.3#node_modules/debug"),
        ("scope", DependencyScope.DEV),
        ("declared_name", "ms"),
        ("declared_range", "^2.0.0"),
    ],
)
def test_each_dedup_component_changes_the_edge_id(field: str, value: object) -> None:
    """Every component of the key is load-bearing (ADR-0002)."""
    assert edge().edge_id != edge(**{field: value}).edge_id


def test_peer_and_dev_declarations_are_not_collapsed() -> None:
    """A package may declare the same dependency as both peer and dev."""
    peer = edge(scope=DependencyScope.PEER)
    dev = edge(scope=DependencyScope.DEV)
    assert peer.edge_id != dev.edge_id
    assert len({peer.edge_id, dev.edge_id}) == 2


def test_two_aliases_of_the_same_target_are_not_collapsed() -> None:
    first = edge(declared_name="alias-one", alias=AliasInfo("alias-one", "debug"))
    second = edge(declared_name="alias-two", alias=AliasInfo("alias-two", "debug"))
    assert first.edge_id != second.edge_id


def test_different_ranges_resolving_to_one_instance_are_not_collapsed() -> None:
    """M4 compatibility analysis needs both constraints."""
    assert edge(declared_range="^2.0.0").edge_id != edge(declared_range="~2.6.0").edge_id


def test_alias_and_resolution_path_are_not_part_of_the_key() -> None:
    """They are evidence about a relationship, not what makes two differ."""
    plain = edge()
    annotated = edge(
        alias=AliasInfo("debug", "debug"),
        resolution_path=("node_modules/express/node_modules", "node_modules"),
    )
    assert plain.dedup_key == annotated.dedup_key
    assert plain.edge_id == annotated.edge_id


# -- edge id properties -----------------------------------------------------


def test_edge_id_is_prefixed_sha256_hex() -> None:
    edge_id = edge().edge_id
    assert edge_id.startswith("edge:")
    digest = edge_id.removeprefix("edge:")
    assert len(digest) == 64
    assert all(character in "0123456789abcdef" for character in digest)


def test_edge_id_matches_an_independent_sha256_computation() -> None:
    """Pin the exact construction so it cannot drift silently."""
    import hashlib

    item = edge()
    preimage = b"\x00".join(part.encode("utf-8") for part in item.dedup_key)
    assert item.edge_id == "edge:" + hashlib.sha256(preimage).hexdigest()


def test_nul_separator_cannot_be_forged_by_field_content() -> None:
    """Control characters are rejected, so the separator stays injective."""
    with pytest.raises(DomainValidationError):
        edge(declared_range="a\x00b")


def test_ambiguity_between_adjacent_fields_is_impossible() -> None:
    """Shifting a character across the boundary must change the id."""
    first = edge(declared_name="ab", declared_range="c")
    second = edge(declared_name="a", declared_range="bc")
    assert first.edge_id != second.edge_id


# -- alias ------------------------------------------------------------------


def test_alias_preserves_requested_and_resolved_names() -> None:
    alias = AliasInfo(requested_name="aliased-lodash", resolved_name="lodash")
    item = edge(declared_name="aliased-lodash", alias=alias)
    assert item.is_aliased is True
    assert item.alias is not None
    assert item.alias.requested_name == "aliased-lodash"
    assert item.alias.resolved_name == "lodash"


def test_edge_without_alias_reports_not_aliased() -> None:
    assert edge().is_aliased is False
    assert edge().alias is None


def test_alias_names_are_validated() -> None:
    with pytest.raises(DomainValidationError):
        AliasInfo(requested_name="bad name/with/slashes", resolved_name="lodash")


# -- validation and immutability --------------------------------------------


@pytest.mark.parametrize("value", ["", " ", "\x00id"])
def test_invalid_endpoint_ids_are_rejected(value: str) -> None:
    with pytest.raises(DomainValidationError):
        edge(source_id=value)
    with pytest.raises(DomainValidationError):
        edge(target_id=value)


def test_invalid_declared_name_is_rejected() -> None:
    with pytest.raises(DomainValidationError):
        edge(declared_name="has:colon")


def test_resolution_path_entries_are_validated() -> None:
    with pytest.raises(DomainValidationError):
        edge(resolution_path=("node_modules\x00",))


def test_edge_is_immutable() -> None:
    item = edge()
    with pytest.raises((AttributeError, TypeError)):
        item.declared_range = "*"  # type: ignore[misc]


def test_resolution_path_is_a_tuple() -> None:
    item = edge(resolution_path=("a", "b"))
    assert isinstance(item.resolution_path, tuple)


def test_resolution_path_defaults_empty_pending_phase_4() -> None:
    assert edge().resolution_path == ()


# -- canonical data ---------------------------------------------------------


def test_to_canonical_data_is_sorted_and_complete() -> None:
    data = edge(alias=AliasInfo("debug", "debug")).to_canonical_data()
    assert list(data) == sorted(data)
    assert set(data) == {
        "alias",
        "declared_name",
        "declared_range",
        "edge_id",
        "relationship",
        "resolution_path",
        "scope",
        "source_id",
        "target_id",
    }


def test_to_canonical_data_is_stable_across_calls() -> None:
    item = edge()
    assert item.to_canonical_data() == item.to_canonical_data()
