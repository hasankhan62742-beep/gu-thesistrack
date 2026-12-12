"""BASR decisions + workflow transitions wired live (12 Dec 2026).

Covers: transition permissions per role/relationship, skip + BASR-gate
bypass attempts, required-document gate, admin override auditing,
BASR decision effects per outcome, generated references, queue
scoping, cross-tenant / other-student denial, audit + history +
notification rows, comments and notification mark-read scoping.
"""
import pytest

from _api_helpers import (
    admin_h, auth_headers, build_client, coord_h, other_h, stu1_h, stu2_h,
    sup1_h,
)
from app.auth import hash_password
import app.models as models


@pytest.fixture()
def api():
    client, db, ids = build_client()
    # Extra roles/actors: BASR director, HoD, dean, CoE, other supervisor.
    for name in ("basr_director", "hod", "dean", "coe_staff",
                 "external_examiner", "co_supervisor"):
        if not db.query(models.Role).filter(models.Role.name == name).first():
            db.add(models.Role(id=f"role-{name}", name=name, label=name))
    db.flush()

    def _user(uid, email, role_names, tenant="t-gu"):
        u = models.User(id=uid, email=email,
                        password_hash=hash_password("Pass1234"),
                        full_name=email.split("@")[0], tenant_id=tenant,
                        is_active=True, is_verified=True)
        db.add(u)
        db.flush()
        for rn in role_names:
            db.add(models.UserRole(user_id=u.id, role_id=f"role-{rn}",
                                   tenant_id=tenant))
        return u

    _user("u-basr", "basr@gu-thesistrack.edu.pk", ["basr_director"])
    _user("u-hod", "hod@gu-thesistrack.edu.pk", ["hod"])
    _user("u-dean", "dean@gu-thesistrack.edu.pk", ["dean"])
    _user("u-coe", "coe@gu-thesistrack.edu.pk", ["coe_staff"])
    sup2 = _user("u-sup2", "sup2@gu-thesistrack.edu.pk", ["supervisor"])
    db.add(models.Supervisor(id="sup-2", user_id=sup2.id,
                             department_id="dept-1", tenant_id="t-gu"))
    db.commit()
    yield client, db, ids


def basr_h():
    return auth_headers("u-basr", "basr@gu-thesistrack.edu.pk", "t-gu",
                        ["basr_director"])


def hod_h():
    return auth_headers("u-hod", "hod@gu-thesistrack.edu.pk", "t-gu", ["hod"])


def dean_h():
    return auth_headers("u-dean", "dean@gu-thesistrack.edu.pk", "t-gu",
                        ["dean"])


def coe_h():
    return auth_headers("u-coe", "coe@gu-thesistrack.edu.pk", "t-gu",
                        ["coe_staff"])


def sup2_h():
    return auth_headers("u-sup2", "sup2@gu-thesistrack.edu.pk", "t-gu",
                        ["supervisor"])


def set_stage(db, case_id, order, status=None):
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == case_id).first()
    case.current_stage_order = order
    if status:
        case.current_status = status
    db.commit()
    return case


def add_doc(db, case_id, category):
    db.add(models.ThesisDocument(
        id=f"doc-{case_id}-{category}", tenant_id="t-gu", case_id=case_id,
        category=category, file_name=f"{category}.pdf",
        mime_type="application/pdf", file_size_bytes=100,
        storage_key=f"k/{case_id}/{category}", uploaded_by="u-stu1"))
    db.commit()


def transition(client, case_id, headers, **body):
    return client.post(f"/api/v1/research-cases/{case_id}/transition",
                       json=body, headers=headers)


# ---------------------------------------------------------- transitions
def test_coordinator_advances_stage1_and_history_audit_notification(api):
    client, db, ids = api
    set_stage(db, "case-1", 1, "not_started")
    r = transition(client, "case-1", coord_h(), action="advance")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["from_stage_order"] == 1 and body["to_stage_order"] == 2
    assert body["case"]["current_stage_order"] == 2
    assert body["case"]["current_stage_name"] == "Research Topic Submission"
    assert db.query(models.CaseStageHistory).filter(
        models.CaseStageHistory.case_id == "case-1",
        models.CaseStageHistory.action == "advance").count() == 1
    assert db.query(models.AuditLog).filter(
        models.AuditLog.action == "case.advance").count() == 1
    # Student + supervisor notified in-app (real rows).
    notes = db.query(models.Notification).filter(
        models.Notification.case_id == "case-1",
        models.Notification.event_type == "case_stage_changed").all()
    assert {n.user_id for n in notes} == {"u-stu1", "u-sup1"}


def test_wrong_role_and_unassigned_supervisor_cannot_advance(api):
    client, db, ids = api
    set_stage(db, "case-1", 5, "in_progress")  # Supervisor Review
    # Student cannot advance a supervisor-owned stage.
    r = transition(client, "case-1", stu1_h(), action="advance")
    assert r.status_code == 403, r.text
    # Unassigned supervisor cannot either (relationship scoping).
    r = transition(client, "case-1", sup2_h(), action="advance")
    assert r.status_code in (403, 404), r.text
    # Assigned supervisor can.
    r = transition(client, "case-1", sup1_h(), action="advance")
    assert r.status_code == 200, r.text
    assert r.json()["to_stage_order"] == 6


def test_student_advances_own_case_only(api):
    client, db, ids = api
    set_stage(db, "case-1", 2, "in_progress")  # topic submission, student
    # Other student: no access at all.
    r = transition(client, "case-1", stu2_h(), action="advance")
    assert r.status_code == 403, r.text
    # Own student: allowed.
    r = transition(client, "case-1", stu1_h(), action="advance")
    assert r.status_code == 200, r.text


def test_skip_and_backwards_advance_rejected(api):
    client, db, ids = api
    set_stage(db, "case-1", 1, "not_started")
    r = transition(client, "case-1", coord_h(), action="advance",
                   target_stage_order=4)
    assert r.status_code == 422 and "one stage at a time" in r.json()["detail"]
    r = transition(client, "case-1", coord_h(), action="advance",
                   target_stage_order=1)
    assert r.status_code == 422


def test_required_document_gate_and_admin_override(api):
    client, db, ids = api
    set_stage(db, "case-1", 4, "in_progress")  # Synopsis Preparation
    r = transition(client, "case-1", stu1_h(), action="advance")
    assert r.status_code == 422 and "synopsis" in r.json()["detail"]
    # Non-admin override attempt is refused.
    r = transition(client, "case-1", stu1_h(), action="advance",
                   override=True, reason="please")
    assert r.status_code == 403
    # Admin override without a reason is refused.
    r = transition(client, "case-1", admin_h(), action="advance",
                   override=True)
    assert r.status_code == 422
    # Admin override with reason works and is audited as an override.
    r = transition(client, "case-1", admin_h(), action="advance",
                   override=True, reason="Synopsis verified on paper file.")
    assert r.status_code == 200, r.text
    hist = db.query(models.CaseStageHistory).filter(
        models.CaseStageHistory.case_id == "case-1").first()
    assert hist.is_override is True
    audit = db.query(models.AuditLog).filter(
        models.AuditLog.action == "case.advance").first()
    assert "ADMIN OVERRIDE" in audit.details
    # With the document present the owner advances without override.
    set_stage(db, "case-2", 4, "in_progress")
    add_doc(db, "case-2", "synopsis")
    r = transition(client, "case-2", stu2_h(), action="advance")
    assert r.status_code == 200, r.text


def test_basr_gate_cannot_be_crossed_by_advance(api):
    client, db, ids = api
    set_stage(db, "case-1", 10, "under_review")
    for headers in (basr_h(), coord_h()):
        r = transition(client, "case-1", headers, action="advance")
        assert r.status_code == 422, r.text
        assert "BASR" in r.json()["detail"]
    # Even an admin override cannot cross the BASR gate generically.
    r = transition(client, "case-1", admin_h(), action="advance",
                   override=True, reason="urgent")
    assert r.status_code == 422


def test_return_requires_reason_and_reviewer(api):
    client, db, ids = api
    set_stage(db, "case-1", 6, "in_progress")  # Dept committee, HoD
    r = transition(client, "case-1", hod_h(), action="return",
                   target_stage_order=4)
    assert r.status_code == 422  # no reason
    r = transition(client, "case-1", stu1_h(), action="return",
                   target_stage_order=4, reason="redo")
    assert r.status_code == 403  # student cannot return own case
    r = transition(client, "case-1", hod_h(), action="return",
                   target_stage_order=4, reason="Synopsis needs revision.")
    assert r.status_code == 200, r.text
    assert r.json()["case"]["current_stage_order"] == 4


def test_dean_may_advance_hod_stage(api):
    client, db, ids = api
    set_stage(db, "case-1", 6, "in_progress")
    r = transition(client, "case-1", dean_h(), action="advance")
    assert r.status_code == 200, r.text


def test_cross_tenant_transition_denied(api):
    client, db, ids = api
    set_stage(db, "case-1", 1, "not_started")
    r = transition(client, "case-1", other_h(), action="advance")
    assert r.status_code == 403
    r = client.post("/api/v1/research-cases/case-1/transition",
                    json={"action": "advance"})
    assert r.status_code == 401


def test_capabilities_reflect_transition_rules(api):
    client, db, ids = api
    set_stage(db, "case-1", 10, "under_review")
    r = client.get("/api/v1/research-cases/case-1/capabilities",
                   headers=basr_h())
    body = r.json()
    assert body["current_stage_order"] == 10
    assert "record_basr_decision" in body["allowedActions"]
    blocked = {b["action"]: b["reason"] for b in body["blockedActions"]}
    assert "BASR gate" in blocked["advance_stage"]


# ------------------------------------------------------------- BASR
def decide(client, headers, case_id="case-1", **body):
    payload = {"case_id": case_id, "decision_type": "approved"}
    payload.update(body)
    return client.post("/api/v1/basr/decisions", json=payload,
                       headers=headers)


def test_basr_approved_advances_past_gate_with_ref_and_notifications(api):
    client, db, ids = api
    set_stage(db, "case-1", 9, "under_review")
    r = decide(client, basr_h(), remarks="Synopsis approved.",
               decision_maker="Forged Name", approval_ref="GU-BASR/1999/999")
    assert r.status_code == 201, r.text
    body = r.json()
    # Reference generated server-side; maker from JWT, never the body.
    assert body["approval_ref"].startswith("GU-BASR/")
    assert body["approval_ref"] != "GU-BASR/1999/999"
    assert body["decision_maker"] == "basr@gu-thesistrack.edu.pk"
    assert body["current_stage_order"] == 11
    assert body["current_status"] == "in_progress"
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == "case-1").first()
    assert case.current_stage_order == 11
    assert case.basr_ref == body["approval_ref"]
    assert db.query(models.AuditLog).filter(
        models.AuditLog.action == "basr.decision").count() == 1
    notes = db.query(models.Notification).filter(
        models.Notification.event_type == "basr_decision_recorded").all()
    assert {n.user_id for n in notes} == {"u-stu1", "u-sup1"}
    # Queue no longer contains the decided case.
    q = client.get("/api/v1/basr/queue", headers=basr_h())
    assert q.status_code == 200
    assert "case-1" not in [i["id"] for i in q.json()]


def test_basr_approved_with_conditions_requires_and_records_conditions(api):
    client, db, ids = api
    set_stage(db, "case-1", 8, "submitted")
    r = decide(client, basr_h(),
               decision_type="approved_with_conditions")
    assert r.status_code == 422
    r = decide(client, basr_h(),
               decision_type="approved_with_conditions",
               conditions="Add a second data source.",
               remarks="Approved subject to condition.")
    assert r.status_code == 201, r.text
    assert r.json()["conditions"] == "Add a second data source."
    assert r.json()["current_stage_order"] == 11


def test_basr_revision_deferred_rejected_effects(api):
    client, db, ids = api
    set_stage(db, "case-1", 9, "under_review")
    r = decide(client, basr_h(), decision_type="revision_required")
    assert r.status_code == 422  # remarks required
    r = decide(client, basr_h(), decision_type="deferred",
               remarks="Awaiting external member.")
    assert r.status_code == 201, r.text
    assert r.json()["current_status"] == "under_review"
    assert r.json()["current_stage_order"] == 9  # stays queued
    q = client.get("/api/v1/basr/queue", headers=basr_h()).json()
    assert "case-1" in [i["id"] for i in q]
    assert q[0]["previous_decisions"] == 1
    r = decide(client, basr_h(), decision_type="revision_required",
               remarks="Methodology section must be rewritten.")
    assert r.status_code == 201, r.text
    assert r.json()["current_stage_order"] == 4
    assert r.json()["current_status"] == "revision_requested"
    # Back in the queue at stage 9, then rejected -> closed.
    set_stage(db, "case-1", 9, "under_review")
    r = decide(client, basr_h(), decision_type="rejected",
               remarks="Topic outside department scope.")
    assert r.status_code == 201, r.text
    assert r.json()["current_status"] == "rejected"
    # Closed case: no further transitions or decisions.
    r = transition(client, "case-1", basr_h(), action="advance")
    assert r.status_code == 422
    r = decide(client, basr_h())
    assert r.status_code == 422


def test_basr_decision_role_and_state_guards(api):
    client, db, ids = api
    set_stage(db, "case-1", 9, "under_review")
    # Student / supervisor / coordinator / HoD cannot decide.
    for headers in (stu1_h(), sup1_h(), coord_h(), hod_h()):
        r = decide(client, headers)
        assert r.status_code == 403, r.text
    # Case outside BASR stages cannot be decided.
    set_stage(db, "case-2", 5, "in_progress")
    r = decide(client, basr_h(), case_id="case-2")
    assert r.status_code == 422
    # Cross-tenant case id is not visible.
    r = decide(client, basr_h(), case_id="case-9")
    assert r.status_code == 422
    # Unauthenticated.
    r = client.post("/api/v1/basr/decisions",
                    json={"case_id": "case-1", "decision_type": "approved"})
    assert r.status_code == 401
    # Queue is staff-only.
    assert client.get("/api/v1/basr/queue",
                      headers=stu1_h()).status_code == 403


def test_basr_decisions_list_scoping(api):
    client, db, ids = api
    set_stage(db, "case-1", 9, "under_review")
    assert decide(client, basr_h(), remarks="ok").status_code == 201
    # Owning student sees it; other student does not.
    mine = client.get("/api/v1/basr/decisions", headers=stu1_h()).json()
    assert len(mine) == 1 and mine[0]["case_ref"] == "TT-GU-2026-0001"
    theirs = client.get("/api/v1/basr/decisions", headers=stu2_h()).json()
    assert theirs == []
    staff = client.get("/api/v1/basr/decisions", headers=basr_h()).json()
    assert len(staff) == 1


# ------------------------------------------- comments + mark-read
def test_case_comments_persist_and_scope(api):
    client, db, ids = api
    r = client.post("/api/v1/research-cases/case-1/comments",
                    json={"body": "Please revise chapter 2."},
                    headers=sup1_h())
    assert r.status_code == 201, r.text
    assert r.json()["author_role"] == "supervisor"
    r = client.get("/api/v1/research-cases/case-1/comments",
                   headers=stu1_h())
    assert r.status_code == 200
    assert [c["body"] for c in r.json()] == ["Please revise chapter 2."]
    # Other student / cross-tenant: denied both ways.
    assert client.get("/api/v1/research-cases/case-1/comments",
                      headers=stu2_h()).status_code == 403
    assert client.post("/api/v1/research-cases/case-1/comments",
                       json={"body": "hi"},
                       headers=other_h()).status_code == 403
    assert db.query(models.AuditLog).filter(
        models.AuditLog.action == "case.comment").count() == 1


def test_notification_mark_read_persists_and_scopes(api):
    client, db, ids = api
    db.add(models.Notification(
        id="n-1", tenant_id="t-gu", user_id="u-stu1", case_id="case-1",
        event_type="basr_decision_recorded", channel="in_app",
        title="Decision", body="Approved.", status="sent"))
    db.add(models.Notification(
        id="n-2", tenant_id="t-gu", user_id="u-stu1", case_id="case-1",
        event_type="case_stage_changed", channel="in_app",
        title="Stage", body="Moved.", status="sent"))
    db.commit()
    # Another user cannot mark (or discover) it.
    r = client.post("/api/v1/notifications/n-1/read", headers=stu2_h())
    assert r.status_code == 404
    r = client.post("/api/v1/notifications/n-1/read", headers=stu1_h())
    assert r.status_code == 200 and r.json()["read_at"]
    row = db.query(models.Notification).filter(
        models.Notification.id == "n-1").first()
    db.refresh(row)
    assert row.read_at is not None
    # Read-all only touches the caller's rows.
    r = client.post("/api/v1/notifications/read-all", headers=stu1_h())
    assert r.status_code == 200 and r.json()["updated"] == 1
    listed = client.get("/api/v1/notifications", headers=stu1_h()).json()
    assert all(n["read_at"] for n in listed)
