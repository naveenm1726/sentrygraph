"""The API boundary exists, and the analysis endpoints do NOT exist yet.

The negative assertions are deliberate: they prevent Phase 8 endpoints from
appearing before the graph core is built and validated, which would invert the
ratified build order.

No HTTP test client is used here. Starlette 1.6 deprecates ``httpx`` for its
``TestClient`` and points at a replacement package that has not been vetted for
this project; adding an unverified dependency to a supply-chain security tool on
the say-so of a deprecation warning is not acceptable. Phase 0 needs neither --
route registration and handler behaviour are both reachable directly. The HTTP
client choice is deferred to Phase 8, when real endpoints need real request
tests (see docs/limitations.md).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from sentrygraph import __version__
from sentrygraph.api.app import app, create_app

pytestmark = pytest.mark.foundation

#: MVP section 7 endpoints. Implemented in Phase 8, not before.
DEFERRED_ROUTES = [
    "/api/projects/analyze",
    "/api/projects/{id}",
    "/api/projects/{id}/graph",
    "/api/projects/{id}/nodes/{node_id}",
]


def _registered_paths() -> set[str]:
    return {path for route in app.routes if (path := getattr(route, "path", None)) is not None}


def _endpoint_for(path: str) -> Callable[..., Any]:
    """Return the handler function registered for ``path``."""
    for route in app.routes:
        if getattr(route, "path", None) == path:
            endpoint = getattr(route, "endpoint", None)
            assert endpoint is not None, f"route {path} has no endpoint"
            return endpoint  # type: ignore[no-any-return]
    raise AssertionError(f"route not registered: {path}")


def test_application_builds() -> None:
    assert create_app().title == "SENTRYGRAPH"


def test_health_route_is_registered() -> None:
    assert "/health" in _registered_paths()


def test_health_handler_reports_phase() -> None:
    body = _endpoint_for("/health")()
    assert body["status"] == "ok"
    assert body["version"] == __version__
    assert body["milestone"] == "M1-phase-0"


@pytest.mark.parametrize("route", DEFERRED_ROUTES)
def test_analysis_endpoints_are_not_implemented_yet(route: str) -> None:
    """Phase 0 must not ship analysis endpoints."""
    assert route not in _registered_paths(), (
        f"{route} is registered during Phase 0. If this is intentional Phase 8 work, "
        "update this test as part of that change."
    )
