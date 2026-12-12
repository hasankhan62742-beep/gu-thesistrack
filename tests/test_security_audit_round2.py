"""Audit Round 2 (12 Dec 2026) regression tests.

Each test pins a finding from docs/SECURITY_AUDIT_2026-12-12.md so the
hole cannot silently reopen.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _api_helpers import build_client, admin_h, stu1_h, stu2_h, sup1_h, coord_h, auth_headers
import app.models as models
from app.auth import create_access_token


def _no_role_h():
    return auth_headers("u-stu2", "stu2@gu-thesistrack.edu.pk", "t-gu", [])


# C1 — MFA challenge token must not work as an access token.
def test_mfa_token_rejected_as_bearer():
    client, db, ids = build_client()
    mfa = create_access_token({
        "sub": "u-admin", "email": "admin@gu-thesistrack.edu.pk",
        "tenant_id": "t-gu", "roles": ["university_admin"],
        "purpose": "mfa", "type": "mfa"}, expires_minutes=5)
    h = {"Authorization": f"Bearer {mfa}"}
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401
    assert client.get("/api/v1/admin/users", headers=h).status_code == 401


# H1 — default-deny case access.
def test_unassigned_supervisor_cannot_read_case():
    client, db, ids = build_client()
    # sup1 IS assigned to case-1/case-2 in the fixture.
    assert client.get("/api/v1/research-cases/case-1", headers=sup1_h()).status_code == 200
    # A supervisor with no assignment gets 403.
    other_sup = auth_headers("u-supX", "supx@gu-thesistrack.edu.pk", "t-gu", ["supervisor"])
    assert client.get("/api/v1/research-cases/case-1", headers=other_sup).status_code == 403
    # No-role user gets 403; coordinator (cases:read) still works.
    assert client.get("/api/v1/research-cases/case-1", headers=_no_role_h()).status_code == 403
    assert client.get("/api/v1/research-cases/case-1", headers=coord_h()).status_code == 200
    # List scoping: unassigned supervisor sees nothing.
    r = client.get("/api/v1/research-cases", headers=other_sup)
    assert r.status_code == 200 and r.json() == []


def test_student_cannot_read_other_students_basr_decision():
    client, db, ids = build_client()
    from datetime import date
    db.add(models.BasrMeeting(id="m-x", tenant_id="t-gu", meeting_ref="BASR-X",
                              meeting_date=date(2026, 12, 11)))
    db.flush()
    db.add(models.BasrAgendaItem(id="ag-x", tenant_id="t-gu", meeting_id="m-x",
                                 case_id="case-1", agenda_no=1, item_type="synopsis"))
    db.flush()
    db.add(models.BasrDecision(
        id="dec-x", tenant_id="t-gu", case_id="case-1", agenda_item_id="ag-x",
        meeting_id="m-x", decision_date=date(2026, 12, 11),
        decision_type="approved", decision_maker="admin@gu-thesistrack.edu.pk"))
    db.commit()
    assert client.get("/api/v1/basr/decisions/dec-x", headers=stu1_h()).status_code == 200
    assert client.get("/api/v1/basr/decisions/dec-x", headers=stu2_h()).status_code == 403
    assert client.get("/api/v1/basr/decisions/dec-x/capabilities",
                      headers=stu2_h()).status_code == 403


# H2 — tickets/notifications default-deny.
def test_tickets_and_notifications_scoped():
    client, db, ids = build_client()
    db.add(models.SupportTicket(id="tk-1", tenant_id="t-gu", user_id="u-stu1",
                                 ticket_ref="TT-TK-1", subject="s",
                                 description="b", status="open"))
    db.add(models.Notification(id="nt-1", tenant_id="t-gu", user_id="u-stu1",
                               event_type="test", channel="in_app", title="s",
                               body="secret body", status="sent"))
    db.commit()
    assert client.get("/api/v1/support-tickets/tk-1", headers=stu2_h()).status_code == 403
    assert client.get("/api/v1/support-tickets/tk-1", headers=sup1_h()).status_code == 403
    r = client.get("/api/v1/notifications", headers=stu2_h())
    body = r.json(); items = body["items"] if isinstance(body, dict) else body
    assert all(n["id"] != "nt-1" for n in items)


# H3 — upload-session ownership.
def test_upload_session_other_user_forbidden():
    client, db, ids = build_client()
    from datetime import datetime, timedelta, timezone
    db.add(models.UploadSession(
        id="us-1", tenant_id="t-gu", case_id="case-1", created_by="u-stu1",
        file_name="thesis.pdf", category="thesis",
        storage_key="t-gu/case-1/thesis/us-1/thesis.pdf",
        declared_size_bytes=10, declared_sha256="0" * 64,
        declared_mime_type="application/pdf", status="created",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
    db.commit()
    r = client.get("/api/v1/documents/upload-sessions/us-1", headers=stu2_h())
    assert r.status_code == 403
    r = client.get("/api/v1/documents/upload-sessions/us-1", headers=stu1_h())
    assert r.status_code == 200
    assert "storage_key" not in r.json()


# H4 — university_admin cannot mint super_admin.
def test_university_admin_cannot_grant_super_admin():
    client, db, ids = build_client()
    r = client.patch("/api/v1/admin/users/u-stu1/roles",
                   json={"roles": ["student", "super_admin"]}, headers=admin_h())
    assert r.status_code == 403
    r = client.post("/api/v1/admin/users", json={
        "email": "new@gu-thesistrack.edu.pk", "full_name": "New",
        "password": "NewPass12345!", "tenant_id": "t-gu", "roles": ["super_admin"]}, headers=admin_h())
    assert r.status_code == 403


# M8 — validation errors must not echo submitted passwords.
def test_validation_error_does_not_echo_password():
    client, db, ids = build_client()
    r = client.post("/api/v1/auth/register", json={
        "full_name": "X", "email": "not-an-email", "password": "Sup3rSecret!x"})
    assert r.status_code == 422
    assert "Sup3rSecret!x" not in r.text


# M4 — notification email only to tenant users.
def test_notification_email_external_recipient_rejected():
    client, db, ids = build_client()
    r = client.post("/api/v1/notifications/send-email", json={
        "to": "victim@outside.example", "subject": "hi", "body": "hello"},
        headers=admin_h())
    assert r.status_code == 422


# H5 — MFA setup requires the password.
def test_mfa_setup_requires_password():
    client, db, ids = build_client()
    r = client.post("/api/v1/auth/mfa/setup", json={"password": "wrong"},
                    headers=admin_h())
    assert r.status_code == 401
