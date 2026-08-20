# ADR-0012 — Authentication Deferred; M1 is a Local Single-User MVP

- **Status:** Accepted (ratified 2026-08-20, ND-03)
- **Related:** ADR-0005, ADR-0006

## Context

PRD section 17.9 requires authenticating and authorizing access to private
project results, and section 17.10 requires auditing security-sensitive actions.
MVP.md lists neither, and MVP section 11's definition of done describes a single
reviewer submitting a project and inspecting the result.

## Decision

**M1 is a local, single-user MVP. No authentication system is implemented.**

Consequently M1 must **not** be deployed as a shared or internet-facing service.

The following are **required before any hosted or multi-user deployment** and
are recorded in `docs/limitations.md`:

- authentication of API callers;
- authorization of access to private analysis results;
- rate limiting and abuse controls on the analysis endpoint;
- audit logging of security-sensitive actions;
- tenant isolation of stored analyses.

Nothing in the M1 design may make these harder to add. In particular, the
analysis store is keyed by an opaque analysis id, so an owner dimension can be
introduced without changing the API contract.

## Consequences

- Phase 8 delivers the four MVP section 7 endpoints without an auth layer,
  keeping API work small and focused.
- The deployment constraint must be stated in the README, the limitations
  document and any demonstration material. It is a scope decision, not a
  security oversight, and should be presented as such.
- Resource limits (ADR-0009) still apply, so a local instance cannot be trivially
  exhausted by a hostile input even without auth.

## Alternatives considered

- **Token auth in M1.** Rejected: unrequired scope competing with graph
  correctness, and a token scheme designed before the deployment model is known
  would likely be rebuilt.
- **Leaving the question open.** Rejected: silence would read as an oversight in
  a security-focused evaluation. An explicit, documented deferral is defensible.
