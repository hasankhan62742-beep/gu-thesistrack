"""Per-record capabilities (borrow #4): allowed/blocked actions with
reasons, computed from ROLE_PERMISSIONS + assignment + workflow state.
"""
import pytest

from _api_helpers import build_client, admin_h, stu1_h, stu2_h, sup1_h, other_h
from datetime import date
from app.auth import create_access_token, hash_password
import app.models as models


@pytest.fixture()
def api():
    client, db, ids = build_client()
    # Extra actors the shared fixture does not seed: a BASR director and
    # an external examiner (assigned to case-1 below, unassigned to case-2).
    # NOTE: build_client already seeds the basr_director *role* — only the
    # external_examiner role is added here.
    db.add(models.Role(id="role-external_examiner", name="external_examiner", label="external_examiner"))
    db.flush()

    def _user(uid, email, role_names):
        u = models.User(id=uid, email=email, password_hash=hash_password("Pass1234"),
                        full_name=email.split("@")[0], tenant_id="t-gu")
        db.add(u)
        db.flush()
        for rn in role_names:
            db.add(models.UserRole(user_id=u.id, role_id=f"role-{rn}", tenant_id="t-gu"))
        return u

    _user("u-basr", "basr@gu-thesistrack.edu.pk", ["basr_director"])
    exam = _user("u-exam1", "exam1@gu-thesistrack.edu.pk", ["external_examiner"])
    db.add(models.ExaminerAssignment(
        id="asg-1", tenant_id="t-gu", case_id="case-1", examiner_user_id=exam.id,
        examiner_name="Dr Examiner", examiner_type="external", status="assigned"))
    # One BASR decision on case-1 for the decision-capability tests.
    db.add(models.BasrDecision(
        id="dec-1", tenant_id="t-gu", agenda_item_id="ag-1", case_id="case-1",
        meeting_id="m-1", decision_type="approved", decision_date=date(2026, 12, 11),
        approval_ref="GU-BASR/2026/001", decision_maker="Director BASR"))
    db.commit()
    ids["basr"] = "u-basr"
    ids["exam1"] = exam.id
    yield client, db, ids


def _h(uid, email, roles):
    tok = create_access_token({"sub": uid, "email": email, "tenant_id": "t-gu", "roles": roles})
    return {"Authorization": f"Bearer {tok}"}


def basr_h():
    return _h("u-basr", "basr@gu-thesistrack.edu.pk", ["basr_director"])


def exam_h():
    return _h("u-exam1", "exam1@gu-thesistrack.edu.pk", ["external_examiner"])


def _blocked(body, action):
    return next((b for b in body["blockedActions"] if b["action"] == action), None)


def test_student_on_own_case_sees_submit_allowed(api):
    client, db, ids = api
    r = client.get("/api/v1/research-cases/case-1/capabilities", headers=stu1_h())
    assert r.status_code == 200, r.text
    body = r.json()
    assert "submit_synopsis" in body["allowedActions"]
    assert "view_case" in body["allowedActions"]
    assert "upload_document" in body["allowedActions"]
    # A student may never evaluate or decide.
    assert _blocked(body, "submit_evaluation")["reason"]
    assert _blocked(body, "record_basr_decision")["reason"]


def test_student_on_anothers_case_sees_submit_blocked(api):
    client, db, ids = api
    r = client.get("/api/v1/research-cases/case-1/capabilities", headers=stu2_h())
    assert r.status_code == 200, r.text
    body = r.json()
    b = _blocked(body, "submit_synopsis")
    assert b is not None and "not your case" in b["reason"]
    assert _blocked(body, "view_case") is not None
    assert _blocked(body, "upload_document") is not None


def test_examiner_unassigned_case_review_blocked(api):
    client, db, ids = api
    r = client.get("/api/v1/research-cases/case-2/capabilities", headers=exam_h())
    assert r.status_code == 200, r.text
    b = _blocked(r.json(), "submit_evaluation")
    assert b is not None and "not assigned" in b["reason"]


def test_examiner_assigned_case_review_allowed(api):
    client, db, ids = api
    r = client.get("/api/v1/research-cases/case-1/capabilities", headers=exam_h())
    assert r.status_code == 200, r.text
    assert "submit_evaluation" in r.json()["allowedActions"]


def test_supervisor_cannot_examine_own_students_thesis(api):
    """Conflict check (comparison §5/§6): the supervisor of a case may
    never submit an evaluation for it, even if they also hold an
    examiner role."""
    client, db, ids = api
    both = _h("u-sup1", "sup1@gu-thesistrack.edu.pk", ["supervisor", "external_examiner"])
    r = client.get("/api/v1/research-cases/case-1/capabilities", headers=both)
    assert r.status_code == 200, r.text
    b = _blocked(r.json(), "submit_evaluation")
    assert b is not None and "Conflict of interest" in b["reason"]
    # ...but the same supervisor may still review and record meetings.
    assert "review_case" in r.json()["allowedActions"]
    assert "record_meeting" in r.json()["allowedActions"]


def test_basr_director_decide_only_in_decidable_state(api):
    client, db, ids = api
    # case-1 is "in_progress" in the fixture -> decide blocked.
    r = client.get("/api/v1/research-cases/case-1/capabilities", headers=basr_h())
    b = _blocked(r.json(), "record_basr_decision")
    assert b is not None and "submitted or under review" in b["reason"]
    # Move the case to "submitted" -> decide allowed.
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == "case-1").first()
    case.current_status = "submitted"
    db.commit()
    r = client.get("/api/v1/research-cases/case-1/capabilities", headers=basr_h())
    assert "record_basr_decision" in r.json()["allowedActions"]


def test_basr_decision_capabilities_endpoint(api):
    client, db, ids = api
    r = client.get("/api/v1/basr/decisions/dec-1/capabilities", headers=basr_h())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["decision_id"] == "dec-1"
    assert "view_decision" in body["allowedActions"]
    # case-1 is "in_progress" -> a further decision is blocked by state.
    assert _blocked(body, "record_basr_decision") is not None
    # The decision GET embeds the same capabilities.
    r = client.get("/api/v1/basr/decisions/dec-1", headers=basr_h())
    assert r.status_code == 200, r.text
    assert r.json()["capabilities"]["decision_id"] == "dec-1"
    # A student on the case may view the decision but not decide.
    r = client.get("/api/v1/basr/decisions/dec-1/capabilities", headers=stu1_h())
    assert "view_decision" in r.json()["allowedActions"]
    assert _blocked(r.json(), "record_basr_decision") is not None


def test_capabilities_cross_tenant_403_and_unknown_404(api):
    client, db, ids = api
    assert client.get("/api/v1/research-cases/case-1/capabilities", headers=other_h()).status_code == 403
    assert client.get("/api/v1/research-cases/nope/capabilities", headers=admin_h()).status_code == 404
    assert client.get("/api/v1/basr/decisions/nope/capabilities", headers=admin_h()).status_code == 404
    assert client.get("/api/v1/research-cases/case-1/capabilities").status_code == 401
