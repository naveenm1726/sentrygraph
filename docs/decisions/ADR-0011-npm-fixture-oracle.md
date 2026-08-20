# ADR-0011 — npm as a Trusted Fixture-Generation Oracle

- **Status:** Accepted (ratified 2026-08-20)
- **Related:** ADR-0006, ADR-0010

## Context

npm itself is the reference implementation of npm dependency resolution.
Validating our resolver against it is the strongest correctness signal
available — and the audit measured why that matters: a naive hoist-assuming
parser misdirected 8 of 164 edges (4.9%) on a real five-dependency lockfile,
silently and without error.

The tempting shortcut is to shell out to `npm ls --package-lock-only --json` at
runtime and let npm do the resolution. That must be rejected, because it would:

- introduce a subprocess executed against attacker-controlled input;
- add a mandatory Node.js runtime to a Python service;
- risk network access and `.npmrc` credential reads;
- make the correctness of the core product a black box we cannot explain,
  contradicting the explainability principle (PRD section 4).

## Decision

npm is used as a **trusted fixture-generation oracle**, operated by developers
**outside the shipped runtime**.

- Developers run npm locally to generate lockfile fixtures and expected
  resolved trees (`npm install --package-lock-only --ignore-scripts`, and
  `npm ls --all --json --package-lock-only` for expectations).
- The outputs are **committed as static files** under
  `backend/tests/fixtures/npm/` and reviewed once.
- **The shipped runtime never invokes npm or any subprocess** (ADR-0006).
- **CI and the test suite never invoke npm and never require network access.**

### Terminology

Describe this as a *trusted npm fixture-generation oracle*. Do **not** describe
fixture generation as "offline": generating a fixture resolves metadata from the
public registry and therefore requires network access. What is network-free is
the **shipped runtime** and **CI test execution**.

## Consequences

- Our resolver is validated against the reference implementation rather than
  against our own reasoning about npm's rules.
- CI is hermetic and reproducible; a registry outage cannot break the build.
- Fixture generation is a deliberate, reviewed developer action, so a fixture
  cannot silently change under a test.
- Regenerating fixtures requires network access and must be done knowingly.

## Alternatives considered

- **`npm ls` at runtime.** Rejected for the reasons above; it also violates the
  no-subprocess invariant.
- **Hand-written expected trees.** Rejected: they encode our assumptions, so they
  would validate the parser against the very beliefs that might be wrong.
- **Generating fixtures during CI.** Rejected: makes the build network-dependent
  and non-reproducible, contradicting PRD section 12.
