# ADR-0008 — Structured Source Representation

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0006, ADR-0007

## Context

MVP section 5 and PRD section 11 both list a `source` field on `Project` and
`PackageNode` without defining its semantics. An untyped string would end up
holding registry URLs, filesystem paths and git refs interchangeably, and any
consumer wanting to branch on the kind would have to parse it heuristically.

There is also a security dimension: a `source` string that looks like a URL
invites a future contributor to fetch it.

## Decision

Replace the ambiguous string with a structured value:

```
SourceRef:
    kind       enum: registry | git | tarball | file | link
    reference  string or None
```

For M1:

- **`registry` is the only supported kind.** All others are detected and
  rejected (ADR-0007).
- `reference` is **inert metadata** — typically the lockfile's `resolved` value.
- **The reference is never fetched and never followed.** No network request is
  made from the analysis path (ADR-0006).

## Consequences

- Consumers branch on a typed enum rather than parsing a string.
- The "never fetch" rule is attached to the type definition itself, where a
  future contributor will see it.
- Adding `git` or `file` support later means extending an enum and defining
  identity rules for that kind, not reinterpreting an existing string.
- `integrity` is captured verbatim but **not verified** in M1, since
  verification would require fetching the tarball.

## Alternatives considered

- **Keep a free-form `source` string.** Rejected: ambiguous, unparseable, and it
  puts no barrier in front of a future fetch.
- **Omit `source` in M1.** Rejected: both authoritative documents require it, and
  M2 vulnerability matching needs to know a package came from the public
  registry.
