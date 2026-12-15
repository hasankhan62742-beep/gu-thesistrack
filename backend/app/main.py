"""GU ThesisTrack API — FastAPI entrypoint (API v1).

Run:  uvicorn app.main:app --reload   (from backend/)
Docs: /docs (Swagger) and /redoc — see docs/openapi.yaml for the summary.
"""
from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from .database import engine
from .security import (
    JsonBodySizeLimitMiddleware,
    SecurityHeadersMiddleware,
    generic_exception_handler,
    resolve_cors_origins,
)
from .routers import (
    admin, analytics, audit, auth, basr, cases, compliance, departments,
    documents, examiners, intake, integrity, meetings, notifications,
    progress, submissions, tickets, viva, workflows,
)
from .routers.auth import limiter as auth_limiter

app = FastAPI(
    title="GU ThesisTrack API",
    description="Research Lifecycle & Thesis Governance SaaS — multi-tenant, RBAC, audited. "
                "Pilot build with live database. Email is configured for account "
                "verification; WhatsApp and Turnitin are not configured yet.",
    version="0.1.0",
    # Audit L1: no public API docs/schema in production.
    docs_url=None if os.environ.get("ENVIRONMENT", "").lower() == "production" else "/docs",
    redoc_url=None if os.environ.get("ENVIRONMENT", "").lower() == "production" else "/redoc",
    openapi_url=None if os.environ.get("ENVIRONMENT", "").lower() == "production" else "/openapi.json",
)
# Rate limiting (slowapi, in-memory, per-process): the login endpoint is
# capped at 5 attempts/minute per client IP. The handler below turns a
# limit breach into a 429 instead of an unhandled 500.
app.state.limiter = auth_limiter

# CORS origins come from the environment (comma-separated). Production must
# list the deployed frontend; localhost is the local-dev default only.
# resolve_cors_origins() drops wildcards/localhost in production and falls
# back to the single Vercel origin when the list would otherwise be empty.
_CORS_ORIGINS = resolve_cors_origins()


def _cors_headers(request: Request) -> dict:
    """CORS headers for error responses built OUTSIDE CORSMiddleware.

    Starlette's ServerErrorMiddleware (which runs the Exception handler)
    wraps CORSMiddleware, so an unhandled 500 otherwise reaches the
    browser with no Access-Control-Allow-Origin and surfaces only as
    "Failed to fetch", hiding the real error (seen in production
    15 Dec 2026). Echo the origin only when it is allowlisted.
    """
    origin = request.headers.get("origin", "")
    if origin and origin in _CORS_ORIGINS:
        return {"Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Credentials": "true",
                "Vary": "Origin"}
    return {}


@app.exception_handler(Exception)
async def _migration_pending_handler(request: Request, exc: Exception):
    """Honest 503 when a code deploy lands before its DB migration.

    Postgres undefined-column/table (42703/42P01) means a migration in
    db/migrations has not been applied yet. Say so plainly instead of
    a generic 500 — login and unaffected endpoints keep working.
    Everything else falls through to the generic no-leak handler."""
    pgcode = getattr(getattr(exc, "orig", None), "pgcode", None)
    if pgcode in ("42703", "42P01"):
        return JSONResponse(status_code=503, headers=_cors_headers(request),
                            content={"detail": (
            "A database migration has not been applied yet, so this "
            "feature is temporarily unavailable. Please ask the "
            "administrator to run the latest migration in "
            "db/migrations (see docs/DEPLOYMENT.md).")})
    response = await generic_exception_handler(request, exc)
    for key, value in _cors_headers(request).items():
        response.headers[key] = value
    return response
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
# Layer 1 perimeter: never leak stack traces / internals on unhandled
# errors (handled by _migration_pending_handler above, which delegates
# to generic_exception_handler).


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """422 without echoing submitted values (audit M8): FastAPI's default
    includes the offending `input`, which reflects passwords back into
    responses/logs. Keep loc/msg/type only."""
    errors = [{"loc": list(e.get("loc", [])), "msg": e.get("msg", ""),
               "type": e.get("type", "")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})
app.add_middleware(JsonBodySizeLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

for router in (auth.router, cases.router, workflows.router, basr.router,
               compliance.router, integrity.router, examiners.router,
               viva.router, notifications.router, analytics.router,
               admin.router, audit.router, documents.router,
               progress.router, meetings.router, tickets.router,
               submissions.router,
               departments.router, intake.router):
    app.include_router(router, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health():
    """Liveness + database check. Returns status ok only when the DB answers.
    Render uses this as the health-check path."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "unavailable"
    body = {"status": "ok" if db_status == "ok" else "error",
            "service": "gu-thesistrack", "version": "0.1.0",
            "database": db_status}
    if db_status != "ok":
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=503, content=body)
    return body


@app.get("/", tags=["health"])
def root():
    return {"service": "GU ThesisTrack API", "docs": "/docs", "health": "/health"}
