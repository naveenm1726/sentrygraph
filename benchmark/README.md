# SENTRYGRAPH Benchmark Harness

**Status:** Phase 0 skeleton. The harness is implemented in **Phase 10**.

Methodology and rules: `docs/benchmarks/methodology.md` and the
`sentrygraph-benchmark` skill in `.claude/skills/`.

## Structure

```
benchmark/
  scenarios/    scenario definitions (which fixture, which measurements)
  runners/      correctness runner and performance runner - kept separate
  README.md
```

Generated results are committed to `docs/benchmarks/results/` so trends stay
reviewable across milestones. Local scratch runs go to `benchmark/results/local/`
and are gitignored.

## Rules that apply to anything added here

1. **Correctness and performance are separate runners.** Correctness gates the
   build; performance is informational. Never conflate them.
2. **No number is ever written by hand.** Every figure must come from a
   machine-generated result file (PRD section 21).
3. **Every result file captures environment metadata**: Python version and
   build, OS, CPU, commit SHA, fixture content hash, dependency lock hash,
   timestamp. A result without it is not reproducible and is not evidence.
4. **N >= 5 runs after a discarded warm-up**; report median and p95, never a
   single run.
5. **Expected values come from the trusted npm fixture-generation oracle**
   (ADR-0011), never hand-authored.
6. The harness imports the backend **as a library** through public service
   entry points, so it measures the real code path.

## Not yet measured

**No performance characteristics of SENTRYGRAPH have been measured.** No
throughput, latency, memory or scalability claim may be made until this harness
produces recorded results in Phase 10.
