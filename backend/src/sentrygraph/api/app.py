"""FastAPI application: health plus the M1 analysis endpoint.

No analysis logic lives here. Routers decode the request, delegate to
``services.analysis``, and map typed domain errors onto HTTP responses.
"""

from __future__ import annotations

import logging
from typing import Annotated, Final

from fastapi import Depends, FastAPI, File, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from sentrygraph import __version__
from sentrygraph.api.schemas import (
    AnalysisResponse,
    ErrorDetail,
    ErrorResponse,
    build_analysis_response,
)
from sentrygraph.config import Settings, get_settings
from sentrygraph.domain import (
    AnalysisTimeout,
    ErrorCode,
    InvalidProject,
    MalformedLockfile,
    MissingLockfile,
    MissingManifest,
    ResolutionAmbiguity,
    ResourceLimitExceeded,
    SentryGraphError,
    UnresolvedDependency,
    UnsupportedLockfileVersion,
    UnsupportedProject,
)
from sentrygraph.ingestion.json_input import require_allowed_filename
from sentrygraph.services.analysis import analyze, get_store

logger = logging.getLogger("sentrygraph.api")

#: Local development frontend origins permitted to call the API.
#:
#: Vite serves on 5173 and falls back to 5174 when that port is taken, and it
#: may be reached over either loopback hostname -- so all four combinations are
#: listed. This is an explicit allowlist on purpose: a wildcard origin would let
#: any site a developer visits issue requests against a locally running
#: instance. Credentials stay disabled, so no cookie or auth header is ever
#: reflected back to these origins.
LOCAL_DEV_ORIGINS: Final[tuple[str, ...]] = (
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
)

#: Typed error -> HTTP status. Anything unmapped becomes a generic 500 with no
#: internal detail, so a stack trace can never reach a caller.
_STATUS_BY_CODE: Final[dict[ErrorCode, int]] = {
    ErrorCode.INVALID_PROJECT: 400,
    ErrorCode.MISSING_MANIFEST: 400,
    ErrorCode.MISSING_LOCKFILE: 400,
    ErrorCode.MALFORMED_LOCKFILE: 400,
    ErrorCode.INVALID_DOMAIN_OBJECT: 400,
    ErrorCode.UNSUPPORTED_LOCKFILE_VERSION: 422,
    ErrorCode.UNSUPPORTED_PROJECT: 422,
    ErrorCode.RESOLUTION_AMBIGUITY: 422,
    ErrorCode.UNRESOLVED_DEPENDENCY: 422,
    ErrorCode.UNAVAILABLE_METADATA: 422,
    ErrorCode.RESOURCE_LIMIT_EXCEEDED: 413,
    ErrorCode.ANALYSIS_TIMEOUT: 504,
    ErrorCode.INTERNAL_FAILURE: 500,
    ErrorCode.GRAPH_INVARIANT_VIOLATION: 500,
}

_EXPECTED_ERRORS = (
    InvalidProject,
    MissingManifest,
    MissingLockfile,
    MalformedLockfile,
    UnsupportedLockfileVersion,
    UnsupportedProject,
    ResolutionAmbiguity,
    UnresolvedDependency,
    ResourceLimitExceeded,
    AnalysisTimeout,
)


def _error_response(error: SentryGraphError) -> JSONResponse:
    status = _STATUS_BY_CODE.get(error.code, 500)
    body = ErrorResponse(
        errors=[
            ErrorDetail(
                code=str(error.code),
                message=error.message,
                detail=dict(error.detail),
            )
        ]
    )
    return JSONResponse(status_code=status, content=body.model_dump())


def create_app() -> FastAPI:
    """Build the SENTRYGRAPH ASGI application."""
    app = FastAPI(
        title="SENTRYGRAPH",
        version=__version__,
        summary="Software supply-chain dependency analysis (M1: canonical npm dependency graph).",
    )

    # The demo runs the frontend on a Vite dev server on another port.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(LOCAL_DEV_ORIGINS),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.exception_handler(SentryGraphError)
    async def _handle_domain_error(_: Request, exc: SentryGraphError) -> JSONResponse:
        return _error_response(exc)

    @app.get("/health", tags=["meta"])
    @app.get("/api/v1/health", tags=["meta"])
    def health() -> dict[str, str]:
        """Liveness probe."""
        return {"status": "ok", "version": __version__, "milestone": "M1"}

    @app.post(
        "/api/v1/analyze",
        tags=["analysis"],
        response_model=AnalysisResponse,
        responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    )
    async def analyze_project(
        settings: Annotated[Settings, Depends(get_settings)],
        package_json: Annotated[UploadFile, File(description="package.json")],
        package_lock_json: Annotated[UploadFile, File(description="package-lock.json")],
    ) -> AnalysisResponse | JSONResponse:
        """Analyze an npm project from its manifest and lockfile.

        The two uploaded documents are the only input. Nothing is executed,
        installed, fetched, or written to disk.
        """
        require_allowed_filename(package_json.filename, "package.json")
        require_allowed_filename(package_lock_json.filename, "package-lock.json")

        manifest_bytes = await package_json.read()
        lockfile_bytes = await package_lock_json.read()

        try:
            record = analyze(manifest_bytes, lockfile_bytes, settings=settings)
        except _EXPECTED_ERRORS as exc:
            # Expected, caller-facing outcomes: reported with their typed code.
            logger.info("analysis rejected: %s", exc.code)
            return _error_response(exc)
        except SentryGraphError as exc:
            # Internal failures: logged server-side, generic message returned.
            logger.exception("analysis failed with an internal error")
            return _error_response(exc)

        get_store(settings).put(record)
        return build_analysis_response(record)

    return app


app = create_app()
