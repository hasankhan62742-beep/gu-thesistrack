"""Perimeter security (Layer 1): security headers, request-size limits,
generic error responses, and production CORS tightening.

Transport note: Render terminates TLS in front of the app. The app
itself serves HTTP behind the proxy, so HTTPS is enforced by (a) the
``Strict-Transport-Security`` header below, which tells browsers to
use HTTPS for this host (includeSubDomains + preload-ready max-age),
and (b) Render's own HTTPS-only routing. The app never issues a
redirect to HTTPS itself because it cannot see the client scheme
reliably behind the proxy.
"""
from __future__ import annotations

import logging
import os
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("gu_thesistrack.security")

# JSON bodies larger than this are rejected with 413. File uploads are
# multipart (not JSON) and have their own 25 MB cap in the documents
# router; this limit only bounds JSON / form-encoded API payloads.
MAX_JSON_BODY_BYTES = int(os.environ.get("MAX_JSON_BODY_KB", "1024")) * 1024

# The single production frontend origin. Used as the fallback when the
# production CORS list would otherwise be empty after tightening.
PROD_FRONTEND_ORIGIN = "https://gu-thesistrack.vercel.app"

# Content-Security-Policy. API/JSON responses get a maximally strict
# policy (they render nothing). The Swagger docs pages need inline
# scripts/styles to function, so they get a narrowly relaxed policy —
# the exception is documented here, not hidden.
CSP_API = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
CSP_DOCS = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self' data:; frame-ancestors 'none'"
)
_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


def resolve_cors_origins() -> list[str]:
    """CORS allowlist, tightened for production.

    Origins come from ``CORS_ALLOWED_ORIGINS`` (comma-separated). In
    production (``ENVIRONMENT=production``) a wildcard (``*``) or any
    localhost origin is dropped — a wildcard with ``allow_credentials``
    would let any site make credentialed requests. If nothing survives,
    the list falls back to the single deployed Vercel frontend origin
    so a misconfigured env cannot silently open CORS up.
    """
    raw = os.environ.get("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    if os.environ.get("ENVIRONMENT", "development").lower() == "production":
        kept = [o for o in origins if o != "*" and "localhost" not in o and "127.0.0.1" not in o]
        dropped = [o for o in origins if o not in kept]
        if dropped:
            logger.warning("Production CORS: dropped unsafe origins: %s", dropped)
        origins = kept or [PROD_FRONTEND_ORIGIN]
        if not kept:
            logger.warning("Production CORS: allowlist empty after tightening; "
                           "falling back to %s only.", PROD_FRONTEND_ORIGIN)
    return origins


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds security headers to every response."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["Strict-Transport-Security"] = (
            "max-age=63072000; includeSubDomains; preload")
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
        path = request.url.path
        if any(path == p or path.startswith(p + "/") for p in _DOCS_PATHS):
            response.headers["Content-Security-Policy"] = CSP_DOCS
        else:
            response.headers["Content-Security-Policy"] = CSP_API
        return response


class JsonBodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rejects oversized JSON request bodies with 413.

    Checked from the Content-Length header (no body buffering), so a
    client that lies about length or streams chunked without a length
    can bypass this one check — the documents upload endpoint enforces
    its own streaming cap, and the remaining JSON endpoints are
    additionally bounded by Pydantic max_length validators. Defence in
    depth, not a single point of trust.
    """

    async def dispatch(self, request: Request, call_next):
        content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if content_type == "application/json" or content_type.endswith("+json"):
            length = request.headers.get("content-length")
            if length is not None:
                try:
                    if int(length) > MAX_JSON_BODY_BYTES:
                        return JSONResponse(
                            status_code=413,
                            content={"detail": "Request body too large"},
                        )
                except ValueError:
                    pass
            else:
                # Chunked / no length (audit L2): buffer with a hard cap
                # and replay the body to the downstream app.
                body = b""
                async for chunk in request.stream():
                    body += chunk
                    if len(body) > MAX_JSON_BODY_BYTES:
                        return JSONResponse(
                            status_code=413,
                            content={"detail": "Request body too large"},
                        )
                request._body = body  # Starlette replay for downstream
        return await call_next(request)


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Last-resort 500 handler: a generic message + an error id, never
    exception text, SQL, file paths or stack traces. The full traceback
    is logged server-side so the error is still diagnosable."""
    error_id = str(uuid.uuid4())
    logger.exception("Unhandled error %s %s error_id=%s",
                     request.method, request.url.path, error_id)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error_id": error_id},
    )
