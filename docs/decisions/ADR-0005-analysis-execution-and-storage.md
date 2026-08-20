# ADR-0005 — Analysis Execution Model and Result Storage

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0009, ADR-0012

## Context

MVP section 7 specifies `POST /api/projects/analyze` returning "an analysis
identifier/status" — an asynchronous-looking contract — while MVP section 11
describes an interactive submit-and-inspect flow. PRD section 11 gives `Project`
an `analysis_status` field and a `created_at`, implying stored state, but no
document requires a database.

## Decision

**Execution:** M1 analysis runs **synchronously** inside the request.

**Contract:** the API nevertheless exposes the **asynchronous-shaped contract**
from MVP section 7 — `POST /analyze` returns an `analysis_id` plus a `status`,
and results are retrieved through `GET /api/projects/{id}...`.

**Storage:** an **in-memory store with TTL eviction**. No database in M1.
Capacity and lifetime are governed by `max_retained_analyses` and
`analysis_ttl_seconds` (ADR-0009).

## Consequences

- Moving to background execution in M2+ requires no API contract change, because
  clients already poll for status.
- Analysis results **do not survive a process restart**. Acceptable for a local
  single-user MVP (ADR-0012); recorded in `docs/limitations.md`.
- The synchronous path must be bounded by `max_analysis_seconds` so a large or
  hostile project cannot occupy a worker indefinitely.
- Horizontal scaling is not possible while the store is in-process. This is a
  known, accepted M1 constraint, not an oversight.

## Alternatives considered

- **Fully synchronous contract** (return the graph directly from `POST`).
  Rejected: contradicts MVP section 7 and would force a breaking API change
  later.
- **Task queue in M1.** Rejected: infrastructure that buys nothing while
  analysis is fast and single-user, and it would compete with correctness work.
- **SQLite persistence.** Rejected for M1 as unrequired scope; revisit at M2 when
  enrichment results become expensive to recompute.
