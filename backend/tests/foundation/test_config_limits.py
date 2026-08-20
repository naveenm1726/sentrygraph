"""Resource limits are configuration, not scattered constants (ADR-0009 / ND-05)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from sentrygraph.config import ResourceLimits, Settings, get_settings

pytestmark = pytest.mark.foundation

#: Every field ND-05 requires to be configurable.
REQUIRED_LIMIT_FIELDS = [
    "max_json_input_bytes",
    "max_package_entries",
    "max_edge_count",
    "max_dependency_depth",
    "max_analysis_seconds",
    "max_retained_analyses",
]


@pytest.mark.parametrize("field", REQUIRED_LIMIT_FIELDS)
def test_required_limit_field_exists(field: str) -> None:
    assert field in ResourceLimits.model_fields


def test_all_defaults_are_positive() -> None:
    limits = ResourceLimits()
    for field in ResourceLimits.model_fields:
        assert getattr(limits, field) > 0, f"{field} must have a positive default"


def test_limits_reject_non_positive_values() -> None:
    with pytest.raises(ValidationError):
        ResourceLimits(max_package_entries=0)
    with pytest.raises(ValidationError):
        ResourceLimits(max_dependency_depth=-1)


def test_limits_are_immutable() -> None:
    limits = ResourceLimits()
    with pytest.raises(ValidationError):
        limits.max_package_entries = 1


def test_unknown_settings_are_rejected() -> None:
    """extra='forbid' prevents silent typos in configuration."""
    with pytest.raises(ValidationError):
        ResourceLimits(max_packages=10)  # type: ignore[call-arg]


def test_limits_are_overridable_by_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENTRYGRAPH_MAX_PACKAGE_ENTRIES", "1234")
    assert ResourceLimits().max_package_entries == 1234


def test_settings_expose_limits_and_are_cached() -> None:
    settings = get_settings()
    assert isinstance(settings, Settings)
    assert isinstance(settings.limits, ResourceLimits)
    assert get_settings() is settings
