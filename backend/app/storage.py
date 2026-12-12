"""Document storage adapter — Supabase Storage (private bucket).

The API never stores file bytes in the database and never returns a
public URL. Files live in a PRIVATE Supabase Storage bucket under
tenant/case-scoped keys; downloads go through short-lived signed URLs
only, issued after the documents router's authorisation checks.

Configuration (env, server-side only):
    SUPABASE_URL                  e.g. https://<project>.supabase.co
    SUPABASE_SERVICE_ROLE_KEY     service-role key (NEVER the anon key,
                                  never shipped to the frontend, never
                                  committed, never logged)
    SUPABASE_STORAGE_BUCKET       private bucket name
                                  (default: thesistrack-docs;
                                  legacy STORAGE_BUCKET still honoured)

When the credentials are absent, ``storage_configured()`` is False and
the documents router answers 503 "storage not configured" — an upload
is NEVER recorded as successful when the bytes were not stored.
"""
from __future__ import annotations

import os
from urllib.parse import quote

import httpx

DEFAULT_BUCKET = "thesistrack-docs"


class StorageNotConfigured(RuntimeError):
    """Raised when no storage credentials are present."""


class StorageError(RuntimeError):
    """Raised when the storage backend rejects an operation. Messages
    carry the HTTP status only — never the service-role key, never the
    provider response body."""


def bucket_name() -> str:
    """Private bucket name from env (read at call time so deployment
    config and tests can override it without a code change)."""
    return (os.environ.get("SUPABASE_STORAGE_BUCKET")
            or os.environ.get("STORAGE_BUCKET")
            or DEFAULT_BUCKET)


# Backwards-compatible snapshot for any legacy importers; new code
# calls bucket_name() so the env var is honoured at runtime.
BUCKET = bucket_name()


def storage_configured() -> bool:
    return bool(os.environ.get("SUPABASE_URL")
                and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))


def _require_configured() -> None:
    if not storage_configured():
        raise StorageNotConfigured(
            "Document storage is not configured: set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY (see docs/.env.example)."
        )


def _base_url() -> str:
    return os.environ["SUPABASE_URL"].rstrip("/")


def _headers(content_type: str | None = None) -> dict[str, str]:
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {"Authorization": f"Bearer {key}", "apikey": key}
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def _object_url(bucket: str, key: str) -> str:
    # Quote each path segment; keys are server-generated
    # (tenants/<tenant>/cases/<case>/...) with a sanitised file name,
    # but never trust a key to be URL-safe.
    return (f"{_base_url()}/storage/v1/object/"
            f"{quote(bucket, safe='')}/{quote(key, safe='/')}")


def upload_file(bucket: str, key: str, data: bytes, mime_type: str) -> str:
    """Upload bytes to ``bucket/key``. Returns the storage key on success.
    No upsert: keys are unique per document version / upload session,
    so an existing object is never silently overwritten."""
    _require_configured()
    try:
        resp = httpx.post(_object_url(bucket, key), content=data,
                          headers=_headers(mime_type), timeout=60)
    except httpx.HTTPError as exc:
        raise StorageError("Storage upload failed (network error)") from exc
    if resp.status_code not in (200, 201):
        raise StorageError(f"Storage upload rejected ({resp.status_code})")
    return key


def download_file(bucket: str, key: str) -> bytes:
    """Re-read the real bytes of a stored object (used by the staged
    upload verify step: verification runs against the bytes actually
    in storage, never against what the client claims it uploaded)."""
    _require_configured()
    try:
        resp = httpx.get(_object_url(bucket, key), headers=_headers(),
                         timeout=60)
    except httpx.HTTPError as exc:
        raise StorageError("Storage download failed (network error)") from exc
    if resp.status_code != 200:
        raise StorageError(f"Storage download rejected ({resp.status_code})")
    return resp.content


def delete_file(bucket: str, key: str) -> None:
    """Remove one object (e.g. bytes of an aborted upload session).
    Supabase Storage bulk-delete endpoint with a single prefix."""
    _require_configured()
    url = f"{_base_url()}/storage/v1/object/{quote(bucket, safe='')}"
    try:
        resp = httpx.request("DELETE", url, json={"prefixes": [key]},
                             headers=_headers("application/json"),
                             timeout=30)
    except httpx.HTTPError as exc:
        raise StorageError("Storage delete failed (network error)") from exc
    if resp.status_code not in (200, 204):
        raise StorageError(f"Storage delete rejected ({resp.status_code})")


def create_signed_url(bucket: str, key: str, expires_in_seconds: int = 300) -> str:
    """Short-lived signed download URL for a private object (default
    5 min). The bucket stays private; this URL is the only way in and
    it expires."""
    _require_configured()
    url = (f"{_base_url()}/storage/v1/object/sign/"
           f"{quote(bucket, safe='')}/{quote(key, safe='/')}")
    try:
        resp = httpx.post(url, json={"expiresIn": expires_in_seconds},
                          headers=_headers("application/json"), timeout=30)
    except httpx.HTTPError as exc:
        raise StorageError("Signed-URL request failed (network error)") from exc
    if resp.status_code != 200:
        raise StorageError(f"Signed-URL request rejected ({resp.status_code})")
    signed_path = resp.json().get("signedURL", "")
    if not signed_path:
        raise StorageError("Signed-URL response was empty")
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path
    if not signed_path.startswith("/"):
        signed_path = "/" + signed_path
    return f"{_base_url()}/storage/v1{signed_path}"
