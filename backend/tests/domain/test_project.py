"""ProjectNode and DeclaredDependencies: the explicit graph root."""

from __future__ import annotations

import pytest

from sentrygraph.domain import (
    ECOSYSTEM_NPM,
    PROJECT_ROOT_ID,
    DeclaredDependencies,
    DomainValidationError,
    NodeKind,
    ProjectNode,
)

pytestmark = pytest.mark.domain


def test_root_has_the_constant_node_id() -> None:
    assert ProjectNode().node_id == PROJECT_ROOT_ID == "project:root"


def test_root_node_id_cannot_collide_with_an_instance_id() -> None:
    """Instance ids always contain '#'; the root id never does."""
    assert "#" not in PROJECT_ROOT_ID


def test_root_kind_discriminates_from_package_instances() -> None:
    assert ProjectNode().kind is NodeKind.PROJECT
    # Serialized forms must differ so a consumer can discriminate node types.
    assert str(NodeKind.PROJECT) != str(NodeKind.PACKAGE_INSTANCE)


def test_defaults_to_npm_ecosystem() -> None:
    assert ProjectNode().ecosystem == ECOSYSTEM_NPM


def test_absent_name_and_version_stay_none() -> None:
    """A manifest may omit these; they are never invented."""
    project = ProjectNode()
    assert project.name is None
    assert project.version is None


def test_name_and_version_are_recorded_when_present() -> None:
    project = ProjectNode(name="my-app", version="1.0.0")
    assert project.name == "my-app"
    assert project.version == "1.0.0"


def test_private_root_names_invalid_on_the_registry_are_accepted() -> None:
    """The root is not a published package; rejecting these would refuse a
    project we can analyze perfectly well."""
    assert ProjectNode(name="My App").name == "My App"


@pytest.mark.parametrize("name", ["", " ", "bad\x00name"])
def test_unsafe_root_names_are_still_rejected(name: str) -> None:
    with pytest.raises(DomainValidationError):
        ProjectNode(name=name)


def test_project_is_immutable() -> None:
    project = ProjectNode(name="app")
    with pytest.raises((AttributeError, TypeError)):
        project.name = "other"  # type: ignore[misc]


def test_project_carries_no_lifecycle_or_transport_fields() -> None:
    """analysis_status and created_at belong to the envelope, not the graph."""
    fields = set(ProjectNode.__dataclass_fields__)
    for forbidden in (
        "analysis_status",
        "created_at",
        "updated_at",
        "id",
        "request_id",
        "status",
    ):
        assert forbidden not in fields


# -- declared dependencies --------------------------------------------------


def test_declared_dependencies_default_empty() -> None:
    declared = DeclaredDependencies()
    assert declared.dependencies == ()
    assert declared.total_declared == 0


def test_declared_dependencies_are_canonically_sorted() -> None:
    a = DeclaredDependencies(dependencies=(("express", "4.18.2"), ("debug", "^4.3.4")))
    b = DeclaredDependencies(dependencies=(("debug", "^4.3.4"), ("express", "4.18.2")))
    assert a == b
    assert a.dependencies == (("debug", "^4.3.4"), ("express", "4.18.2"))


def test_declared_ranges_are_kept_verbatim() -> None:
    declared = DeclaredDependencies(dependencies=(("accepts", "~1.3.8"),))
    assert declared.dependencies[0][1] == "~1.3.8"


def test_empty_declared_range_is_accepted() -> None:
    assert DeclaredDependencies(dependencies=(("x", ""),)).dependencies == (("x", ""),)


def test_total_declared_counts_declarations_not_distinct_packages() -> None:
    """Scopes overlap legitimately: peer plus dev is a common combination."""
    declared = DeclaredDependencies(
        dependencies=(("a", "1"),),
        dev_dependencies=(("react", "^18"),),
        peer_dependencies=(("react", "^18"),),
    )
    assert declared.total_declared == 3


def test_invalid_declared_names_are_rejected() -> None:
    with pytest.raises(DomainValidationError):
        DeclaredDependencies(dependencies=(("has:colon", "1.0.0"),))


def test_all_four_scopes_are_representable() -> None:
    declared = DeclaredDependencies(
        dependencies=(("a", "1"),),
        dev_dependencies=(("b", "2"),),
        optional_dependencies=(("c", "3"),),
        peer_dependencies=(("d", "4"),),
    )
    assert declared.total_declared == 4


def test_declared_dependencies_are_immutable() -> None:
    declared = DeclaredDependencies(dependencies=(("a", "1"),))
    with pytest.raises((AttributeError, TypeError)):
        declared.dependencies = ()  # type: ignore[misc]


# -- canonical data ---------------------------------------------------------


def test_to_canonical_data_is_sorted_and_complete() -> None:
    data = ProjectNode(name="app", version="1.0.0").to_canonical_data()
    assert list(data) == sorted(data)
    assert set(data) == {"declared", "ecosystem", "kind", "name", "node_id", "version"}


def test_to_canonical_data_has_no_timestamps() -> None:
    text = repr(ProjectNode(name="app").to_canonical_data())
    for forbidden in ("timestamp", "created_at", "generated_at"):
        assert forbidden not in text
