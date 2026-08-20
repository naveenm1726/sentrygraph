# ADR-0010 — Technology Stack

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0011

## Context

PRD section 10 gives a technology direction (Python backend with "an API
framework such as FastAPI", a modern web frontend, Python benchmark tooling) and
states that exact libraries are implementation decisions to be made on
correctness, maintainability, licensing and performance grounds.

## Decision

**Backend: Python + FastAPI.** The M1 workload is JSON parsing, graph algorithms
and a small HTTP surface — no CPU-bound hot loop justifying a compiled language.
Later milestones (M3 risk scoring, M5 benchmarking and ranking metrics) are far
better served by Python's evaluation ecosystem. FastAPI supplies OpenAPI
generation, which the frontend contract depends on.

**Python floor: >= 3.11**, declared in `backend/pyproject.toml`. Local
development uses Python 3.14. The floor maximises portability to evaluation
machines at no cost.

**Isolation and locking.** The backend runs in a dedicated virtual environment;
global site-packages are never relied upon. Direct requirements live in
`requirements/*.in`; `requirements/*.txt` are generated, fully pinned and
hash-verified. A supply-chain risk analyzer with unpinned dependencies would be
an avoidable credibility problem.

**Canonical graph model: hand-written, dependency-free.** Frozen dataclasses in
`domain/` with explicit adjacency indexes.

**`networkx`: analysis adapter only.** It may be used for path, depth and cycle
algorithms and in the benchmark harness, behind an explicit boundary. It is
**never** the canonical model: its graph type is mutable by design (any later
layer could silently mutate the core, the exact PRD section 21 failure), its
attribute dicts are untyped, and deterministic serialization has to be imposed
externally regardless. Adding it under `graph/adapters/` requires amending the
boundary rule in `test_import_boundaries.py` via an ADR.

**Parsing: pure Python, stdlib `json`, zero subprocess.** See ADR-0011 for why
npm is not in the runtime path.

**Validation: two tiers.** Pydantic v2 validates only at the API boundary.
Lockfile parsing uses hand-written defensive validation, because untrusted,
version-variant input needs precise errors that distinguish "absent" from
"invalid" from "unsupported" — distinctions pydantic's coercion blurs.

**Testing: pytest**, with FastAPI `TestClient` for API tests and committed
golden files for snapshots.

**Frontend: React + TypeScript + Vite, rendering via Cytoscape.js
(provisional).** Cytoscape is mature, MIT-licensed and purpose-built for graph
*exploration*: native selection and filtering selectors, traversal APIs for
dependency-path inspection, and pluggable layouts suited to dependency DAGs.
React Flow is optimised for editable node editors; Sigma.js is better beyond
roughly 10 000 nodes but costs more in developer experience; D3-force would mean
hand-writing every MVP section 8 feature.

The choice is **provisional and benchmark-gated**: it rests on an assumption
that M1 graphs are in the hundreds-to-low-thousands of nodes (a five-dependency
probe produced 106 packages). Phase 10 must validate that assumption; exceeding
it is the trigger to reconsider Sigma.js.

**Frontend dependency footprint is kept deliberately minimal** — no UI component
framework in M1, and a committed lockfile.

## Consequences

- `domain/` and `graph/` stay framework-free and separately testable.
- The backend is reproducible from a clean checkout via hash-pinned locks.
- The Cytoscape decision has an explicit revisit trigger rather than being
  quietly permanent.

## Alternatives considered

- **networkx as the canonical model.** Rejected — mutability and untyped
  attributes on the project's core asset.
- **rustworkx.** Rejected as premature optimisation at M1 scale, plus a compiled
  dependency.
- **Node.js backend** (native lockfile handling). Rejected: PRD direction is
  Python, and M3/M5 evaluation work is materially easier in Python.
