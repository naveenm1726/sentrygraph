"""Runtime configuration, including all analysis resource limits.

Ratified by ADR-0009 (ND-05): resource limits are *configurable settings*, not
constants scattered through the codebase. Every bounded loop, allocation and
recursion in the analysis path must draw its bound from this object.

The defaults below are deliberately conservative starting values chosen to fail
closed. They are NOT performance targets and are NOT derived from measurement.
Phase 10 benchmarking establishes the measured baseline; targets are set in M5
(PRD section 8). Do not cite these numbers as capability claims.

Override via environment variables using the ``SENTRYGRAPH_`` prefix, e.g.::

    SENTRYGRAPH_MAX_PACKAGE_ENTRIES=10000
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ResourceLimits(BaseSettings):
    """Bounds applied to a single analysis of an untrusted project.

    Exceeding any bound must raise the corresponding typed error and abort the
    analysis. A breached limit must never yield a partial graph presented as a
    complete one (PRD section 18; CLAUDE.md "fail closed").
    """

    model_config = SettingsConfigDict(
        env_prefix="SENTRYGRAPH_",
        frozen=True,
        extra="forbid",
    )

    max_json_input_bytes: int = Field(
        default=32 * 1024 * 1024,
        gt=0,
        description="Maximum accepted size of any single JSON input file, checked BEFORE parsing.",
    )
    max_package_entries: int = Field(
        default=50_000,
        gt=0,
        description="Maximum number of lockfile package entries (bounds node count).",
    )
    max_edge_count: int = Field(
        default=200_000,
        gt=0,
        description="Maximum number of dependency edges in a canonical graph.",
    )
    max_dependency_depth: int = Field(
        default=250,
        gt=0,
        description="Maximum traversal depth; also guards against pathological nesting.",
    )
    max_analysis_seconds: float = Field(
        default=60.0,
        gt=0,
        description="Wall-clock budget for one end-to-end analysis.",
    )
    max_retained_analyses: int = Field(
        default=100,
        gt=0,
        description="Maximum analyses retained by the in-memory store (ADR-0005).",
    )
    analysis_ttl_seconds: float = Field(
        default=3600.0,
        gt=0,
        description="Time-to-live for a retained analysis result before eviction.",
    )


class Settings(BaseSettings):
    """Top-level application settings."""

    model_config = SettingsConfigDict(
        env_prefix="SENTRYGRAPH_",
        frozen=True,
        extra="forbid",
    )

    environment: str = Field(default="local", description="Deployment environment label.")
    limits: ResourceLimits = Field(default_factory=ResourceLimits)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""
    return Settings()
