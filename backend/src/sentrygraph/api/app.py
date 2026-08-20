"""FastAPI application skeleton.

STATUS: Phase 0. Establishes the API boundary and nothing else.

Deliberately absent (Phase 8, MVP section 7):
    POST /api/projects/analyze
    GET  /api/projects/{id}
    GET  /api/projects/{id}/graph
    GET  /api/projects/{id}/nodes/{node_id}

Adding those before the graph core is validated would invert the ratified
build order (see docs/architecture/overview.md).
"""

from __future__ import annotations

from fastapi import FastAPI

from sentrygraph import __version__


def create_app() -> FastAPI:
    """Build the SENTRYGRAPH ASGI application."""
    app = FastAPI(
        title="SENTRYGRAPH",
        version=__version__,
        summary="Software supply-chain dependency risk analysis (M1: dependency graph).",
    )

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        """Liveness probe. Reports no analysis capability."""
        return {"status": "ok", "version": __version__, "milestone": "M1-phase-0"}

    return app


app = create_app()
