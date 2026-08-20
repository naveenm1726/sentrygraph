# ADR-0009 — Resource Limits as Configuration

- **Status:** Accepted (ratified 2026-08-20, ND-05)
- **Related:** ADR-0005, ADR-0006

## Context

PRD section 17 requires limiting parser resource consumption, archive size and
extracted file count. Implementing those as constants scattered through the
codebase makes them impossible to audit, impossible to tune per environment, and
easy to forget at a new call site.

## Decision

All analysis resource limits are **configuration fields** on a single settings
object (`backend/src/sentrygraph/config.py`), overridable by environment
variables using the `SENTRYGRAPH_` prefix.

| Field | Default | Purpose |
|---|---|---|
| `max_json_input_bytes` | 33 554 432 (32 MiB) | Cap on any single JSON input, checked **before** parsing |
| `max_package_entries` | 50 000 | Bounds lockfile entries, and therefore node count |
| `max_edge_count` | 200 000 | Bounds canonical graph edges |
| `max_dependency_depth` | 250 | Bounds traversal and pathological nesting |
| `max_analysis_seconds` | 60.0 | Wall-clock budget for one analysis |
| `max_retained_analyses` | 100 | In-memory store capacity (ADR-0005) |
| `analysis_ttl_seconds` | 3600.0 | Retention before eviction |

Rules:

- Every bounded loop, allocation and recursion in the analysis path draws its
  bound from this object. No new limit constant may be introduced inline.
- Exceeding a limit raises the corresponding typed error and aborts. A breached
  limit must **never** yield a partial graph presented as complete.
- The settings object is immutable and rejects unknown fields, so a mistyped
  environment variable fails loudly instead of being silently ignored.

**These defaults are conservative fail-closed starting values. They are NOT
performance targets and are NOT derived from measurement.** Phase 10 establishes
the measured baseline; targets are set in M5 (PRD section 8). They must not be
cited as capability claims.

## Consequences

- Limits are auditable in one file and tunable per environment without a code
  change.
- Foundation tests assert every required field exists, defaults are positive,
  non-positive values are rejected, and environment overrides work.
- Defaults will likely need revision once Phase 10 produces real measurements.
  Revising them is expected and is not an architectural change.

## Alternatives considered

- **Inline constants.** Rejected: unauditable and untunable.
- **Deriving limits from measurement now.** Rejected: no measurements exist yet,
  and inventing numbers would violate the no-unsupported-claims rule.
