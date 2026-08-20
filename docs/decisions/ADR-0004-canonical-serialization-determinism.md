# ADR-0004 — Canonical Serialization and Determinism

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0001, ADR-0002

## Context

MVP section 10 requires that identical input produce equivalent graph output,
and PRD section 8 lists determinism as a non-functional requirement. "Equivalent"
is hard to test; "byte-identical" is trivial to test.

Two realistic sources of non-determinism exist: reliance on dict or file key
ordering, and embedding run-specific values such as timestamps.

## Decision

The canonical graph document is serialized deterministically:

1. Instances sorted by `(ecosystem, name, version, install_path)`.
2. Edges sorted by `(source_id, target_id, scope, declared_name, declared_range)`.
3. JSON object keys sorted; fixed separators; `ensure_ascii=True`; UTF-8
   encoding; `\n` line endings.
4. **No timestamps, durations, hostnames, absolute paths, run identifiers or
   any other run-specific value appears anywhere in the canonical document.**
   Those belong to the analysis envelope that wraps the graph.
5. Output must not depend on input key order.

The target is **byte-identical output** for identical supported input.

Determinism is verified by three tests (see `docs/testing/strategy.md`):
repeated runs, key-order permutation of the input, and cross-process runs (which
catch hash-randomization dependence).

## Consequences

- Golden-file and snapshot testing become straightforward.
- Analysis metadata (timing, created-at, analysis id) must live in the envelope
  around the graph, not inside it. This constrains the Phase 8 API response
  shape and is a deliberate trade.
- Any future field added to the canonical document must be order-stable and
  run-independent.

## Alternatives considered

- **Semantic equivalence comparison.** Rejected: needs a bespoke comparator that
  itself needs testing, and it hides ordering bugs rather than surfacing them.
- **Embedding a generation timestamp for provenance.** Rejected: breaks
  determinism by construction. Provenance lives in the envelope.
