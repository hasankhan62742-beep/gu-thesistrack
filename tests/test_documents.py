"""Documents router: upload validation, versioning, access control, downloads.

Storage is NOT configured in this environment, so the real-path tests use
a monkeypatched in-memory fake adapter; the unconfigured path must answer
503 and create no record.
"""
import pytest

from _api_helpers import (
    build_client, admin_h, stu1_h, stu1_h_no_claim, stu2_h, other_h,
    MINIMAL_PDF, fake_docx_bytes,
)
import app.models as models
from app.routers import documents as doc_router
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

    def fake_signed(bucket, key, expires=300):
        return f"https://storage.example.test/signed/{key}?expires={expires}"

    monkeypatch.setattr(storage, "upload_file", fake_upload)
    monkeypatch.setattr(storage, "create_signed_url", fake_signed)
    monkeypatch.setattr(storage, "storage_configured", lambda: True)
    return store


def _upload(client, headers, case_id, content, filename, content_type, category="thesis"):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, content_type)},
        data={"case_id": case_id, "category": category},
        headers=headers,
    )


def test_upload_unauthenticated_401(api):
    client, db, ids = api
    r = _upload(client, {}, ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r.status_code == 401


def test_upload_storage_not_configured_503_and_no_record(api, monkeypatch):
    client, db, ids = api
    monkeypatch.setattr(storage, "storage_configured", lambda: False)
    r = _upload(client, stu1_h(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r.status_code == 503
    assert db.query(models.ThesisDocument).count() == 0  # never a fake success


def test_upload_pdf_happy_path_and_versioning(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r1 = _upload(client, stu1_h(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r1.status_code == 201, r1.text
    assert r1.json()["version"] == 1
    assert r1.json()["mime_type"] == "application/pdf"
    doc_id = r1.json()["id"]
    r2 = _upload(client, stu1_h(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r2.status_code == 201 and r2.json()["version"] == 2
    assert r2.json()["id"] == doc_id
    versions = client.get(f"/api/v1/documents/{doc_id}/versions", headers=stu1_h())
    assert versions.status_code == 200 and len(versions.json()) == 2
    assert versions.json()[0]["receipt_hash"] is not None


def test_upload_docx_accepted(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _upload(client, stu1_h(), ids["case1"], fake_docx_bytes(), "thesis.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert r.status_code == 201, r.text


def test_upload_exe_rejected_415(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _upload(client, stu1_h(), ids["case1"], b"MZ\x90\x00evil-binary", "evil.exe",
                "application/octet-stream")
    assert r.status_code == 415
    assert db.query(models.ThesisDocument).count() == 0


def test_upload_pdf_extension_but_zip_content_rejected_415(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _upload(client, stu1_h(), ids["case1"], fake_docx_bytes(), "fake.pdf", "application/pdf")
    assert r.status_code == 415  # declared PDF, content is DOCX


def test_upload_oversized_rejected_413(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    monkeypatch.setattr(doc_router, "MAX_BYTES", 10)
    r = _upload(client, stu1_h(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r.status_code == 413


def test_upload_other_tenant_student_403(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _upload(client, other_h(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r.status_code == 403


def test_upload_other_students_case_same_tenant_403(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _upload(client, stu2_h(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r.status_code == 403


def test_upload_works_without_student_id_claim(api, monkeypatch):
    """Old tokens without student_id still resolve the student from the DB."""
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _upload(client, stu1_h_no_claim(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    assert r.status_code == 201, r.text


def test_download_signed_url_only(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    r = _upload(client, stu1_h(), ids["case1"], MINIMAL_PDF, "thesis.pdf", "application/pdf")
    doc_id = r.json()["id"]
    dl = client.get(f"/api/v1/documents/{doc_id}/download", headers=stu1_h())
    assert dl.status_code == 200
    assert dl.json()["download_url"].startswith("https://storage.example.test/signed/")
    assert dl.json()["expires_in_seconds"] == 300
    # other-tenant student may not download it
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=other_h()).status_code == 403
    # unauthenticated may not download it
    assert client.get(f"/api/v1/documents/{doc_id}/download").status_code == 401


def test_list_documents_scoped(api, monkeypatch):
    client, db, ids = api
    _fake_storage(monkeypatch)
    _upload(client, stu1_h(), ids["case1"], MINIMAL_PDF, "a.pdf", "application/pdf")
    assert len(client.get("/api/v1/documents", headers=stu1_h()).json()) == 1
    assert client.get("/api/v1/documents", headers=stu2_h()).json() == []
    assert len(client.get("/api/v1/documents", headers=admin_h()).json()) == 1
    assert client.get("/api/v1/documents").status_code == 401
