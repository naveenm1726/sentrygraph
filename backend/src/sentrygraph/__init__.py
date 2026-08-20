"""SENTRYGRAPH — software supply-chain dependency risk analysis.

Milestone M1 scope: reconstruct an npm project's resolved dependency structure
as a canonical graph. See ``docs/MVP.md`` and ``docs/PRD.md``.

Layering (enforced by ``tests/foundation/test_import_boundaries.py``)::

    api -> services -> ingestion/ecosystems -> graph -> domain

``domain`` and ``graph`` are pure: no third-party imports, no I/O, no framework.
"""

__version__ = "0.1.0"
