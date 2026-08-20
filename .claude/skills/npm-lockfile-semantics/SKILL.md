---
name: npm-lockfile-semantics
description: Authoritative npm package-lock.json parsing and resolution rules for SENTRYGRAPH. Use whenever reading, parsing, or resolving package-lock.json or package.json, building or debugging the dependency graph, writing lockfile fixtures, or reasoning about npm dependency versions, aliases, workspaces, hoisting, or dependency scopes.
---

# npm Lockfile Semantics (SENTRYGRAPH)

These rules were measured, not assumed (npm 11.6.2 / Node v24.12.0). Getting any
of them wrong produces a **confidently wrong graph** — no crash, no warning.
Full detail and evidence: `docs/architecture/npm-semantics.md`.

## Rule 1 — Edges are NOT in the lockfile. Never assume hoisting.

An entry's `dependencies` field holds **declared semver ranges**, not resolved
links. Resolve via the `node_modules` scope walk: from the dependent's path test
`<path>/node_modules/<name>`; if absent, strip the innermost `node_modules/<pkg>`
segment and repeat, up to the root.

**Measured:** on a real 5-dependency lockfile, assuming everything is hoisted put
**8 of 164 edges (4.9%)** on the wrong version of a real package.

```
node_modules/express -> debug
   naive   -> node_modules/debug @4.4.3                       WRONG
   correct -> node_modules/express/node_modules/debug @2.6.9
```

Resolution must be **total**: resolve to exactly one entry, or raise a typed
error. Never silently drop an unresolvable dependency.

## Rule 2 — Nodes are instances, not identities.

`debug@2.6.9` was installed at **four distinct paths** in one small project.
Graph nodes are `PackageInstance` (identity + install path + resolution
context). Never collapse two instances because they share `name@version`
(ADR-0001). Identity-level questions use the derived aggregation view.

## Rule 3 — Aliases have two incompatible encodings.

`"aliased-lodash": "npm:lodash@^4.17.21"` yields:

- **v3:** `"node_modules/aliased-lodash": { "name": "lodash", "version": "4.18.1" }`
  — the signal is a `name` field differing from the path basename.
- **v1/v2 legacy tree:** `{ "version": "npm:lodash@4.18.1" }` — the signal is a
  `version` starting with `npm:`.

Identity is **`lodash`**. Deriving the name from the path basename invents a
package that does not exist, which in M2 becomes a silent vulnerability
false-negative. The alias name belongs on the **edge**.

## Rule 4 — Supported versions: v3 and v2 only.

- **v3:** `packages` map only.
- **v2:** contains **both** `packages` and a legacy `dependencies` tree that can
  disagree. Read `packages`; **ignore the legacy mirror entirely**.
- **v1:** recursive tree — **explicitly unsupported**, typed error (ADR-0003).
- Any other, non-integer, or absent value: same typed error.

## Rule 5 — Reject, never guess.

Detected and rejected with a typed `UnsupportedProject` error (ADR-0007):

- **workspaces / monorepos** — `link: true` entries have **no `version`**, no
  `integrity`, and a `resolved` that is a relative path; the real manifest lives
  under a separate top-level key outside `node_modules/`
- **git**, **tarball-URL**, and **`file:`** dependencies

Best-effort handling is prohibited. A wrong graph is worse than a refused one.

## Rule 6 — Scope is a reachability question.

Entries carry `dev`, `optional`, `peer` booleans; npm also uses `devOptional`.
"Is this a production dependency?" is answered by **reachability over the
graph**, not by reading a flag — the flag is wrong for `devOptional` and for
anything reachable through multiple scopes.

`"os": ["darwin"]` marks a platform-conditional dependency: present in the
lockfile, not installed everywhere. Mark it, never report it as installed.

## Rule 7 — Structural facts worth remembering

- Keys are **install paths**; the root project is the empty-string key `""`.
- The root entry is the only one with **no `resolved` and no `integrity`**.
- Cycles are possible — all depth and path algorithms must be **cycle-safe**.
- The lockfile has **no** publish date, repo URL, maintainer or download counts.
  Mark them `requires_network_enrichment`. **Never invent metadata.**
- `hasInstallScript`, `deprecated`, `integrity` are captured as inert metadata.
  `integrity` is **not verified** in M1 (that would require a fetch).

## Rule 8 — npm is a fixture oracle, never a runtime dependency.

Never shell out to npm at runtime: it would execute a subprocess against
untrusted input, add a Node runtime, risk network and `.npmrc` credential
access, and make our core correctness a black box.

Developers use npm **offline of CI** to generate committed fixtures:

```bash
npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ls --all --json --package-lock-only > expected-tree.json
```

Call this the **trusted npm fixture-generation oracle** — not "offline", since
it contacts the registry. The **shipped runtime and CI** are network-free.

## Before writing parser or resolver code

1. Read `docs/architecture/npm-semantics.md` for the evidence.
2. Read `docs/architecture/graph-model.md` for the contracts.
3. Confirm a fixture exists for the case (`docs/testing/fixtures.md`).
4. Never code against an unverified assumption — construct a fixture instead.
