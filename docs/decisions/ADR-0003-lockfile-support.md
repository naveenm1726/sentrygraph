# ADR-0003 — Supported package-lock.json Versions

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0007, ADR-0013

## Context

MVP section 2 requires parsing "supported lockfile formats" but never defines
the supported set, while MVP section 9.6 and PRD section 18 both require an
explicit "unsupported lockfile version" error. The supported set had to be
defined.

Measured during the audit (npm 11.6.2):

```
v1: name, version, lockfileVersion, requires, dependencies
v2: name, version, lockfileVersion, requires, packages, dependencies
v3: name, version, lockfileVersion, requires, packages
```

- v3 is a flat map keyed by install path. npm 11 emits it by default.
- v2 contains **both** a v3-style `packages` map and a v1-style recursive
  `dependencies` tree — two representations that can disagree.
- v1 is a fundamentally different structure: a recursive tree, with aliases
  encoded as `"version": "npm:lodash@4.18.1"` rather than a `name` field.

## Decision

- **v3: supported.**
- **v2: supported.** The `packages` map is **authoritative**; the legacy
  `dependencies` mirror is ignored entirely.
- **v1: explicitly unsupported.** Detected and rejected with a typed
  `UnsupportedLockfileVersion` error naming the version found and the supported
  set.
- Any other value, a non-integer value, or an absent `lockfileVersion` is
  likewise rejected with the same typed error.

## Consequences

- v2 and v3 share one parsing code path, eliminating the entire class of
  "the two representations disagree" bugs.
- Supporting v1 would roughly double parser surface — a recursive tree walk plus
  a second alias encoding — for a format npm has not emitted by default since
  npm 6. Deferred, not refused permanently.
- This supplies the negative scenario MVP section 9.6 requires: the unsupported
  lockfile benchmark case is a real, deliberate behaviour rather than a gap.
- Must be recorded in `docs/limitations.md` (it is).

## Alternatives considered

- **Support v1 in M1.** Rejected: significant parser surface for a legacy format,
  competing directly with resolution correctness for engineering attention.
- **Best-effort v1 parsing.** Rejected outright: a wrong graph is worse than a
  refused one. This is the same principle as ADR-0007.
