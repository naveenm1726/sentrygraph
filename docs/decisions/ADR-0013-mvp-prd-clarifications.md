# ADR-0013 — Clarifications Reconciling Ratified Decisions with MVP.md and PRD.md

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0001, ADR-0003, ADR-0005, ADR-0006, ADR-0007, ADR-0008, ADR-0012

## Context

`docs/MVP.md` and `docs/PRD.md` are the authoritative product specification and
**have not been modified**. The initial audit found several places where those
documents are silent, ambiguous, or use a term that the ratified architecture
refines. Recording the reconciliation here keeps the authoritative documents
untouched while removing the ambiguity for implementers.

**None of these changes product scope.** Anything that would change scope is
listed in section 3 as requiring explicit product approval.

## Decision — clarifications

### 1. "Supported lockfile formats" (MVP section 2)

MVP requires parsing "supported" formats without defining the set. Defined by
ADR-0003: **v3 and v2 supported, v1 explicitly unsupported.** This also supplies
the "invalid/unsupported lockfile" scenario required by MVP section 9.6.

### 2. `PackageNode` maps to `PackageInstance` (MVP section 5, PRD section 11)

Where the authoritative documents say `PackageNode`, the implementation provides
the two-level model of ADR-0001. Graph nodes are `PackageInstance`s;
`PackageIdentity` is the aggregation key. This strengthens, and does not weaken,
MVP section 5's requirement that distinct resolved versions stay distinct.

### 3. `is_direct` is derived, and direct/transitive sets overlap

MVP section 5 lists `is_direct` as a node field. A package can be **both**
directly declared and transitively required, so a stored boolean would be
ambiguous. It is therefore **derived**: "has an inbound edge from the project
node".

Consequently the MVP section 8 overview counters for direct and transitive
dependencies describe **overlapping sets**; their sizes do not sum to the total
package count. The UI must label them accordingly. A `direct + transitive =
total` presentation would be incorrect.

### 4. `source` becomes structured (MVP section 5, PRD section 11)

The undefined `source` string is replaced by `SourceRef {kind, reference}` per
ADR-0008. M1 supports `kind = registry` only; the reference is inert and is
never fetched.

### 5. Project ingestion shape (MVP section 8)

MVP section 8 says "Upload supported project/archive". The M1 primary path
accepts `package.json` and `package-lock.json` directly; ZIP archive support is a
separately hardened Phase 7 mode (ADR-0006). This sequences security work; it
does not remove archive support from M1.

### 6. Analysis lifecycle fields live in the envelope (PRD section 11)

`analysis_status` and `created_at` are run-specific and must not appear inside
the canonical graph document, which is required to be byte-deterministic
(ADR-0004). They live in the analysis envelope that wraps the graph, stored
in-memory with TTL (ADR-0005).

### 7. Project shapes the documents do not mention

npm workspaces, and `git` / tarball / `file:` dependencies, appear in neither
document. They are **detected and rejected** with typed errors (ADR-0007) rather
than handled best-effort.

### 8. Authentication (PRD section 17.9)

PRD requires authentication and authorization for private results; MVP does not
list it. M1 is a local single-user MVP with no authentication, and must not be
hosted multi-user until the controls in ADR-0012 exist.

## 3. Items that would change product scope — NOT decided here

These require explicit product approval and are **not** treated as settled:

- Adding lockfile v1 support to M1.
- Adding npm workspace support to M1.
- Adding a second ecosystem to M1.
- Any change to the MVP section 10 acceptance criteria.

## Consequences

- `docs/MVP.md` and `docs/PRD.md` remain unmodified and authoritative.
- Implementers have one place to look when a spec sentence is ambiguous.
- Each clarification is traceable to the ADR that decided it.
