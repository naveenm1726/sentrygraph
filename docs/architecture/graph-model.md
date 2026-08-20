# Canonical Graph Model

**Status:** Ratified for M1. Specified in Phase 0; implemented in Phase 1 and Phase 5.
**Governing decisions:** ADR-0001 (identity/instance), ADR-0002 (edge semantics), ADR-0004 (serialization), ADR-0008 (source representation).

> This document is the contract. Code that disagrees with it is wrong.
> Changing a contract here requires a new ADR, not an edit in passing.

---

## 1. Why two levels

An earlier proposal used a single node identity of `(ecosystem, name, version)`.
**That was corrected during architectural review and is not the model.**

The reason is empirical. In a real lockfile generated during the initial audit
(`express@4.18.2` plus four other direct dependencies), the package `debug@2.6.9`
was installed at **four distinct paths**:

```
node_modules/body-parser/node_modules/debug    -> 2.6.9
node_modules/express/node_modules/debug        -> 2.6.9
node_modules/finalhandler/node_modules/debug   -> 2.6.9
node_modules/send/node_modules/debug           -> 2.6.9
node_modules/debug                             -> 4.4.3
```

Collapsing the four `2.6.9` copies into one node discards which dependent
actually reaches which installed copy. That information is exactly what M2+
needs to answer "where does this risky package enter the application?" — the
central product question (PRD section 3).

So the model has **two levels**:

| Level | Purpose | Cardinality |
|---|---|---|
| **PackageIdentity** | What the package *is*. Aggregation and analytics. | One per `name@version` |
| **PackageInstance** | Where the package *is installed* and in what context. **Graph nodes are instances.** | One per install path |

**Rule: never collapse two instances merely because they share a
PackageIdentity.** Aggregation happens in derived views, never in the graph.

---

## 2. PackageIdentity

Value object. Answers "which package and version is this?"

| Field | Type | Required | Notes |
|---|---|---|---|
| `ecosystem` | `str` | yes | `"npm"` for all of M1. |
| `name` | `str` | yes | **Normalized** package name. Scoped names keep their scope: `@scope/name`. |
| `version` | `str` | yes | Exact resolved version, verbatim from the lockfile. Never a range. |

**Derived:** `identity_key = "{ecosystem}:{name}@{version}"` — e.g. `npm:debug@2.6.9`.

### 2.1 Name normalization (decided, with rationale)

Normalization is **Unicode NFC only**. Names are **NOT case-folded**.

Case-folding looks harmless but is wrong: the npm registry rejects *new*
uppercase names, yet legacy packages with uppercase names still exist and are
distinct entities. Lowercasing them would merge two different packages — a
correctness failure of exactly the kind this model exists to prevent.

Names are additionally **validated** and rejected if they contain control
characters, bidirectional-override characters, or path separators. That is a
security control (homoglyph and RTL spoofing, plus defence in depth against a
name reaching a filesystem path), not cosmetic.

### 2.2 Aliases do not change identity

For `"aliased-lodash": "npm:lodash@^4.17.21"` the lockfile records:

```json
"node_modules/aliased-lodash": { "name": "lodash", "version": "4.18.1" }
```

The identity is **`npm:lodash@4.18.1`**. `aliased-lodash` is not a package; it
is the *name the dependent used to request it*, and it belongs on the edge
(section 4). A parser that derives identity from the install-path basename
invents a package that does not exist — and in M2 that becomes a silent
vulnerability false-negative.

---

## 3. PackageInstance — the graph node

Answers "which installed copy is this, and in what context?"

| Field | Type | Required | Notes |
|---|---|---|---|
| `instance_id` | `str` | yes | See 3.1. |
| `identity` | `PackageIdentity` | yes | |
| `install_path` | `str` | yes | Lockfile key, POSIX separators, e.g. `node_modules/express/node_modules/debug`. |
| `scope_flags` | `ScopeFlags` | yes | `dev`, `optional`, `dev_optional`, `peer` — as recorded on the lockfile entry. |
| `source` | `SourceRef` | yes | See 3.2. |
| `resolution_context` | `ResolutionContext` | yes | See 3.3. |
| `metadata` | `PackageMetadata` | yes | Inert, never fetched. See 3.4. |
| `metadata_availability` | enum | yes | `known` / `absent_from_source` / `requires_network_enrichment`. |

`is_direct` is **not stored**. It is derived: an instance is direct if and only
if an edge exists from the project node to it. See section 7.1 for why.

### 3.1 instance_id

```
instance_id = "{ecosystem}:{name}@{version}#{install_path}"
```

Example: `npm:debug@2.6.9#node_modules/express/node_modules/debug`

Human-readable on purpose: instance ids appear in API responses, dependency
paths and error messages, and explainability (PRD section 4) is easier to
deliver when the identifier is legible. Uniqueness holds because `install_path`
is the lockfile's own map key and is unique within a project.

### 3.2 SourceRef (ADR-0008, replaces the ambiguous `source` string)

| Field | Type | Notes |
|---|---|---|
| `kind` | enum | M1 supports `registry` only. `git`, `tarball`, `file`, `link` are **detected and rejected** (ADR-0007). |
| `reference` | `str` or `None` | Inert metadata, e.g. the `resolved` URL. **Never fetched, never followed.** |

### 3.3 ResolutionContext

Captures why *this* instance is distinct from another instance of the same
identity.

| Field | Type | M1 behaviour |
|---|---|---|
| `depth` | `int` | Number of `node_modules` segments in `install_path`. |
| `parent_path` | `str` or `None` | Install path of the enclosing package, or `None` at the root scope. |
| `is_peer_installed` | `bool` | From the entry's `peer` flag. |
| `peer_resolutions` | mapping or `None` | **M1 populates this only when the lockfile states it.** Full peer-set reconstruction is deferred; the field exists so adding it later is not a schema break. |

**Stated limitation:** M1 distinguishes instances by installation path and the
recorded flags. It does not reconstruct the complete peer-resolution set that
npm used. Recorded in `docs/limitations.md`.

### 3.4 PackageMetadata

Inert facts copied from the lockfile entry, never fetched: `license`, `engines`,
`os`, `cpu`, `deprecated`, `has_install_script`, `integrity`, `is_bundled`.

`has_install_script` is captured in M1 although nothing acts on it — it is a
supply-chain signal M2+ will want, and it costs nothing to preserve now.

**Absent metadata is marked absent. It is never inferred, defaulted or
invented** (MVP section 6.4). Publish dates, repository URLs and maintainers are
**not present in the lockfile** and are therefore `requires_network_enrichment`.

---

## 4. DependencyEdge

Edges connect **instances**, never identities.

| Field | Type | Required | Notes |
|---|---|---|---|
| `edge_id` | `str` | yes | Derived from the dedup key (4.1). |
| `source_id` | `str` | yes | `instance_id` of the dependent, or the project node id. |
| `target_id` | `str` | yes | `instance_id` of the resolved dependency. |
| `relationship` | enum | yes | `depends_on` (the only M1 value). |
| `declared_name` | `str` | yes | The key **as written** by the dependent — the alias name when aliased. |
| `declared_range` | `str` | yes | The specifier **as written**, e.g. `~1.3.8`. Never the resolved version. |
| `scope` | enum | yes | `prod` / `dev` / `optional` / `peer` / `dev_optional`. |
| `alias` | `AliasInfo` or `None` | no | `{requested_name, resolved_name}` when `declared_name` differs from `identity.name`. |
| `resolution_path` | `list[str]` | yes | Directories examined by the scope walk, ending at the resolved path. Explainability evidence. |

### 4.1 Edge deduplication key

```
(source_id, target_id, scope, declared_name, declared_range)
```

**Every component is load-bearing:**

- `scope` — a package may legitimately declare the same dependency in both
  `peerDependencies` and `devDependencies`. These are *different relationships*
  and collapsing them loses the peer requirement.
- `declared_name` — one dependent can require the same target under two
  different aliases.
- `declared_range` — differing ranges that happen to resolve to the same
  instance are different constraints, and M4 compatibility analysis needs both.

Dropping any component risks silently merging semantically distinct
relationships, which the architectural review explicitly prohibited.

---

## 5. ProjectNode (the root)

MVP section 5 requires the analyzed project to be represented explicitly so
paths trace from project to package.

| Field | Type | Notes |
|---|---|---|
| `node_id` | `str` | Constant `project:root` for M1 (single-project analysis). |
| `kind` | enum | `project`, distinguishing it from `package_instance`. |
| `name` | `str` or `None` | From the root manifest; `None` if absent. |
| `version` | `str` or `None` | From the root manifest; `None` if absent. |
| `ecosystem` | `str` | `npm`. |
| `declared` | `DeclaredDependencies` | The root's `dependencies`, `devDependencies`, `optionalDependencies` and `peerDependencies` maps, verbatim. |

Graph nodes are therefore `ProjectNode | PackageInstance`, discriminated by `kind`.

---

## 6. DependencyGraph

| Field | Type | Notes |
|---|---|---|
| `schema_version` | `str` | Canonical-format version. Bumping it is a breaking change. |
| `ecosystem` | `str` | `npm`. |
| `project` | `ProjectNode` | The root. |
| `instances` | ordered map | `instance_id -> PackageInstance`, canonically ordered. |
| `edges` | ordered list | Canonically ordered. |
| `metrics` | `GraphMetrics` | Section 7. |
| `limits` | `AppliedLimits` | The limit values in force for this analysis (ADR-0009). |

**The graph is immutable once built.** The builder is the only construction
path. Enrichment layers (M2+) attach data through overlays keyed by
`instance_id`; they never mutate the graph and never widen these types.

---

## 7. Derived views and metrics

### 7.1 Direct / transitive — an overlapping-set warning

`is_direct` is derived as "has an inbound edge from the project node".

A package can be **both** directly declared and transitively required. The
direct and transitive sets therefore **overlap, and their sizes do not sum to
the total**. The MVP section 8 overview must label them accordingly rather than
implying a partition. UI copy asserting `direct + transitive = total` is wrong.
Recorded in `docs/limitations.md`.

### 7.2 GraphMetrics

`instance_count`, `edge_count`, `identity_count` (distinct `name@version`),
`distinct_package_names`, `duplicate_version_count` (names resolved at more than
one version), `max_depth`, `cycle_count`, `direct_count`, `transitive_count`,
`both_direct_and_transitive_count`.

**All depth and path computations must be cycle-safe.** npm graphs can contain
cycles; a naive traversal will not terminate.

### 7.3 Identity aggregation view

`identity_key -> [instance_id, ...]` — the supported way to ask identity-level
questions ("every place `lodash@4.18.1` is installed") without collapsing the
graph.

---

## 8. Canonical serialization and determinism

Required by MVP section 10: identical supported input produces equivalent
output. The implementation target is **byte-identical**.

1. Instances sorted by `(ecosystem, name, version, install_path)`.
2. Edges sorted by `(source_id, target_id, scope, declared_name, declared_range)`.
3. JSON object keys sorted; fixed separators; `ensure_ascii=True`; UTF-8; `\n` line endings.
4. **No timestamps, durations, hostnames, absolute paths or run identifiers
   anywhere in the canonical document.** Those belong to the analysis envelope
   that wraps the graph, never to the graph itself. A timestamp inside the
   canonical form would break determinism by construction.
5. Output must not depend on dict insertion order or on the input file's key
   order. Both are covered by tests (`docs/testing/strategy.md`).

---

## 9. Extension points for later milestones

| Milestone | Attaches | Mechanism |
|---|---|---|
| M2 vulnerability | findings per instance | overlay keyed by `instance_id` |
| M3 risk | scores, contributing factors | overlay plus graph-derived context |
| M4 remediation | upgrade candidates | overlay referencing edges and ranges |

**No enrichment field may be added to `PackageInstance` or `DependencyEdge` —
not even as an optional field defaulting to `None`.** That is the concrete
mechanism preventing later layers from redefining the canonical graph
(PRD section 21).
