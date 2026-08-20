# ADR-0006 — Ingestion Model and Security Boundaries

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0009, ADR-0010

## Context

PRD section 17 states that analyzed projects are untrusted and mandates ten
controls, headed by "do not execute arbitrary project code merely to inspect
dependencies". MVP section 8 mentions uploading a "project/archive", which
implies archive handling and its associated attack surface (zip bombs, path
traversal, symlink escape, hostile filenames).

Coupling archive hardening to graph correctness would let a security delay block
the correctness milestone.

## Decision

**Five invariants govern the M1 analysis path:**

1. **No execution.** Zero `subprocess`, `os.system`, `eval`, `exec` or dynamic
   import of analyzed content. Enforced statically by
   `backend/tests/foundation/test_security_invariants.py`.
2. **Two-file allowlist.** Only `package.json` and `package-lock.json` are ever
   opened from an analyzed project. This is an allowlist, not a denylist — it
   structurally prevents reading `.npmrc` (which can hold `_authToken`), `.env`,
   `.git/config` or credential files.
3. **No network.** The analysis path makes zero outbound requests. `resolved`
   URLs are inert data and are never fetched. Enforced by the same test.
4. **Every limit has a number and an error** (ADR-0009). No unbounded loop,
   allocation or recursion.
5. **Fail closed.** Anything unrecognized, unsupported or ambiguous produces a
   typed error, never a partial graph presented as complete.

**Ingestion shape:** the primary M1 path accepts the two JSON files directly.
ZIP archive support is a **separate, individually hardened, individually tested
mode** delivered in Phase 7, not a prerequisite for graph correctness.

When archive support lands it must: reject absolute paths and `..` segments;
re-verify the real path stays under the extraction root after each entry; refuse
symlinks, hardlinks and device entries; cap entry count, per-entry uncompressed
size, total uncompressed size and compression ratio; stream with a running total
rather than trusting declared header sizes; reject Windows reserved device names
and over-long paths; and never preserve permissions.

**Logging:** never log file contents, package descriptions or absolute host
paths. Log counts, durations and stable identifiers only.

## Consequences

- Graph correctness (Phases 3–6) is not blocked by archive hardening.
- Two of the five invariants are enforced by automated tests rather than review,
  so they cannot erode silently across milestones.
- Consumers must treat all package-derived strings as untrusted when rendering
  (homoglyph and RTL spoofing, HTML injection through graph labels).

## Alternatives considered

- **Archive-first ingestion.** Rejected: front-loads the largest security
  surface ahead of the correctness core.
- **Denylisting sensitive filenames.** Rejected: denylists fail open. The
  two-file allowlist cannot be bypassed by an unanticipated filename.
