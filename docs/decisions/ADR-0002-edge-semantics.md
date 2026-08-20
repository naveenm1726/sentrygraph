# ADR-0002 — Dependency Edge Semantics

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0001, ADR-0004

## Context

MVP section 5 requires edges carrying `source_node`, `target_node`,
`relationship` and `dependency_context`, preserving both direct and transitive
relationships.

Architectural review added a stronger requirement: edge identity and
deduplication must retain enough instance and context information that **two
semantically distinct dependency relationships cannot be accidentally
collapsed**.

Two npm facts make this non-trivial:

1. A package may declare the same dependency in more than one scope — for
   example in both `peerDependencies` and `devDependencies`. These are different
   relationships.
2. A dependent may require the same target under two different aliases, or
   under two different version ranges that happen to resolve to the same
   installed instance.

## Decision

Edges connect **`PackageInstance`s** (or the project node to an instance), never
`PackageIdentity`s.

An edge carries:

| Field | Meaning |
|---|---|
| `source_id`, `target_id` | instance ids (source may be `project:root`) |
| `relationship` | `depends_on` — the only M1 value |
| `declared_name` | the key **as written** by the dependent (the alias name when aliased) |
| `declared_range` | the specifier **as written**, never the resolved version |
| `scope` | `prod` / `dev` / `optional` / `peer` / `dev_optional` |
| `alias` | `{requested_name, resolved_name}` when the declared name differs from the identity name |
| `resolution_path` | directories examined by the scope walk, ending at the resolved path |

**Deduplication key:**

```
(source_id, target_id, scope, declared_name, declared_range)
```

Every component is load-bearing. Removing `scope` merges peer and dev
requirements; removing `declared_name` merges two aliases; removing
`declared_range` merges two different constraints that M4 compatibility analysis
needs to tell apart.

## Consequences

- Two edges may connect the same pair of instances when the relationships are
  genuinely different. This is correct, and consumers must not assume at most
  one edge per node pair.
- `resolution_path` gives every edge traceable evidence, satisfying the
  explainability principle (PRD section 4).
- Retaining `declared_range` supplies M4 with the raw constraint data it needs
  without a re-parse of the lockfile.

## Alternatives considered

- **Dedup on `(source, target)` only.** Rejected: silently merges distinct
  relationships, which review explicitly prohibited.
- **Edges between identities.** Rejected: inconsistent with ADR-0001 and unable
  to express which installed copy a dependent actually reaches.
