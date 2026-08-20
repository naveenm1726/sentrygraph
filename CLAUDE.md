# SENTRYGRAPH — Project Rules

Persistent rules for anyone (human or agent) working in this repository.
Keep this file short. Detail belongs in `docs/`.

## 1. Mission

PS 182 — Autonomous Software Dependency Risk Analyzer.
Understand the dependency graph first; make risk and remediation decisions from
verified context, not from a flat vulnerability list.

## 2. Authoritative documents

`docs/MVP.md` and `docs/PRD.md` are the product specification.

- Never silently reinterpret them.
- Contradictions are escalated, not resolved unilaterally.
- Clarifications that reconcile ratified decisions with those documents are
  recorded in `docs/decisions/ADR-0013-mvp-prd-clarifications.md`.
- Do not edit MVP.md or PRD.md to change scope without explicit product approval.

## 3. Current milestone

**M1 — Dependency Intelligence Engine.** Phase 0 (foundation) is complete.

M1 contains **no** AI/LLM, **no** vulnerability intelligence, **no** risk
scoring, **no** remediation, and **no** second ecosystem. Do not add them.

## 4. Architecture boundaries

- Dependencies point inward: `api -> services -> ingestion/ecosystems -> graph -> domain`.
- `domain/` and `graph/` import nothing third-party. Ever.
- The canonical graph knows nothing about vulnerabilities, risk, remediation or UI.
- Parsing, resolution and graph construction are three separate modules.
- Enrichment attaches via overlays keyed by `instance_id`; it never widens a
  domain type, not even with an optional field.
- `networkx` is an analysis adapter only, never the canonical model.
- Architecture changes require an ADR and architectural review **before** code.

Enforced by `backend/tests/foundation/test_import_boundaries.py`.

## 5. Security rules (non-negotiable)

- **Never execute analyzed project code.** No `npm install`/`ci`, no `node`, no
  subprocess, no `eval`/`exec`, anywhere in the shipped package.
- Read **only** `package.json` and `package-lock.json` from an analyzed project.
  This is an allowlist, not a denylist.
- Never read or log `.npmrc`, `.env`, `.git/*`, or any credential-bearing file.
- Never fetch `resolved` URLs. The analysis path makes zero network requests.
- Every loop, allocation and recursion draws an explicit bound from
  `sentrygraph.config` and raises a typed error when exceeded.
- **Fail closed.** Unsupported, malformed or ambiguous input raises a typed
  error. It never becomes a partial graph presented as complete.
- Never log file contents, package descriptions or absolute host paths.

Enforced by `backend/tests/foundation/test_security_invariants.py`.

Note: these rules govern **analyzed** projects. Running the project's own pinned
toolchain (npm for fixture generation, pip, vite) is not covered by them.

## 6. Correctness rules

- Graph nodes are **package instances**, not identities. Never collapse two
  instances because they share a name and version (ADR-0001).
- Distinct resolved versions are **never** merged.
- Edges are computed via the `node_modules` scope walk. **Never assume
  hoisting** — a measured 4.9% of edges point at the wrong version if you do.
- Aliases resolve to the real package identity, never the alias name.
- Unknown metadata is marked unknown. **Never invent, infer or default a value.**
- Identical supported input must produce byte-identical canonical output.
- Depth and path algorithms must be cycle-safe.

## 7. Testing requirements

- Fixtures are committed static files. **Tests and CI must never need network.**
- New parser or resolver behaviour requires a fixture plus an oracle expectation.
- Determinism, error-path and security tests are mandatory, not optional.
- Quality gates: `ruff check`, `mypy` (strict), `pytest` — all must pass.

## 8. Evidence rules

- **Never fabricate benchmark numbers.** Numbers come from the benchmark runner
  and are machine-generated with captured environment metadata.
- No performance or accuracy claim without a recorded measurement.
- The defaults in `config.py` are fail-closed starting values, **not**
  performance targets. Do not cite them as capability claims.
- Correctness benchmarks gate the build; performance benchmarks inform it.
- State limitations explicitly. Never present partial support as complete.
- Do not claim a competitor is inferior without evidence.

## 9. Reporting requirements (PRD section 22)

Every substantial change reports: changes made, tests run **and their actual
results**, outputs, failures, limitations, and remaining work.

- Never claim something was tested if it was not.
- Never claim a capability exists without verifying it.
- Never claim a file was modified if it was not.

## 10. Definition of done

A change is done when: code is complete, tests pass, fixtures exist where
required, documentation is updated, `docs/limitations.md` reflects any new
limitation, and the relevant MVP section 10 acceptance criteria are met with
evidence.

Phase work stops for review at the end of each phase. Do not begin the next
phase unprompted.
