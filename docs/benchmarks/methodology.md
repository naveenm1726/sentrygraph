# Benchmark Methodology

**Status:** Ratified for M1. Harness implemented in Phase 10.
**Hard rule (PRD section 21):** benchmark numbers are **measured and recorded by
tooling, never written by hand**.

> This document contains no performance figures, because none have been
> measured. Any number that appears in this repository must be traceable to a
> machine-generated result file.

---

## 1. Two harnesses, never conflated

| Harness | Question | Effect |
|---|---|---|
| **Correctness** | Is the graph right? | **Gates the build.** A failure is a build failure. |
| **Performance** | How long did it take, and how big was it? | **Informational.** A slow result is not a wrong result. |

They live in separate runners and produce separate result files. Mixing them
would let a performance regression mask a correctness failure, or vice versa.

---

## 2. Correctness benchmark

Runs the fixture corpus (`docs/testing/fixtures.md`, F1–F12) and records exactly
the schema MVP section 9 requires:

```
input | expected nodes/edges | actual nodes/edges | pass/fail | execution time | notes
```

Expected values come from the **trusted npm fixture-generation oracle**,
captured offline and committed beside each fixture (ADR-0011). They are never
hand-authored, because hand-authored expectations would encode the very
assumptions the resolver might get wrong.

---

## 3. Performance benchmark

### 3.1 Timings (recorded separately, not just a total)

- manifest parse time
- lockfile parse time
- **resolution time** — isolated, because it is the algorithmic hot spot
- graph construction time
- serialization time
- total analysis time

### 3.2 Graph statistics

`instance_count`, `edge_count`, `identity_count`, `distinct_package_names`,
`duplicate_version_count`, `max_depth`, `cycle_count`, `direct_count`,
`transitive_count`, `both_direct_and_transitive_count`.

Direct and transitive counts describe **overlapping sets** and must be labelled
as such (ADR-0013 section 3).

### 3.3 Resource usage

Peak memory via `tracemalloc`; process RSS where practical.

---

## 4. Method

1. **Warm-up run, discarded.**
2. **N >= 5 measured runs** per scenario.
3. Report **median and p95**. Never report a single run as a result.
4. **Capture environment metadata in every result file**: Python version,
   interpreter build, OS and version, CPU, commit SHA, fixture content hash,
   dependency lock hash, timestamp.
5. Emit **machine-readable JSON as the source of truth**; generate the Markdown
   report from it.
6. Commit results under `docs/benchmarks/results/` so trends are reviewable
   across milestones.

Without environment capture a number is not reproducible, and an
irreproducible number is not evidence.

---

## 5. What must not happen

- **No invented numbers.** Not in documentation, not in a report, not in a
  presentation, not as a placeholder "for now".
- **No performance targets before measurement.** PRD section 8 states targets are
  established from measurements. M1 establishes the baseline; M5 sets targets.
- **No citing configuration defaults as capabilities.** The limits in
  `backend/src/sentrygraph/config.py` are fail-closed bounds, not measured
  capacity (ADR-0009).
- **No comparison claims without a shared dataset.** A claim that SENTRYGRAPH
  beats a baseline requires both to run on the same scenarios, recorded.
- **No cherry-picking.** Failed and slow scenarios are reported alongside the
  rest.

---

## 6. Later milestones

M3+ prioritization claims (PRD section 16) require comparison against explicit
baselines — severity-only, and severity-plus-package-context — on the same
dataset, with metrics fixed **before** the experiment is run and ground truth
defined. Those metrics are out of scope for M1 and are not chosen here.
