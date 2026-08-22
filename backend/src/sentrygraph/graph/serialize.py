"""Deterministic canonical serialization (ADR-0004).

Identical supported input must produce byte-identical output. Ordering is
applied by the domain model at construction; this module fixes the JSON
encoding so nothing else can vary.
"""

from __future__ import annotations

import json

from sentrygraph.domain import DependencyGraph

__all__ = ["to_canonical_json"]


def to_canonical_json(graph: DependencyGraph) -> str:
    """Serialize a graph to canonical JSON.

    Keys sorted, separators fixed, ``ensure_ascii=True`` so the output is pure
    ASCII on every platform. Contains no timestamps, durations, hostnames,
    absolute paths or run identifiers -- those live in the analysis envelope.
    """
    return json.dumps(
        graph.to_canonical_data(),
        sort_keys=True,
        ensure_ascii=True,
        separators=(",", ":"),
    )
