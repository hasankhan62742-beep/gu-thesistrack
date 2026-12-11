"""Staged upload sessions (borrow #1): verify rejects bad bytes, and no
document metadata exists before verification passes.
"""
import hashlib
import io
import zipfile
from datetime import datetime, timedelta, timezone

import pytest

from _api_helpers import (
    build_client, admin_h, stu1_h, stu2_h, MINIMAL_PDF, fake_docx_bytes,
)
import app.models as models
from app import storage


@pytest.fixture()
def api():
    client, db, ids = build_client()
    yield client, db, ids


def _fake_storage(monkeypatch):
    store = {}

    def fake_upload(bucket, key, data, mime):
        store[key] = (data, mime)
        return key

    def fake_download(bucket, key):
        if key not in store:
            raise storage.StorageError("object not found")
        return store[key][0]

    monkeypatch.setattr(storage, "upload_file", fake_upload)
    monkeypatch.setattr(storage, "download_file", fake_download)
    monkeypatch.setattr(storage, "storage_configured", lambda: True)
    return store


def _create_session(client, headers, case_id, data, filename="thesis.pdf",
                    mime="application/pdf", category="thesis", size=None, sha=None):
    return client.post("/api/v1/documents/upload-sessions", json={
        "case_id": case_id, "category": category, "file_name": filename,
        "declared_size_bytes": size if size is not None else len(data),
        "declared_sha256": sha or hashlib.sha256(data).hexdigest(),
        "declared_mime_type": mime,
    }, headers=headers)


def _upload_bytes(client, headers, session_id, data, filename="thesis.pdf", mime="application/pdf"):
    return client.post(f"/api/v1/documents/upload-sessions/{session_id}/upload",
                       files={"file": (filename, data, mime)}, headers=headers)


def _verify(client, headers, session_id):
    return client.post(f"/api/v1/documents/upload-sessions/{session_id}/verify", headers=headers)


def _full_flow(client, headers, case_id, data, **kw):
    r = _create_session(client, headers, case_id, data, **kw)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    r = _upload_bytes(client, headers, sid, data,
                      filename=kw.get("filename", "thesis.pdf"),
                      mime=kw.get("mime", "application/pdf"))
    assert r.status_code == 200, r.text
    return sid


def test_happy_path_creates_document_only_at_verify(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _create_session(client, stu1_h(), ids["case1"], MINIMAL_PDF)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    assert r.json()["status"] == "created"
    assert db.query(models.ThesisDocument).count() == 0  # no metadata yet
    r = _upload_bytes(client, stu1_h(), sid, MINIMAL_PDF)
    assert r.status_code == 200 and r.json()["status"] == "uploaded"
    assert db.query(models.ThesisDocument).count() == 0  # STILL no metadata
    r = _verify(client, stu1_h(), sid)
    assert r.status_code == 200, r.text
    assert r.json()["mime_type"] == "application/pdf"
    assert db.query(models.ThesisDocument).count() == 1
    assert db.query(models.UploadSession).first().status == "verified"
    assert db.query(models.DocumentVersion).count() == 1


def test_verify_rejects_wrong_size(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    sid = _full_flow(client, stu1_h(), ids["case1"], MINIMAL_PDF, size=len(MINIMAL_PDF) + 5)
    r = _verify(client, stu1_h(), sid)
    assert r.status_code == 422, r.text
    assert "Size mismatch" in r.text
    assert db.query(models.ThesisDocument).count() == 0
    assert db.query(models.UploadSession).first().status == "failed"


def test_verify_rejects_wrong_checksum(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    sid = _full_flow(client, stu1_h(), ids["case1"], MINIMAL_PDF, sha="0" * 64)
    r = _verify(client, stu1_h(), sid)
    assert r.status_code == 422, r.text
    assert "Checksum mismatch" in r.text
    assert db.query(models.ThesisDocument).count() == 0


def test_verify_rejects_wrong_magic_type(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    # Declared PDF, but the bytes are really a DOCX.
    docx = fake_docx_bytes()
    sid = _full_flow(client, stu1_h(), ids["case1"], docx, filename="thesis.pdf",
                     mime="application/pdf")
    r = _verify(client, stu1_h(), sid)
    assert r.status_code == 422, r.text
    assert "Type mismatch" in r.text
    assert db.query(models.ThesisDocument).count() == 0


def test_verify_rejects_zip_bomb_and_nested_archive(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    # DOCX-shaped ZIP with a 2 MB highly-compressible entry (ratio > 100).
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", b"\x00" * (2 * 1024 * 1024))
    bomb = buf.getvalue()
    sid = _full_flow(client, stu1_h(), ids["case1"], bomb, filename="thesis.docx",
                     mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    r = _verify(client, stu1_h(), sid)
    assert r.status_code == 422, r.text
    assert "compression ratio" in r.text
    assert db.query(models.ThesisDocument).count() == 0

    # Nested archive inside a DOCX.
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr("word/embeddings/inner.zip", b"PK\x03\x04fake")
    nested = buf.getvalue()
    sid = _full_flow(client, stu1_h(), ids["case1"], nested, filename="thesis.docx",
                     mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    r = _verify(client, stu1_h(), sid)
    assert r.status_code == 422, r.text
    assert "Nested archive" in r.text
    assert db.query(models.ThesisDocument).count() == 0


def test_expired_session_cannot_be_verified(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    sid = _full_flow(client, stu1_h(), ids["case1"], MINIMAL_PDF)
    # Expire the session after the bytes landed.
    s = db.query(models.UploadSession).first()
    s.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    r = _verify(client, stu1_h(), sid)
    assert r.status_code == 410, r.text
    assert db.query(models.ThesisDocument).count() == 0


def test_verify_before_upload_409_and_abort(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _create_session(client, stu1_h(), ids["case1"], MINIMAL_PDF)
    sid = r.json()["id"]
    assert _verify(client, stu1_h(), sid).status_code == 409
    r = client.post(f"/api/v1/documents/upload-sessions/{sid}/abort", headers=stu1_h())
    assert r.status_code == 200 and r.json()["status"] == "aborted"
    assert _verify(client, stu1_h(), sid).status_code == 409
    assert db.query(models.ThesisDocument).count() == 0


def test_create_session_validation(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    # Unsupported declared type.
    r = _create_session(client, stu1_h(), ids["case1"], b"MZ\x90\x00",
                        mime="application/octet-stream")
    assert r.status_code == 415
    # Oversized declared size.
    r = _create_session(client, stu1_h(), ids["case1"], MINIMAL_PDF,
                        size=26 * 1024 * 1024)
    assert r.status_code == 413
    # Other student's case.
    r = _create_session(client, stu2_h(), ids["case1"], MINIMAL_PDF)
    assert r.status_code == 403
    # Unauthenticated.
    r = _create_session(client, {}, ids["case1"], MINIMAL_PDF)
    assert r.status_code == 401


def test_cleanup_expires_stale_sessions(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _create_session(client, stu1_h(), ids["case1"], MINIMAL_PDF)
    sid = r.json()["id"]
    s = db.query(models.UploadSession).first()
    s.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    r = client.post("/api/v1/admin/upload-sessions/cleanup", headers=admin_h())
    assert r.status_code == 200 and r.json()["expired"] == 1
    assert db.query(models.UploadSession).first().status == "expired"
    assert client.post("/api/v1/admin/upload-sessions/cleanup", headers=stu1_h()).status_code == 403
