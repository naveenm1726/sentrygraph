# ADR-0007 — Unsupported Project Shapes (Workspaces, Non-Registry Sources)

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0003, ADR-0008

## Context

Neither MVP.md nor PRD.md mentions npm workspaces, yet monorepos are common and
produce a structurally different lockfile. Measured during the audit:

```json
"node_modules/@probe/app-b": { "resolved": "packages/app-b", "link": true }
"packages/app-b":            { "name": "@probe/app-b", "version": "1.0.0", ... }
```

`link: true` entries have **no `version`**, **no `integrity`**, and a `resolved`
that is a relative filesystem path rather than a URL. The real manifest lives
under a separate top-level key outside `node_modules/`. A parser expecting
`version` would either crash or fabricate one.

Similarly, `git`, tarball-URL and `file:` dependencies do not carry registry
versions and would need identity rules M1 does not define.

## Decision

The following are **out of scope for M1** and are **detected and rejected** with
a typed `UnsupportedProject` error identifying what was found:

- npm workspaces / monorepos (`workspaces` key present, or any `link: true` entry)
- `git` dependencies
- tarball-URL dependencies
- `file:` dependencies

**Best-effort handling is explicitly prohibited.** No partial graph, no guessed
version, no "skip and continue".

## Consequences

- Some real-world projects cannot be analyzed by M1. Recorded prominently in
  `docs/limitations.md` and surfaced clearly in the UI.
- Detection must be reliable: a missed workspace project would produce a wrong
  graph, which is the outcome this decision exists to prevent. A workspace
  fixture is therefore mandatory (`docs/testing/fixtures.md`, F10).
- Adding workspace support later is a well-scoped feature rather than a
  correctness retrofit, because the rejection point is explicit.

## Alternatives considered

- **Best-effort workspace resolution.** Rejected by architectural review. A
  confidently wrong graph is worse than a refused one, and this project's entire
  value rests on the graph being trustworthy.
- **Silently ignoring `link: true` entries.** Rejected: produces a graph missing
  real dependency paths while appearing complete.
