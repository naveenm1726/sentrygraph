"""The engineering foundation exists on disk and is non-empty.

This makes the 'clean checkout is reproducible and documented' requirement a
test rather than a claim.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.foundation

REQUIRED_FILES = [
    ".gitignore",
    "CLAUDE.md",
    "docs/MVP.md",
    "docs/PRD.md",
    "docs/limitations.md",
    "docs/architecture/overview.md",
    "docs/architecture/graph-model.md",
    "docs/architecture/npm-semantics.md",
    "docs/testing/strategy.md",
    "docs/testing/fixtures.md",
    "docs/benchmarks/methodology.md",
    ".claude/skills/npm-lockfile-semantics/SKILL.md",
    ".claude/skills/sentrygraph-benchmark/SKILL.md",
    "backend/pyproject.toml",
    "backend/requirements/base.in",
    "backend/requirements/base.txt",
    "backend/requirements/dev.in",
    "backend/requirements/dev.txt",
    ".github/workflows/ci.yml",
]

REQUIRED_DIRS = ["backend", "frontend", "benchmark", "docs/decisions"]


@pytest.mark.parametrize("relative", REQUIRED_FILES)
def test_required_file_exists_and_is_non_empty(repo_root: Path, relative: str) -> None:
    path = repo_root / relative
    assert path.is_file(), f"missing required file: {relative}"
    assert path.stat().st_size > 0, f"required file is empty: {relative}"


@pytest.mark.parametrize("relative", REQUIRED_DIRS)
def test_required_directory_exists(repo_root: Path, relative: str) -> None:
    assert (repo_root / relative).is_dir(), f"missing required directory: {relative}"


def test_adrs_exist_and_are_numbered(repo_root: Path) -> None:
    adrs = sorted((repo_root / "docs" / "decisions").glob("ADR-*.md"))
    assert len(adrs) >= 10, f"expected the ratified ADR set, found {len(adrs)}"
    for adr in adrs:
        assert adr.stat().st_size > 0, f"empty ADR: {adr.name}"


def test_claude_md_encodes_the_hard_rules(repo_root: Path) -> None:
    """CLAUDE.md must carry the rules that protect correctness and credibility."""
    text = (repo_root / "CLAUDE.md").read_text(encoding="utf-8").lower()
    for required in [
        "never execute",
        "fail closed",
        "never fabricate",
        "docs/mvp.md",
        "docs/prd.md",
    ]:
        assert required in text, f"CLAUDE.md is missing the rule text: {required!r}"


def test_no_env_or_secret_files_are_present(repo_root: Path) -> None:
    """Nothing credential-shaped should exist in the tree."""
    suspicious = [
        p.relative_to(repo_root).as_posix()
        for pattern in ("**/.env", "**/.npmrc", "**/*.pem", "**/*.key")
        for p in repo_root.glob(pattern)
        if ".venv" not in p.parts and "node_modules" not in p.parts
    ]
    assert not suspicious, f"credential-shaped files present: {suspicious}"
