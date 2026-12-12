"""Document storage adapter + status/abort behaviour.

The Supabase REST calls are exercised against a fake httpx transport
(no real Supabase in tests): correct private-bucket URLs, service-role
headers, signed-URL handling, delete, and error messages that never
leak the key or provider body. Router-level: storage-status truth,
aborted sessions remove their bytes, download authorisation.
"""
import hashlib

import httpx
import pytest

from _api_helpers import build_client, stu1_h, stu2_h, MINIMAL_PDF
import app.models as models
from app import storage


@pytest.fixture()
def api():
    client, db, ids = build_client()
    yield client, db, ids


def _fake_httpx(monkeypatch, handler):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return handler(method, url, kwargs)

    monkeypatch.setattr(storage.httpx, "post",
                        lambda url, **kw: fake_request("POST", url, **kw))
    monkeypatch.setattr(storage.httpx, "get",
                        lambda url, **kw: fake_request("GET", url, **kw))
    monkeypatch.setattr(storage.httpx, "request",
                        lambda method, url, **kw: fake_request(method, url, **kw))
    return calls


def _configure(monkeypatch, bucket=None):
    monkeypatch.setenv("SUPABASE_URL", "https://proj.example.supabase.co/")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role-test-key")
    if bucket is None:
        monkeypatch.delenv("SUPABASE_STORAGE_BUCKET", raising=False)
        monkeypatch.delenv("STORAGE_BUCKET", raising=False)
    else:
        monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", bucket)


def test_bucket_name_default_and_env(monkeypatch):
    _configure(monkeypatch)
    assert storage.bucket_name() == "thesistrack-docs"
    _configure(monkeypatch, bucket="custom-bucket")
    assert storage.bucket_name() == "custom-bucket"


def test_upload_download_sign_delete_urls_and_headers(monkeypatch):
    _configure(monkeypatch)
    responses = {
        "POST": httpx.Response(201, json={"Key": "x"}),
        "GET": httpx.Response(200, content=b"%PDF-bytes"),
        "DELETE": httpx.Response(200, json=[]),
    }

    def handler(method, url, kwargs):
        if "/object/sign/" in url:
            return httpx.Response(200, json={
                "signedURL": "/object/sign/thesistrack-docs/k?token=abc"})
        return responses[method]

    calls = _fake_httpx(monkeypatch, handler)
    key = "tenants/t-gu/cases/case-1/sessions/s1/thesis final.pdf"
    storage.upload_file(storage.bucket_name(), key, b"%PDF-bytes",
                        "application/pdf")
    assert storage.download_file("thesistrack-docs", key) == b"%PDF-bytes"
    url = storage.create_signed_url("thesistrack-docs", key, 300)
    assert url == ("https://proj.example.supabase.co/storage/v1"
                   "/object/sign/thesistrack-docs/k?token=abc")
    storage.delete_file("thesistrack-docs", key)

    upload_call = calls[0]
    assert upload_call[1] == (
        "https://proj.example.supabase.co/storage/v1/object/"
        "thesistrack-docs/tenants/t-gu/cases/case-1/sessions/s1/"
        "thesis%20final.pdf")
    assert upload_call[2]["headers"]["Authorization"] == \
        "Bearer service-role-test-key"
    assert upload_call[2]["headers"]["Content-Type"] == "application/pdf"
    sign_call = [c for c in calls if "/object/sign/" in c[1]][0]
    assert sign_call[2]["json"] == {"expiresIn": 300}
    delete_call = [c for c in calls if c[0] == "DELETE"][0]
    assert delete_call[2]["json"] == {"prefixes": [key]}


def test_storage_errors_never_leak_key_or_body(monkeypatch):
    _configure(monkeypatch)
    _fake_httpx(monkeypatch, lambda m, u, kw: httpx.Response(
        403, text="denied for service-role-test-key details"))
    with pytest.raises(storage.StorageError) as exc:
        storage.upload_file("thesistrack-docs", "k", b"x", "application/pdf")
    assert "service-role-test-key" not in str(exc.value)
    assert "denied" not in str(exc.value)
    assert "403" in str(exc.value)


def test_unconfigured_storage_raises(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    assert storage.storage_configured() is False
    with pytest.raises(storage.StorageNotConfigured):
        storage.upload_file("thesistrack-docs", "k", b"x", "application/pdf")


def test_storage_status_endpoint(api, monkeypatch):
    client, db, ids = api
    monkeypatch.setattr(storage, "storage_configured", lambda: False)
    r = client.get("/api/v1/documents/storage-status", headers=stu1_h())
    assert r.status_code == 200, r.text
    assert r.json() == {"configured": False, "bucket": None}

    monkeypatch.setattr(storage, "storage_configured", lambda: True)
    monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "thesistrack-docs")
    r = client.get("/api/v1/documents/storage-status", headers=stu1_h())
    assert r.json() == {"configured": True, "bucket": "thesistrack-docs"}

    r = client.get("/api/v1/documents/storage-status")
    assert r.status_code == 401


def _fake_storage(monkeypatch):
    store = {}
    deleted = []

    def fake_upload(bucket, key, data, mime):
        store[key] = (bucket, data, mime)
        return key

    def fake_download(bucket, key):
        return store[key][1]

    def fake_delete(bucket, key):
        deleted.append((bucket, key))
        store.pop(key, None)

    def fake_signed(bucket, key, expires=300):
        return f"https://storage.example.test/signed/{key}?expires={expires}"

    monkeypatch.setattr(storage, "upload_file", fake_upload)
    monkeypatch.setattr(storage, "download_file", fake_download)
    monkeypatch.setattr(storage, "delete_file", fake_delete)
    monkeypatch.setattr(storage, "create_signed_url", fake_signed)
    monkeypatch.setattr(storage, "storage_configured", lambda: True)
    return store, deleted


def test_staged_upload_lands_in_configured_bucket(api, monkeypatch):
    client, db, ids = api
    store, _deleted = _fake_storage(monkeypatch)
    monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "thesistrack-docs")
    r = client.post("/api/v1/documents/upload-sessions", headers=stu1_h(), json={
        "case_id": ids["case1"], "category": "thesis",
        "file_name": "thesis.pdf", "declared_size_bytes": len(MINIMAL_PDF),
        "declared_sha256": hashlib.sha256(MINIMAL_PDF).hexdigest(),
        "declared_mime_type": "application/pdf"})
    assert r.status_code == 201, r.text
    session_id = r.json()["id"]
    r = client.post(
        f"/api/v1/documents/upload-sessions/{session_id}/upload",
        headers=stu1_h(),
        files={"file": ("thesis.pdf", MINIMAL_PDF, "application/pdf")})
    assert r.status_code == 200, r.text
    r = client.post(
        f"/api/v1/documents/upload-sessions/{session_id}/verify",
        headers=stu1_h())
    assert r.status_code == 200, r.text
    doc = db.query(models.ThesisDocument).first()
    assert doc.storage_bucket == "thesistrack-docs"
    assert doc.storage_key.startswith(
        f"tenants/t-gu/cases/{ids['case1']}/sessions/")
    assert store[doc.storage_key][0] == "thesistrack-docs"


def test_abort_session_deletes_uploaded_bytes(api, monkeypatch):
    client, db, ids = api
    store, deleted = _fake_storage(monkeypatch)
    r = client.post("/api/v1/documents/upload-sessions", headers=stu1_h(), json={
        "case_id": ids["case1"], "category": "thesis",
        "file_name": "thesis.pdf", "declared_size_bytes": len(MINIMAL_PDF),
        "declared_sha256": hashlib.sha256(MINIMAL_PDF).hexdigest(),
        "declared_mime_type": "application/pdf"})
    session_id = r.json()["id"]
    r = client.post(
        f"/api/v1/documents/upload-sessions/{session_id}/upload",
        headers=stu1_h(),
        files={"file": ("thesis.pdf", MINIMAL_PDF, "application/pdf")})
    assert r.status_code == 200, r.text
    assert len(store) == 1
    r = client.post(
        f"/api/v1/documents/upload-sessions/{session_id}/abort",
        headers=stu1_h())
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "aborted"
    assert len(deleted) == 1
    assert store == {}  # bytes gone, no document record created
    assert db.query(models.ThesisDocument).count() == 0


def test_download_other_student_denied(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = client.post("/api/v1/documents/upload", headers=stu1_h(),
                    files={"file": ("thesis.pdf", MINIMAL_PDF,
                                    "application/pdf")},
                    data={"case_id": ids["case1"], "category": "thesis"})
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    # Owner gets a signed URL; another student in the same tenant not.
    r = client.get(f"/api/v1/documents/{doc_id}/download", headers=stu1_h())
    assert r.status_code == 200, r.text
    assert r.json()["expires_in_seconds"] == 300
    r = client.get(f"/api/v1/documents/{doc_id}/download", headers=stu2_h())
    assert r.status_code == 403
    r = client.get(f"/api/v1/documents/{doc_id}", headers=stu2_h())
    assert r.status_code == 403
