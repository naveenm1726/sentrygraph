# SENTRYGRAPH

Software supply-chain dependency risk analysis.
**PS 182 — Autonomous Software Dependency Risk Analyzer.**

SENTRYGRAPH turns a project's dependency structure into an explainable graph and
progressively enriches it with vulnerability, risk and remediation intelligence.
The guiding principle: *understand the dependency graph first; make risk
decisions from verified context rather than a flat vulnerability list.*

## Status

**Milestone M1 — Dependency Intelligence Engine. Phase 0 (engineering
foundation) is complete.**

**No analysis capability is implemented yet.** The domain model, lockfile
parser, resolver, graph builder, API endpoints, graph visualization and
benchmark suite are all later phases.

M1 contains no AI/LLM, no vulnerability intelligence, no risk scoring and no
remediation. See `docs/MVP.md` for scope and `docs/limitations.md` for what the
system will and will not do.

> **M1 is a local, single-user MVP with no authentication. It must not be
> deployed as a shared or internet-facing service** (`docs/decisions/ADR-0012`).

## Documentation

| Document | Purpose |
|---|---|
| `docs/MVP.md`, `docs/PRD.md` | Authoritative product specification |
| `CLAUDE.md` | Persistent engineering rules |
| `docs/architecture/overview.md` | Layering, repository layout, environment |
| `docs/architecture/graph-model.md` | Canonical graph contracts |
| `docs/architecture/npm-semantics.md` | npm lockfile and resolution semantics |
| `docs/decisions/` | Architectural decision records |
| `docs/testing/` | Test strategy and fixture corpus |
| `docs/benchmarks/methodology.md` | Benchmark rules |
| `docs/limitations.md` | Known limitations (required by MVP section 10) |

## Development setup

Requires Python **>= 3.11** (developed on 3.14) and Node **>= 20**.

### Backend

```bash
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install --require-hashes -r backend/requirements/base.txt -r backend/requirements/dev.txt
```

On Linux/macOS substitute `backend/.venv/bin/python`.

Quality gates:

```bash
backend/.venv/Scripts/python -m ruff check backend
backend/.venv/Scripts/python -m mypy
backend/.venv/Scripts/python -m pytest backend
```

### Frontend

```bash
npm --prefix frontend ci
npm --prefix frontend run build
```

## Security posture

Analyzed projects are treated as untrusted:

- **Analyzed project code is never executed** — no subprocess, no `npm install`,
  no `eval`.
- Only `package.json` and `package-lock.json` are ever read from an analyzed
  project.
- The analysis path makes **no network requests**; `resolved` URLs are never
  fetched.
- Unsupported, malformed or ambiguous input fails closed with a typed error and
  never yields a partial graph presented as complete.

The first two are enforced by tests, not convention
(`backend/tests/foundation/test_security_invariants.py`).
