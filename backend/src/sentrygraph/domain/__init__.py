"""Pure domain model — the canonical dependency graph core.

STATUS: Phase 0 skeleton. Intentionally empty.

The ``PackageIdentity`` / ``PackageInstance`` / ``DependencyEdge`` /
``DependencyGraph`` contracts are specified in
``docs/architecture/graph-model.md`` and ratified in ADR-0001/ADR-0002.
They are implemented in Phase 1 (Domain Model), not here.

Constraints enforced by tests:
  * no third-party imports
  * no imports from any outer layer
  * no vulnerability, risk, remediation, or UI concepts
"""
