# Test Fixtures

**Location:** `backend/tests/fixtures/npm/`
**Status:** specified in Phase 0, generated in Phase 2.
**Governing decision:** ADR-0011.

---

## 1. Rules

1. Fixtures are **committed static files**. They are never generated at test
   time.
2. **Tests and CI must never require network access.**
3. Each fixture ships with an **expectation file** derived from the trusted npm
   fixture-generation oracle, not hand-written from our own assumptions.
4. Fixtures are reviewed once, on introduction. A fixture must not change
   silently underneath a test.
5. Fixtures are small enough to read, except the deliberate large-tree case.

---

## 2. Generating a fixture (developer workflow, requires network)

```bash
npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ls --all --json --package-lock-only > expected-tree.json
```

`--package-lock-only` resolves metadata and writes a lockfile without
downloading tarballs, without creating `node_modules`, and without running
install scripts.

**Terminology:** this is the *trusted npm fixture-generation oracle*. Do not
describe it as "offline" — it contacts the public registry. What is network-free
is the shipped runtime and CI test execution.

---

## 3. Fixture layout

```
backend/tests/fixtures/npm/<fixture-id>/
    package.json           input manifest
    package-lock.json      input lockfile
    expected-tree.json     npm oracle output (where applicable)
    expected-graph.json    canonical graph golden file (added in Phase 5)
    README.md              what this fixture proves, and its provenance
```

---

## 4. Minimum fixture corpus

The seven scenarios MVP section 9 requires, plus five the initial audit proved
are necessary.

| # | Fixture | Must verify |
|---|---|---|
| **F1** | simple direct dependencies | root node exists; one edge per declared dependency; resolved versions match the lockfile exactly; no phantom nodes |
| **F2** | multi-level transitive chain (`app -> A -> B -> C`) | full path preserved; depth correct; every intermediate present; path traversal from root reaches the leaf |
| **F3** | duplicate versions (the `debug` case) | `debug@4.4.3` and `debug@2.6.9` are distinct; the four `2.6.9` install paths are **distinct instances** (ADR-0001); each edge points at the correct version per the scope walk |
| **F4** | missing / incomplete metadata | absent fields reported as explicitly unknown; nothing invented; analysis still succeeds |
| **F5** | large dependency tree | completes within the configured budget; deterministic; metrics correct; memory bounded |
| **F6** | malformed lockfile (truncated JSON, wrong types, missing `packages`) | typed `MalformedLockfile` error; **no partial graph** |
| **F7** | unsupported version (`lockfileVersion` 1, 0, 4, `"3"`, absent) | typed `UnsupportedLockfileVersion` naming the version found and the supported set |
| **F8** | repeated identical input | byte-identical canonical output across runs |
| **F9** | **alias** (`npm:lodash@...`) | identity is `lodash`, **not** the alias name; alias retained on the edge; correct in both v3 and v2 encodings |
| **F10** | **workspace / monorepo** | typed `UnsupportedProject` error; never a crash, never a fabricated version, never a partial graph (ADR-0007) |
| **F11** | **cyclic graph** | depth, path and metric algorithms terminate; the cycle is reported, not hidden |
| **F12** | **platform-conditional optional** (`fsevents`, `os: ["darwin"]`) | marked platform-conditional; not reported as installed |

F3, F9, F10 and F12 exist because the audit measured these cases in real npm
output. F11 is a known npm behaviour not reproduced during the audit and must be
constructed deliberately.

---

## 5. Fixtures still to construct

These npm semantics were **not** reproduced during the audit. Each is a Phase 2
task, and none may be coded against as an assumption:

- cycles (F11)
- `overrides` / `resolutions` forcing versions away from declared ranges
- bundled dependencies (`inBundle`)
- deep v1-style nesting (relevant to rejection behaviour, not parsing)

---

## 6. Provenance

Every fixture's `README.md` records the npm and Node versions used to generate
it and the date. Two fixtures already exist in draft from the initial audit
(a duplicate-version/alias probe and a workspace probe, generated with npm
11.6.2 / Node v24.12.0) and are promoted into the corpus in Phase 2.
