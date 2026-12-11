"""Document storage adapter — Supabase Storage (private bucket).

The API never stores file bytes in the database and never returns a
public URL. Files live in a private Supabase Storage bucket; downloads
go through short-lived signed URLs only.

Configuration (env):
    SUPABASE_URL                  e.g. https://<project>.supabase.co
    SUPABASE_SERVICE_ROLE_KEY     service-role key (server-side only,
                                  NEVER the anon key, never shipped to
                                  the frontend, never committed)
    STORAGE_BUCKET                default: private-theses

When the credentials are absent, ``storage_configured()`` is False and
the documents router answers 503 "storage not configured" — an upload
is NEVER recorded as successful when the bytes were not stored.
"""
from __future__ import annotations

import os

import httpx

BUCKET = os.environ.get("STORAGE_BUCKET", "private-theses")


class StorageNotConfigured(RuntimeError):
    """Raised when no storage credentials are present."""


class StorageError(RuntimeError):
    """Raised when the storage backend rejects an operation."""


def storage_configured() -> bool:
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))


def _base_url() -> str:
    return os.environ["SUPABASE_URL"].rstrip("/")


def _headers(content_type: str | None = None) -> dict[str, str]:
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {"Authorization": f"Bearer {key}", "apikey": key}
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def upload_file(bucket: str, key: str, data: bytes, mime_type: str) -> str:
    """Upload bytes to ``bucket/key``. Returns the storage key on success."""
    if not storage_configured():
        raise StorageNotConfigured(
            "Document storage is not configured: set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY (see docs/.env.example)."
        )
    url = f"{_base_url()}/storage/v1/object/{bucket}/{key}"
    try:
        resp = httpx.post(url, content=data, headers=_headers(mime_type), timeout=60)
    except httpx.HTTPError as exc:
        raise StorageError(f"Storage upload failed: {exc}") from exc
    if resp.status_code not in (200, 201):
        raise StorageError(f"Storage upload rejected ({resp.status_code}): {resp.text[:200]}")
    return key


def download_file(bucket: str, key: str) -> bytes:
    """Re-read the real bytes of a stored object (used by the staged
    upload verify step: verification runs against the bytes actually
    in storage, never against what the client claims it uploaded)."""
    if not storage_configured():
        raise StorageNotConfigured(
            "Document storage is not configured: set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY (see docs/.env.example)."
        )
    url = f"{_base_url()}/storage/v1/object/{bucket}/{key}"
    try:
        resp = httpx.get(url, headers=_headers(), timeout=60)
    except httpx.HTTPError as exc:
        raise StorageError(f"Storage download failed: {exc}") from exc
    if resp.status_code != 200:
        raise StorageError(f"Storage download rejected ({resp.status_code}): {resp.text[:200]}")
    return resp.content


def create_signed_url(bucket: str, key: str, expires_in_seconds: int = 300) -> str:
    """Short-lived signed download URL for a private object (default 5 min)."""
    if not storage_configured():
        raise StorageNotConfigured(
            "Document storage is not configured: set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY (see docs/.env.example)."
        )
    url = f"{_base_url()}/storage/v1/object/sign/{bucket}/{key}"
    try:
        resp = httpx.post(url, json={"expiresIn": expires_in_seconds},
                          headers=_headers("application/json"), timeout=30)
    except httpx.HTTPError as exc:
        raise StorageError(f"Signed-URL request failed: {exc}") from exc
    if resp.status_code != 200:
        raise StorageError(f"Signed-URL request rejected ({resp.status_code}): {resp.text[:200]}")
    signed_path = resp.json().get("signedURL", "")
    return f"{_base_url()}/storage/v1{signed_path}"
