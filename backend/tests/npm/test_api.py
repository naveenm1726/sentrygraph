"""API tests driven through the real ASGI app.

Uses httpx's ASGI transport directly rather than Starlette's TestClient, which
in this Starlette version steers callers toward an unvetted package.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import httpx
import pytest

from sentrygraph.api.app import app

pytestmark = pytest.mark.npm

DEMO = Path(__file__).resolve().parents[3] / "benchmark" / "fixtures" / "demo"


def call(
    files: dict[str, tuple[str, bytes, str]] | None = None,
    method: str = "POST",
    url: str = "/api/v1/analyze",
) -> tuple[int, Any]:
    async def _run() -> tuple[int, Any]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = (
                await client.post(url, files=files)
                if method == "POST"
                else await client.get(url)
            )
            try:
                return response.status_code, response.json()
            except ValueError:
                return response.status_code, None

    return asyncio.run(_run())


def demo_files() -> dict[str, tuple[str, bytes, str]]:
    return {
        "package_json": ("package.json", (DEMO / "package.json").read_bytes(), "application/json"),
        "package_lock_json": (
            "package-lock.json",
            (DEMO / "package-lock.json").read_bytes(),
            "application/json",
        ),
    }


def test_health() -> None:
    status, body = call(method="GET", url="/api/v1/health")
    assert status == 200
    assert body["status"] == "ok"


def test_analyze_returns_a_real_graph() -> None:
    status, body = call(demo_files())
    assert status == 200, body
    assert body["status"] == "completed"
    assert body["lockfile_version"] == 3

    nodes = body["graph"]["nodes"]
    edges = body["graph"]["edges"]
    assert len(nodes) == body["metrics"]["instance_count"] + 1  # +1 for the project root
    assert len(edges) == body["metrics"]["edge_count"]
    assert sum(1 for n in nodes if n["kind"] == "project") == 1


def test_response_metrics_match_the_returned_graph() -> None:
    _, body = call(demo_files())
    nodes = body["graph"]["nodes"]
    edges = body["graph"]["edges"]
    metrics = body["metrics"]

    packages = [n for n in nodes if n["kind"] == "package_instance"]
    assert metrics["instance_count"] == len(packages)
    assert metrics["edge_count"] == len(edges)
    assert metrics["direct_count"] == sum(1 for n in packages if n["is_direct"])
    assert metrics["identity_count"] == len({f"{n['name']}@{n['version']}" for n in packages})


def test_graph_preserves_nested_duplicate_versions() -> None:
    _, body = call(demo_files())
    debug = [n for n in body["graph"]["nodes"] if n["name"] == "debug"]
    assert len(debug) == 5
    assert len({n["version"] for n in debug}) == 2
    assert len({n["install_path"] for n in debug}) == 5


def test_express_resolves_to_the_nested_debug_not_the_hoisted_one() -> None:
    """The exact case a naive hoisting parser gets wrong."""
    _, body = call(demo_files())
    nodes = {n["id"]: n for n in body["graph"]["nodes"]}
    express = next(n for n in nodes.values() if n["install_path"] == "node_modules/express")
    edge = next(
        e
        for e in body["graph"]["edges"]
        if e["source"] == express["id"] and e["declared_name"] == "debug"
    )
    assert nodes[edge["target"]]["version"] == "2.6.9"
    assert nodes[edge["target"]]["install_path"] == "node_modules/express/node_modules/debug"


def test_missing_files_is_a_client_error() -> None:
    status, _ = call({})
    assert status == 422


def test_malformed_json_is_rejected() -> None:
    files = demo_files()
    files["package_lock_json"] = ("package-lock.json", b"{ not json", "application/json")
    status, body = call(files)
    assert status == 400
    assert body["errors"][0]["code"] == "malformed_lockfile"


def test_unsupported_lockfile_version_is_rejected() -> None:
    files = demo_files()
    files["package_lock_json"] = (
        "package-lock.json",
        b'{"lockfileVersion": 1, "dependencies": {}}',
        "application/json",
    )
    status, body = call(files)
    assert status == 422
    assert body["errors"][0]["code"] == "unsupported_lockfile_version"


def test_workspace_project_is_rejected() -> None:
    files = demo_files()
    files["package_json"] = (
        "package.json",
        b'{"name": "ws", "workspaces": ["packages/*"]}',
        "application/json",
    )
    status, body = call(files)
    assert status == 422
    assert body["errors"][0]["code"] == "unsupported_project"


def test_disallowed_filename_is_rejected() -> None:
    files = demo_files()
    files["package_json"] = ("../../.npmrc", b"{}", "application/json")
    status, body = call(files)
    assert status == 400
    assert body["errors"][0]["code"] == "invalid_project"


def test_errors_never_leak_a_stack_trace() -> None:
    files = demo_files()
    files["package_lock_json"] = ("package-lock.json", b"{ not json", "application/json")
    _, body = call(files)
    serialized = str(body)
    for forbidden in ("Traceback", "File \"", "sentrygraph/ecosystems", "site-packages"):
        assert forbidden not in serialized


# -- CORS (local development origins) ---------------------------------------


def cors_call(
    origin: str,
    *,
    preflight: bool,
) -> tuple[int, dict[str, str]]:
    """Issue a preflight or a simple GET carrying an Origin header."""

    async def _run() -> tuple[int, dict[str, str]]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            if preflight:
                response = await client.request(
                    "OPTIONS",
                    "/api/v1/analyze",
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "content-type",
                    },
                )
            else:
                response = await client.get("/api/v1/health", headers={"Origin": origin})
            return response.status_code, dict(response.headers)

    return asyncio.run(_run())


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
)
def test_preflight_is_allowed_for_every_local_dev_origin(origin: str) -> None:
    """5174 is the Vite fallback port; omitting it caused the reported failure."""
    status, headers = cors_call(origin, preflight=True)
    assert status == 200
    assert headers["access-control-allow-origin"] == origin
    assert "POST" in headers["access-control-allow-methods"]


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
)
def test_simple_request_is_allowed_for_every_local_dev_origin(origin: str) -> None:
    status, headers = cors_call(origin, preflight=False)
    assert status == 200
    assert headers["access-control-allow-origin"] == origin


@pytest.mark.parametrize(
    "origin",
    ["http://evil.example.com", "https://localhost:5173", "http://localhost:3000"],
)
def test_foreign_origins_are_not_granted_access(origin: str) -> None:
    """No wildcard: an unlisted origin gets no allow-origin header back."""
    _, headers = cors_call(origin, preflight=False)
    assert "access-control-allow-origin" not in headers


def test_credentials_are_never_allowed() -> None:
    """allow_credentials stays False, so no cookie or auth header is reflected."""
    _, headers = cors_call("http://localhost:5174", preflight=True)
    assert "access-control-allow-credentials" not in headers
