"""Safe acceptance of the two analyzed JSON files.

Only ``package.json`` and ``package-lock.json`` are ever accepted -- an
allowlist, not a denylist. Nothing here executes, spawns, or fetches anything.
"""

from __future__ import annotations

import json
from typing import Final

from sentrygraph.domain import InvalidProject, MalformedLockfile, ResourceLimitExceeded

__all__ = ["ALLOWED_FILENAMES", "decode_json_input", "require_allowed_filename"]

ALLOWED_FILENAMES: Final = frozenset({"package.json", "package-lock.json"})

#: Cap on JSON nesting, guarding against a stack-exhausting document.
_MAX_NESTING_DEPTH: Final = 100


def require_allowed_filename(filename: str | None, expected: str) -> None:
    """Reject any filename outside the two-file allowlist."""
    if filename is None:
        return
    base = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if base not in ALLOWED_FILENAMES or base != expected:
        raise InvalidProject(
            "only package.json and package-lock.json may be analyzed",
            detail={"expected": expected},
        )


def _check_depth(value: object, limit: int) -> None:
    """Iteratively bound nesting depth without recursing into the document."""
    stack: list[tuple[object, int]] = [(value, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > limit:
            raise ResourceLimitExceeded(
                "JSON input is nested more deeply than the configured limit",
                detail={"limit": limit},
            )
        if isinstance(node, dict):
            stack.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            stack.extend((child, depth + 1) for child in node)


def decode_json_input(raw: bytes, *, field: str, max_bytes: int) -> object:
    """Size-check, decode and depth-check one JSON input.

    The size cap is applied **before** parsing, so a hostile document never
    reaches the decoder.
    """
    if len(raw) > max_bytes:
        raise ResourceLimitExceeded(
            f"{field} exceeds the configured maximum input size",
            detail={"field": field, "size_bytes": len(raw), "limit_bytes": max_bytes},
        )
    if not raw.strip():
        raise MalformedLockfile(f"{field} is empty", detail={"field": field})
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MalformedLockfile(
            f"{field} is not valid UTF-8", detail={"field": field}
        ) from exc
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MalformedLockfile(
            f"{field} is not valid JSON",
            detail={"field": field, "line": exc.lineno, "column": exc.colno},
        ) from exc
    _check_depth(value, _MAX_NESTING_DEPTH)
    return value
