# Architecture Overview

**Status:** Ratified for M1. **Milestone:** M1 — Dependency Intelligence Engine.
**Authoritative product documents:** `docs/MVP.md`, `docs/PRD.md`.

---

## 1. What M1 is

```
Real Node.js project
   -> package.json + package-lock.json
   -> parsing
   -> resolution
   -> canonical dependency graph
   -> API
   -> basic graph visualization
```

M1 contains **no** AI/LLM, **no** vulnerability intelligence, **no** risk
scoring, **no** remediation and **no** second ecosystem. The dependency graph is
the foundation everything later depends on: if the graph is wrong, every
higher-level security claim built on it is unreliable.

---

## 2. Layering

Dependencies point **inward** only.

```
        frontend/  (React + TypeScript + Vite)
              |  HTTP / OpenAPI
        +-----v---------------------------------+
  outer | api/        routers, DTOs, error map  |
        +---------------------------------------+
        | services/   analysis orchestration    |
        +---------------------------------------+
        | ingestion/  input limits, validation  |
        | ecosystems/ manifest, lockfile, resolver |
        +---------------------------------------+
        | graph/      builder, metrics, serialize |
        +---------------------------------------+
  inner | domain/     identity, instance, edge, graph, errors |
        +---------------------------------------+
                       ^
        benchmark/  imports the backend as a library
```

### 2.1 The rules, and where they are enforced

| Rule | Enforced by |
|---|---|
| `domain` and `graph` import nothing third-party | `backend/tests/foundation/test_import_boundaries.py` |
| No layer imports an outer layer | same test |
| No process execution anywhere in the package | `backend/tests/foundation/test_security_invariants.py` |
| The analysis path performs no network I/O | same test |

These are tests, not conventions. Widening a rule is an architectural change and
requires an ADR.

### 2.2 Why parsing, resolution and graph construction are three modules

This is the most important boundary in M1, and it is evidence-driven.

`package-lock.json` stores each package's **declared version ranges**, not
resolved links. Edges must be computed by re-implementing npm's `node_modules`
scope walk. During the initial audit, a naive "everything is hoisted" parser was
measured against the correct scope walk on a real 5-dependency lockfile:

```
total declared dependency edges                : 164
edges pointed at the WRONG package version     :   8   (4.9%)
```

It did not crash and it did not warn — it produced a confident, plausible, wrong
graph. Parsing is mechanical; **resolution is where correctness is won or lost**.
They get separate modules, separate tests and separate review.

See `docs/architecture/npm-semantics.md` for the full semantics.

### 2.3 Why the graph core is kept pure

PRD section 21 forbids later layers from corrupting the canonical graph. Three
concrete mechanisms deliver that:

1. `domain/` has zero third-party imports, so no framework can impose behaviour
   on the core model.
2. The graph is immutable once built; the builder is the only construction path.
3. Enrichment (M2 vulnerability, M3 risk, M4 remediation) attaches via
   **overlays keyed by `instance_id`**. No enrichment field is ever added to a
   domain type — not even an optional one.

`networkx` may be used **only** as an analysis adapter (path/depth/cycle
algorithms) behind an explicit boundary. It is never the canonical model
(ADR-0010).

---

## 3. Repository layout

```
sentrygraph/
  CLAUDE.md                  persistent project rules
  .claude/skills/            two project-specific skills (ADR-0011, benchmarks)
  .github/workflows/ci.yml   lint, type-check, test, reproducibility
  backend/
    pyproject.toml           ruff / mypy / pytest configuration
    requirements/            *.in (direct) and *.txt (pinned + hashed)
    src/sentrygraph/         the layered package
    tests/foundation/        Phase 0 architectural and security tests
    tests/fixtures/npm/      committed lockfile fixtures (Phase 2)
  frontend/                  React + TypeScript + Vite skeleton
  benchmark/                 correctness and performance harnesses
  docs/
    MVP.md  PRD.md           authoritative product specification
    architecture/            this document, graph-model, npm-semantics
    decisions/               ADR-0001 ...
    testing/                 strategy, fixtures
    benchmarks/              methodology
    limitations.md           required by MVP section 10
```

---

## 4. Development environment

Python floor is **>= 3.11** (declared in `backend/pyproject.toml`). Local
development uses Python 3.14. The backend runs in an **isolated virtual
environment**; global site-packages are never relied upon.

```bash
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install --require-hashes -r backend/requirements/dev.txt
```

On Linux/macOS substitute `backend/.venv/bin/python`.

### 4.1 Dependency locking

`requirements/*.in` hold direct, unpinned requirements. `requirements/*.txt` are
generated, fully pinned and **hash-verified**. Regenerate after editing an `.in`:

```bash
backend/.venv/Scripts/python -m piptools compile --generate-hashes --strip-extras --output-file backend/requirements/base.txt backend/requirements/base.in
```

`dev.in` is constrained by `base.txt` so development tooling can never silently
upgrade a runtime pin.

Tests import from `src/` via pytest's `pythonpath` setting rather than an
editable install, which keeps every CI install fully hash-pinned.

### 4.2 Quality gates

```bash
backend/.venv/Scripts/python -m ruff check backend
backend/.venv/Scripts/python -m mypy
backend/.venv/Scripts/python -m pytest backend
```

`ruff` runs with `flake8-bandit` (`S`) enabled deliberately: this is a security
project, so insecure patterns fail the build rather than waiting for review.
`mypy` runs in strict mode.

---

## 5. Trust boundaries

| Input | Trust | Handling |
|---|---|---|
| An analyzed project's `package.json` / `package-lock.json` | **Untrusted** | Read as bytes, size-capped before parsing, never executed |
| Everything else in an analyzed project | **Untrusted** | Never opened (two-file allowlist, ADR-0006) |
| The project's own toolchain (`npm` for fixtures, pip, vite) | Trusted | Developer-controlled, pinned |

The distinction in row 3 matters: the "never execute project code" rule applies
to **analyzed** projects. Running our own pinned build tooling is not covered by
it, and is not a violation.

---

## 6. Build order

Phases are ordered so that correctness is established before anything is built
on top of it.

| Phase | Deliverable |
|---|---|
| 0 | Engineering foundation *(complete)* |
| 1 | Domain model and error taxonomy |
| 2 | Fixture corpus generated via the trusted npm fixture-generation oracle |
| 3 | Manifest and lockfile parsing (v3, v2) |
| 4 | **Resolution engine** — the correctness-critical phase |
| 5 | Canonical graph construction, metrics, deterministic serialization |
| 6 | Correctness validation against oracle expectations |
| 7 | Ingestion and security hardening |
| 8 | API (MVP section 7 endpoints) |
| 9 | Frontend graph visualization |
| 10 | Benchmark suite |
| 11 | M1 integration and acceptance |

Each phase is reviewed before the next begins.
