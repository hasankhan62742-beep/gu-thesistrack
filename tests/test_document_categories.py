"""Every workflow required-document key must be satisfiable: either an
uploadable Document Center category or a recorded system record.
Regression: stage 20 evaluation_report had no upload option (15 Dec 2026).
"""
from app.routers.documents import ALLOWED_CATEGORIES
from app.services import workflow as wf
from app.services.transitions import _DOC_CATEGORY

RECORD_KEYS = {"basr_decision", "progress_report", "evaluation_report", "viva_result"}
NON_BLOCKING = {"topic_proposal", "recommendation_letter"}


def test_all_required_doc_keys_have_upload_category_or_record():
    keys = {k for s in wf.DEFAULT_STAGES for k in s.required_documents}
    for key in keys:
        assert key in RECORD_KEYS | NON_BLOCKING or _DOC_CATEGORY.get(key) in ALLOWED_CATEGORIES, key


def test_evaluation_and_viva_uploadable():
    for cat in ("evaluation_report", "viva_result", "topic_proposal",
                "recommendation_letter", "progress_report", "corrected_thesis"):
        assert cat in ALLOWED_CATEGORIES
    for cat in ("evaluation_report", "viva_result", "progress_report", "corrected_thesis"):
        assert _DOC_CATEGORY[cat] == cat


# --- assigned examiner evaluation_report upload (rehearsal 16 Dec 2026) ---
import hashlib

import pytest

from _api_helpers import build_client
from app.auth import create_access_token, hash_password
import app.models as models

PDF = b"%PDF-1.4\n% examiner report\n"


@pytest.fixture()
def exam_api():
    client, db, ids = build_client()
    db.add(models.Role(id="role-external_examiner", name="external_examiner",
                       label="external_examiner"))
    db.flush()
    u = models.User(id="u-exam1", email="exam1@gu-thesistrack.edu.pk",
                    password_hash=hash_password("Pass1234"),
                    full_name="Dr Examiner", tenant_id="t-gu")
    db.add(u)
    db.flush()
    db.add(models.UserRole(user_id=u.id, role_id="role-external_examiner",
                           tenant_id="t-gu"))
    db.add(models.ExaminerAssignment(
        id="asg-1", tenant_id="t-gu", case_id="case-1",
        examiner_user_id=u.id, examiner_name="Dr Examiner",
        examiner_type="external", status="assigned"))
    db.commit()
    tok = create_access_token({"sub": u.id, "email": u.email,
                               "tenant_id": "t-gu",
                               "roles": ["external_examiner"]})
    yield client, {"Authorization": f"Bearer {tok}"}


def _session(client, h, case_id, category):
    return client.post("/api/v1/documents/upload-sessions", headers=h, json={
        "case_id": case_id, "category": category,
        "file_name": "evaluation.pdf",
        "declared_size_bytes": len(PDF),
        "declared_sha256": hashlib.sha256(PDF).hexdigest(),
        "declared_mime_type": "application/pdf"})


def test_assigned_examiner_can_upload_evaluation_report(exam_api):
    client, h = exam_api
    r = _session(client, h, "case-1", "evaluation_report")
    assert r.status_code == 201, r.text


def test_assigned_examiner_cannot_upload_other_categories(exam_api):
    client, h = exam_api
    r = _session(client, h, "case-1", "thesis")
    assert r.status_code == 403, r.text


def test_unassigned_examiner_cannot_upload_evaluation_report(exam_api):
    client, h = exam_api
    r = _session(client, h, "case-2", "evaluation_report")
    assert r.status_code == 403, r.text
