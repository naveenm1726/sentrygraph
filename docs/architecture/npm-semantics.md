# npm Lockfile and Resolution Semantics

**Status:** Reference. Findings are empirical unless marked otherwise.
**Provenance:** Measured during the SENTRYGRAPH initial audit using npm 11.6.2 /
Node v24.12.0, via `npm install --package-lock-only --ignore-scripts` against the
public registry. That command resolves metadata and writes a lockfile; it does
not download package tarballs, does not create `node_modules`, and does not run
install scripts.

> Everything here describes what the **parser must handle**. It is the reason
> the resolver is its own module and its own implementation phase.

---

## 1. Supported versions (ADR-0003)

| Version | Structure | M1 |
|---|---|---|
| **v3** | `packages` map only, keyed by install path | **Supported** |
| **v2** | Both a `packages` map *and* a legacy `dependencies` tree | **Supported** — `packages` is authoritative, the legacy mirror is ignored |
| v1 | Recursive `dependencies` tree only | **Explicitly unsupported** — typed error |

Verified top-level keys:

```
v1: name, version, lockfileVersion, requires, dependencies
v2: name, version, lockfileVersion, requires, packages, dependencies
v3: name, version, lockfileVersion, requires, packages
```

npm 11.6.2 emits **v3** by default.

v2 carries two independent representations of the same tree that **can
disagree**. Reading only `packages` removes that whole class of divergence bug
and means v2 and v3 share one code path.

---

## 2. The `packages` map

Keys are **installation paths**, not package names. The root project is the
empty-string key:

```json
"": {
  "name": "lockprobe",
  "version": "1.0.0",
  "dependencies":         { "express": "4.18.2", "debug": "^4.3.4", ... },
  "devDependencies":      { "rimraf": "^3.0.2" },
  "optionalDependencies": { "fsevents": "^2.3.2" },
  "peerDependencies":     { "react": "^18.0.0" }
}
```

The root entry is the only entry with **no `resolved` and no `integrity`**
(measured: 105 of 106 entries had both).

Field frequency across a real 106-entry lockfile:

```
version:106  resolved:105  integrity:105  license:105  engines:74
dependencies:49  funding:17  dev:11  deprecated:3  bin:3  name:2
optionalDependencies:2  devDependencies:1  peerDependencies:1
peerDependenciesMeta:1  hasInstallScript:1  optional:1  os:1  peer:1
```

---

## 3. Edges are not stored — they must be computed

**This is the single most important finding.**

An entry's `dependencies` field holds **declared semver ranges**, not resolved
links:

```json
"node_modules/express": {
  "version": "4.18.2",
  "dependencies": { "debug": "2.6.9", "accepts": "~1.3.8", ... }
}
```

To resolve `express -> debug` you must reimplement Node's lookup: starting from
the dependent's path, test `<path>/node_modules/<name>`; if absent, strip the
innermost `node_modules/<pkg>` segment and repeat, up to the root.

### 3.1 Measured cost of getting this wrong

Both strategies were implemented and compared over the same real lockfile:

```
total declared dependency edges                     : 164
edges where "assume hoisted" gives the WRONG target :   8   (4.9%)
edges that are unresolvable                         :   0
```

Concrete divergences:

```
node_modules/express -> debug
   naive   -> node_modules/debug @4.4.3                       WRONG
   correct -> node_modules/express/node_modules/debug @2.6.9

node_modules/express/node_modules/debug -> ms
   naive   -> node_modules/ms @2.1.3                          WRONG
   correct -> node_modules/express/node_modules/ms @2.0.0
```

On a **five-dependency** project a naive parser misattributes about 5% of all
edges, pointing them at the wrong *version* of a real package. It does not
crash and it does not warn.

### 3.2 Required resolver behaviour

Resolution must be **total**: every declared dependency either resolves to
exactly one entry, or raises a typed error. Silently dropping an unresolvable
dependency is forbidden (PRD section 18).

---

## 4. Aliases — two incompatible encodings

`"aliased-lodash": "npm:lodash@^4.17.21"` produces:

**v3** — real identity in a `name` field:

```json
"node_modules/aliased-lodash": { "name": "lodash", "version": "4.18.1" }
```

**v1/v2 legacy tree** — real identity encoded inside `version`:

```json
"aliased-lodash": { "version": "npm:lodash@4.18.1" }
```

Two hazards:

1. Deriving the package name from the path basename **invents a package that
   does not exist** (`aliased-lodash`). In M2 that is a silent vulnerability
   false-negative.
2. Detection logic differs per lockfile version. In v3 the signal is a `name`
   field that differs from the path basename — confirmed by the field-frequency
   table above, where `name` appears exactly twice: once on the root and once on
   the aliased entry.

The alias name belongs on the **edge** (`declared_name` / `alias`), never on the
identity. See `graph-model.md` section 2.2.

---

## 5. Workspaces / monorepos — out of scope for M1 (ADR-0007)

A root with `"workspaces": ["packages/*"]` produces:

```json
"":                          { "name": "ws-root", "workspaces": ["packages/*"] }
"node_modules/@probe/app-b": { "resolved": "packages/app-b", "link": true }
"node_modules/@probe/lib-a": { "resolved": "packages/lib-a", "link": true }
"packages/app-b":            { "name": "@probe/app-b", "version": "1.0.0",
                               "dependencies": { "@probe/lib-a": "^1.0.0", "ms": "^2.1.3" } }
"packages/lib-a":            { "name": "@probe/lib-a", "version": "1.0.0", ... }
```

Hazards: `link: true` entries have **no `version`**, **no `integrity`**, and a
`resolved` that is a **relative filesystem path, not a URL**. The real manifest
lives under a separate top-level key that is not under `node_modules/` at all.

M1 **detects and rejects** workspace projects with a typed unsupported-project
error. Best-effort workspace resolution is explicitly prohibited: a wrong graph
is worse than a refused one.

---

## 6. Dependency scope

Observed as booleans on entries: `dev`, `optional`, `peer`. npm additionally
uses `devOptional` for packages reachable through both a dev path and an
optional path. `peerDependenciesMeta` marks optional peers.

**"Is this a production dependency?" is a reachability question over the graph,
not a field lookup.** Answering it from the flag alone is wrong for
`devOptional` and for anything reachable through more than one scope.

`fsevents` carried `"os": ["darwin"]` — a platform-conditional dependency that
is listed in the lockfile but would not be installed on Windows or Linux. It
must be marked platform-conditional, never reported as "installed".

---

## 7. Non-registry sources — out of scope for M1 (ADR-0007)

`git`, tarball-URL and `file:` dependencies are detected and **rejected** with a
typed error. Their `resolved` is not a registry URL and `version` may be absent
or a git ref, so they need identity rules M1 does not define.

---

## 8. Known unknowns — must become fixtures before the parser is written

Not reproduced during the audit. Each is a Phase 2 fixture task, **not** an
assumption to code against:

| Semantic | Risk |
|---|---|
| Cycles | npm graphs can contain cycles; naive depth/path traversal will not terminate |
| `overrides` / `resolutions` | Can force resolved versions away from declared ranges |
| Bundled dependencies (`inBundle`) | Bundled inside a parent tarball, not independently resolvable |
| Deep v1-style nesting | Recursive descent can exhaust the recursion limit — use iterative traversal |

---

## 9. What the lockfile does not contain

No publish date, no repository URL, no maintainer or author, no download counts.
These require npm registry API calls, which are **out of scope for M1 and
forbidden in the analysis path**. They must be surfaced as
`requires_network_enrichment`, never invented (MVP section 6.4).

---

## 10. Security-relevant signals present in the lockfile

- `hasInstallScript` — the package runs code at install time. Captured as
  metadata in M1; acted upon in a later milestone.
- `deprecated` — captured as metadata.
- `integrity` — captured verbatim; **not verified** in M1 (verification would
  require fetching the tarball, which the analysis path must not do).

---

## 11. Fixture generation

The npm CLI is a **trusted fixture-generation oracle**, used offline by
developers to produce committed fixtures and expected trees. It is never part of
the shipped runtime and never invoked during CI.

Fixture generation requires network access; **CI and the test suite must not**.
See `docs/testing/fixtures.md`.
