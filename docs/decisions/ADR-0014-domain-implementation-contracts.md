# ADR-0014 — Domain Model Implementation Contracts

- **Status:** Accepted (Phase 1, 2026-08-21)
- **Related:** ADR-0001, ADR-0002, ADR-0004, ADR-0007, ADR-0008, ADR-0009, ADR-0013

## Context

Implementing the ratified model in Phase 1 exposed several points where
`docs/architecture/graph-model.md` was under-specified or where a faithful
implementation needed a decision the contract did not make. Each is recorded
here rather than resolved silently in code.

**None of these changes the ratified model.** They make it precise.

## Decisions

### 1. Package name validation: the precise structural rule

graph-model section 2.1 says names containing "path separators" are rejected.
Taken literally that would reject every **scoped** name, since `@scope/name`
legitimately contains a forward slash.

The implemented rule is structural:

- an **unscoped** name contains no `/` and no `@`; or
- a **scoped** name is exactly `@scope/name` — one leading `@`, exactly one `/`,
  both parts non-empty, neither part containing `/` or `@`.

Rejected in all cases: backslashes, `:`, `.` and `..` path segments, control and
format characters (Unicode general category `C`, which covers U+202E and the
other bidirectional overrides), and leading or trailing whitespace.

Whitespace is **rejected, not stripped**: silently trimming would collapse two
different inputs into one value, which is the class of bug this model exists to
prevent.

`:` is excluded because it separates the ecosystem in `identity_key`; `@` is
excluded from versions for the same reason. Together these keep `identity_key`
parseable back apart on the first `:` and the last `@`.

### 2. `instance_id` does not include resolution context

The Phase 1 brief asked that the instance id incorporate "relevant resolution
context necessary to distinguish the instance". The ratified format is
`{identity_key}#{install_path}`, and it is kept unchanged, because in M1
**`install_path` *is* the distinguishing context**:

- `depth` and `parent_path` are functions of `install_path`;
- `install_path` is the lockfile's own map key and is therefore unique within a
  project;
- full peer-resolution sets are not reconstructed in M1 (a stated limitation),
  so they cannot distinguish anything yet.

Uniqueness is not left to that argument alone: `DependencyGraph` **rejects
duplicate `instance_id`s** with `GraphInvariantViolation`, so a collision fails
the build rather than silently merging two nodes.

If a future milestone reconstructs peer resolution sets and two instances can
share an install path, the id format must be revisited by a new ADR.

### 3. `edge_id` construction

graph-model section 4 says the edge id is "derived from the dedup key" without
saying how. A readable concatenation would be ambiguous, because
`declared_range` is arbitrary text.

```
edge_id = "edge:" + sha256(NUL.join(component.encode("utf-8")
                                    for component in dedup_key)).hexdigest()
```

The NUL separator is injective because every component is validated to contain
no control characters, and NUL is one. SHA-256 over a fixed byte encoding is
stable across processes, machines and `PYTHONHASHSEED`. The digest is **not
truncated**, so there is no engineered-collision surface.

### 4. Error taxonomy: two additions beyond PRD section 18

- **`GraphInvariantViolation`** — a dangling edge or duplicate instance means the
  *builder* is wrong, not the input. It **subclasses `InternalFailure`**, so it
  adds specificity for tests without adding a new public category.
- **`DomainValidationError`** — raised by the domain when a field value is
  invalid. Outer layers are expected to catch it and re-raise with input
  context; an ecosystem adapter should translate it into `MalformedLockfile`
  naming the offending entry, so a caller learns *which* input was bad.

`UnsupportedProject` is not an addition — it was already ratified by ADR-0007.

**Error `detail` accepts only primitive scalars and flat sequences of them.**
A `Path`, a mapping, or an arbitrary object is rejected with `TypeError`. This
is a deliberate barrier against leaking host filesystem paths or object `repr`
content into an API response (PRD section 17.6).

### 5. "Not calculated" is distinct from zero

Every `GraphMetrics` field and every `AppliedLimits` field is `int | None` (or
`float | None`), defaulting to `None`, meaning **not calculated** / **not
recorded**. `0` means "calculated, and the answer is zero".

`DependencyGraph` does **not** auto-populate metrics, even the trivially known
counts. Phase 5 computes them. A graph that has not been analyzed must not
present numbers as though it had.

### 6. Storage and derived shapes

- `instances` is stored as a **canonically ordered tuple**; `instances_by_id`
  exposes a read-only `MappingProxyType` view. graph-model section 6 called this
  an "ordered map"; a tuple plus a view satisfies that while staying hashable.
- **Ordering is applied at construction**, so insertion order cannot affect
  equality or serialization.
- `ecosystem` is a **derived property** reading `project.ecosystem` rather than a
  stored field, removing a redundant value that could disagree with the root.
  Every instance's ecosystem is validated to match.
- **Duplicate edges are rejected**, not silently deduplicated. Deduplication is
  the builder's responsibility; collapsing here would hide a builder bug.

### 7. `PackageMetadata.license_id`

The field graph-model calls `license` is implemented as `license_id`, because
`license` is injected into builtins by `site` and shadowing it in a dataclass is
a lint and readability hazard. Purely a naming choice; the semantics are
unchanged.

### 8. The root project's name is validated more leniently

The root is not a published registry package. Its name is checked only for
safety (non-blank, no control characters), not for registry name structure.
Private roots legitimately carry names such as `My App`, and rejecting those
would refuse a project we can analyze perfectly well.

### 9. `SourceKind` is permissive in the domain; policy lives in the adapter

All source kinds (`registry`, `git`, `tarball`, `file`, `link`) are
representable so an adapter can **name** what it found when refusing it. The
ADR-0007 restriction to `registry` is enforced by the ecosystem adapter in
Phase 3, not by the domain. The domain represents; the adapter enforces policy.

## Consequences

- The contract is now precise enough that two implementers would produce the
  same identifiers.
- `docs/architecture/graph-model.md` is updated to match, so documentation and
  code agree.
- Point 2 carries a named revisit trigger rather than being permanent.

## Alternatives considered

- **Including resolution context in `instance_id`.** Rejected: it would change a
  ratified format for no gain in M1, and would make ids substantially less
  readable — working against the explainability the readable id was chosen for.
- **Case-folding names.** Rejected in ADR-0001, restated here: it would merge
  distinct legacy packages.
- **Silently deduplicating edges in the graph.** Rejected: it hides builder bugs
  and conflicts with the "never silently collapse" rule.
