# Known Limitations

**Required by MVP section 10** ("Known limitations are documented") and by
ADR-0013. This document must be accurate before M1 is declared complete.

**Status of this document at Phase 0:** the limitations below are the ones
*decided by architecture* — they are properties of the ratified design, not
observations of built software. Limitations discovered during implementation are
appended as each phase completes.

> Nothing here may be softened to make the product sound better. Overstating
> capability is a product constraint violation (PRD section 21).

---

## 1. Ecosystem and input coverage

| Limitation | Detail | Decision |
|---|---|---|
| **npm only** | Node.js/npm is the only supported ecosystem. No PyPI, Maven, Go, Cargo, NuGet. | MVP section 2 |
| **lockfileVersion 1 unsupported** | v1 lockfiles are rejected with a typed error. v3 and v2 are supported. | ADR-0003 |
| **npm workspaces / monorepos unsupported** | Detected and rejected with a typed error. No best-effort resolution. | ADR-0007 |
| **git dependencies unsupported** | Detected and rejected. | ADR-0007 |
| **tarball-URL dependencies unsupported** | Detected and rejected. | ADR-0007 |
| **`file:` dependencies unsupported** | Detected and rejected. | ADR-0007 |
| **Lockfile required** | A project without `package-lock.json` cannot be analyzed; resolved versions cannot be reconstructed from `package.json` alone without contacting the registry, which the analysis path must not do. | ADR-0006 |

## 2. Metadata the lockfile does not contain

`package-lock.json` carries no publish date, no repository URL, no maintainer or
author, and no download counts. M1 makes **no network requests**, so these are
reported as `requires_network_enrichment` and are **never inferred or invented**
(MVP section 6.4).

`integrity` hashes are captured verbatim but **not verified** — verification
would require fetching the tarball.

## 3. Resolution fidelity

- **Peer-resolution context is only partially reconstructed.** Instances are
  distinguished by installation path and the flags the lockfile records. M1 does
  not reconstruct the complete peer-dependency resolution set npm used. The
  `peer_resolutions` field exists so this can be added without a schema break.
  (ADR-0001, `docs/architecture/graph-model.md` section 3.3.)
- **Platform-conditional dependencies** (for example `fsevents` with
  `"os": ["darwin"]`) appear in the lockfile but would not be installed on every
  platform. They are marked platform-conditional and must not be reported as
  "installed".

## 4. Counting and presentation

**Direct and transitive dependency counts describe overlapping sets.** A package
can be both directly declared and transitively required. Their sizes therefore
**do not sum to the total package count**, and any UI implying
`direct + transitive = total` is wrong. (ADR-0013 section 3.)

Node counts are reported at the **instance** level. Identity-level counts
(distinct `name@version`) are a separate, separately-labelled metric.

## 5. Operational scope

| Limitation | Detail | Decision |
|---|---|---|
| **No authentication** | M1 is a local single-user MVP. **It must not be deployed as a shared or internet-facing service.** | ADR-0012 |
| **No persistence** | Analyses are held in memory with TTL eviction and **do not survive a process restart**. | ADR-0005 |
| **No horizontal scaling** | The analysis store is in-process. | ADR-0005 |
| **Synchronous analysis** | Analysis runs inside the request, bounded by `max_analysis_seconds`. The API contract is async-shaped so this can change without breaking clients. | ADR-0005 |
| **Archive upload is a later phase** | The primary M1 path accepts the two JSON files directly. ZIP support is hardened separately in Phase 7. | ADR-0006 |

## 6. Performance

**No performance characteristics have been measured.** No throughput, latency,
memory or scalability claim may be made until Phase 10 produces recorded
measurements.

The defaults in `backend/src/sentrygraph/config.py` are conservative
**fail-closed limits**, not performance targets and not measured capabilities.

## 7. Tooling and environment

- The dependency lock (`backend/requirements/*.txt`) is generated on Python
  3.14. The declared floor is `>=3.11`, and CI exercises the floor, but the
  pinned lock itself is resolved against 3.14.
- **Package installability is not yet verified.** Tests import from `src/` via
  pytest's `pythonpath`; no editable or wheel install is exercised in CI.
- **CI has not been executed.** The workflow file is syntactically validated
  locally only; it has never run, because the repository has no remote.
- **No HTTP client is used in API tests yet.** Starlette 1.6 deprecates `httpx`
  for its `TestClient` in favour of a package that has not been vetted for this
  project. Phase 0 tests route registration and handler behaviour directly. The
  HTTP test-client choice is deferred to Phase 8 and must be resolved
  deliberately, not by following a deprecation warning.

## 8. Not yet built (as of Phase 0)

The domain model, lockfile parser, resolver, graph builder, MVP section 7 API
endpoints, frontend graph visualization, fixture corpus and benchmark suite are
**not implemented**. Phase 0 delivered the engineering foundation only.
