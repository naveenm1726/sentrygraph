---
name: sentrygraph-benchmark
description: Rules for running, recording, and reporting SENTRYGRAPH benchmarks and any performance, accuracy, or capability claim. Use when running benchmarks, writing benchmark code, recording results, comparing against baselines, citing timings or graph statistics, or writing any documentation, report, or presentation that states a number about how the system performs.
---

# SENTRYGRAPH Benchmark Rules

Full methodology: `docs/benchmarks/methodology.md`.
Product constraint: PRD section 21 — **fabricating benchmark numbers is
prohibited.**

## Rule 1 — Never write a number by hand.

Every number describing how SENTRYGRAPH performs must be traceable to a
**machine-generated result file**. This applies to documentation, commit
messages, reports, slides and demo scripts.

Prohibited, in all forms:

- inventing or estimating a figure
- using a plausible-sounding placeholder "for now"
- quoting a number from memory or from a previous run you did not record
- rounding a measured number into a better-sounding one

If a number is needed and no measurement exists, the correct output is
**"not measured yet"**.

## Rule 2 — Configuration defaults are not capabilities.

The limits in `backend/src/sentrygraph/config.py` (`max_package_entries`,
`max_dependency_depth`, ...) are **conservative fail-closed bounds**, not
measured capacity and not performance targets (ADR-0009). Never cite them as
evidence the system handles that much.

## Rule 3 — Correctness and performance never mix.

- **Correctness harness** — gates the build. A failure is a build failure.
- **Performance harness** — informational. A slow result is not a wrong result.

Separate runners, separate result files. Never report a performance number for a
scenario whose correctness check failed without saying so.

## Rule 4 — Method requirements.

1. Warm-up run, discarded.
2. **N >= 5** measured runs per scenario.
3. Report **median and p95**. A single run is never a result.
4. Time the stages separately — parse, **resolution**, graph construction,
   serialization — not just the total. Resolution is the hot spot.
5. Peak memory via `tracemalloc`.

## Rule 5 — Environment capture is mandatory.

Every result file records: Python version and build, OS and version, CPU, commit
SHA, fixture content hash, dependency lock hash, timestamp.

**An irreproducible number is not evidence.** A result file missing environment
metadata is invalid and must be regenerated, not patched.

## Rule 6 — Expected values come from the oracle.

Correctness expectations are derived from the trusted npm fixture-generation
oracle and committed beside each fixture (ADR-0011). Never hand-author an
expected node or edge count — that would validate the parser against the same
assumptions that might be wrong.

## Rule 7 — Report everything, including the bad results.

Failed scenarios, slow scenarios and regressions are reported alongside the
rest. No cherry-picking. If a benchmark run was not performed, say so plainly
rather than omitting the scenario.

## Rule 8 — Comparative claims need a shared dataset.

Any claim that SENTRYGRAPH beats a baseline requires both to run on the **same
scenarios**, with metrics fixed **before** the experiment and ground truth
defined (PRD section 16). Absent that, make no comparative claim — and never
describe a competitor as inferior without evidence.

## Output format

JSON is the source of truth; the Markdown report is generated from it. Results
are committed under `docs/benchmarks/results/` so trends stay reviewable across
milestones.

## Quick check before publishing any number

1. Does a result file contain this exact number?
2. Does that file carry full environment metadata?
3. Was it a median over N >= 5 runs?
4. Did the matching correctness scenario pass?

Any "no" means the number does not get published.
