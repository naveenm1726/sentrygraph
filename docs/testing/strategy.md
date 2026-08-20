# Testing Strategy

**Status:** Ratified for M1. Phase 0 implements the foundation layer; later
layers land with the phases they test.

**Governing rule:** tests and CI **never require network access**. Fixtures are
committed static files (ADR-0011).

---

## 1. Layers

| Layer | Target | Phase |
|---|---|---|
| **Foundation** | package structure, architectural boundaries, security invariants, configuration, repository layout | 0 *(done)* |
| **Unit** | manifest validation, lockfile readers, alias decoding, **resolver scope walk**, graph builder, metrics, serializer | 1, 3–5 |
| **Integration** | fixture -> full pipeline -> graph, compared against golden files | 5–6 |
| **Oracle** | our resolved tree vs. npm's own output, captured offline | 6 |
| **API** | every MVP section 7 endpoint, success and every error class | 8 |
| **Error handling** | one test per PRD section 18 error class | 3–8 |
| **Security** | archive and parser abuse cases | 7 |
| **Determinism** | repeat, permutation, cross-process | 5 |
| **Benchmark correctness** | the fixture corpus, pass/fail | 10 |

The resolver deserves the densest coverage in the project. It is where
correctness is actually won or lost (`docs/architecture/npm-semantics.md`
section 3).

---

## 2. Foundation tests (Phase 0, implemented)

Located in `backend/tests/foundation/`.

| File | Enforces |
|---|---|
| `test_package_structure.py` | every ratified layer exists and imports; the domain layer is still empty (guards against premature Phase 1 work) |
| `test_import_boundaries.py` | inward-only dependencies; `domain` and `graph` import nothing third-party |
| `test_security_invariants.py` | no process-execution imports or calls anywhere; no network imports in the analysis path |
| `test_config_limits.py` | every ND-05 limit field exists, defaults are positive, non-positive values rejected, immutability, env override, unknown fields rejected |
| `test_repository_layout.py` | required documentation and configuration exist and are non-empty; CLAUDE.md carries the hard rules; no credential-shaped files are present |

The boundary and security tests are **static AST analyses of the shipped
source**. They cannot prove the absence of a runtime call reached by exotic
indirection, but they close the realistic path: a later contributor adding
`import subprocess` or `import httpx` to the analysis path. Relaxing either
allowlist requires an ADR.

---

## 3. Graph correctness tests (Phases 5–6)

### 3.1 Invariants (property tests)

- Every edge's `source_id` and `target_id` exist in the node set.
- Instance count equals the number of unique `instance_id`s.
- Edge count equals the number of unique deduplication keys.
- Depth is finite even on cyclic graphs.
- Every instance except the root is reachable from the project node, or is
  explicitly reported as unreachable — never silently orphaned.

### 3.2 Oracle comparison

Compare our resolved tree against npm's own output (`npm ls --all --json
--package-lock-only`), captured offline and committed beside each fixture.

This validates the resolver against the **reference implementation** rather than
against our own reasoning about npm's rules — which is the point, since the
audit showed our intuition about hoisting would have been 4.9% wrong.

---

## 4. Determinism tests (Phase 5)

Required by MVP section 10; the target is **byte-identical** output.

1. **Repeat.** Same fixture, N runs, byte-identical canonical serialization.
2. **Key-order permutation.** Shuffle the JSON object key order of a fixture
   (semantically identical input) and require identical output. This is the test
   most likely to catch accidental reliance on file ordering.
3. **Cross-process.** Determinism must hold across interpreter restarts, which
   catches dependence on hash randomization.

---

## 5. Error-handling tests

One test per PRD section 18 error class: invalid project, missing manifest,
missing lockfile, unsupported lockfile version, malformed lockfile, resolution
ambiguity, unavailable metadata, analysis timeout, resource limit exceeded,
internal failure.

Each asserts a **typed error with a stable machine-readable code**, and asserts
that **no partial graph is returned**.

---

## 6. Security tests (Phase 7)

Zip bomb (ratio and total-size trips), path-traversal entry, symlink entry,
Windows reserved device filename, over-long path, oversized input, deeply nested
JSON, malformed and truncated JSON, and an attempt to read a non-allowlisted
file.

Plus the two architectural assertions already live from Phase 0: no
process-execution capability, and no network in the analysis path.

---

## 7. Running the suite

```bash
backend/.venv/Scripts/python -m ruff check backend
backend/.venv/Scripts/python -m mypy
backend/.venv/Scripts/python -m pytest backend
```

On Linux/macOS substitute `backend/.venv/bin/python`. CI runs exactly these
three gates (`.github/workflows/ci.yml`).

---

## 8. Reporting results

Report actual results, including failures. Never state that a test passed
without having run it. A phase is not complete while any gate is failing.
