"""Examiner / viva / submissions / seal wiring (12 Dec 2026).

Covers: assignment scoping (examiner only assigned, other examiner
403), evaluation draft/final lock + coordinator release visibility
(student never sees identity, nothing before release), viva
scheduling/result stage effects + gate rules, submission versioning +
review + document-gate recognition, HMAC seal compute/verify/tamper
+ unconfigured honesty, cross-tenant denial.
"""
import os

import pytest

from _api_helpers import (
    admin_h, auth_headers, build_client, coord_h, stu1_h, stu2_h, sup1_h,
)
import app.models as models


def _setup(stage=19):
    client, db, ids = build_client()
    for name in ("hod", "dean", "external_examiner", "coe_staff",
                 "basr_director"):
        if not db.query(models.Role).filter(models.Role.name == name).first():
            db.add(models.Role(id=f"role-{name}", name=name, label=name))
    db.flush()
    from app.auth import hash_password

    def user(uid, email, roles, tenant="t-gu", profile=True):
        u = models.User(id=uid, email=email,
                        password_hash=hash_password("ExamPass123!"),
                        full_name=email.split("@")[0].title(),
                        tenant_id=tenant, is_active=True, is_verified=True)
        db.add(u)
        db.flush()
        for rn in roles:
            db.add(models.UserRole(user_id=u.id, role_id=f"role-{rn}",
                                   tenant_id=tenant))
        if profile:
            db.add(models.UserProfile(
                tenant_id=tenant, user_id=u.id, designation="Professor",
                department_id="dept-1"))
        return u

    user("u-exam1", "exam1@uni.edu.pk", ["external_examiner"])
    user("u-exam2", "exam2@uni.edu.pk", ["external_examiner"])
    user("u-exam3", "exam3@uni.edu.pk", ["external_examiner"], profile=False)
    user("u-hod", "hod@gu.edu.pk", ["hod"])
    db.add(models.Department(id="dept-1", tenant_id="t-gu",
                             faculty_id="fac-1", name="Mathematics",
                             code="MATH"))
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == "case-1").first()
    case.current_stage_order = stage
    case.current_status = "in_progress"
    db.commit()
    return client, db, ids


def exam1_h():
    return auth_headers("u-exam1", "exam1@uni.edu.pk", "t-gu",
                        ["external_examiner"])


def exam2_h():
    return auth_headers("u-exam2", "exam2@uni.edu.pk", "t-gu",
                        ["external_examiner"])


def hod_h():
    return auth_headers("u-hod", "hod@gu.edu.pk", "t-gu", ["hod"])


def _assign(client, headers=None, examiner="u-exam1", case_id="case-1"):
    return client.post(f"/api/v1/examiners/assignments?case_id={case_id}",
                       json={"examiner_user_id": examiner},
                       headers=headers or coord_h())


# --- assignment --------------------------------------------------------------
def test_assign_examiner_and_scoping():
    client, db, ids = _setup()
    r = _assign(client)
    assert r.status_code == 201, r.text
    assert r.json()["examiner_name"]
    # Duplicate assignment blocked.
    assert _assign(client).status_code == 409
    # Student cannot assign.
    assert _assign(client, stu1_h(), "u-exam2").status_code == 403
    # Examiner sees only own assignments; other examiner sees none.
    mine = client.get("/api/v1/examiners/assignments", headers=exam1_h())
    assert mine.status_code == 200 and len(mine.json()) == 1
    other = client.get("/api/v1/examiners/assignments", headers=exam2_h())
    assert other.status_code == 200 and other.json() == []
    # Other examiner cannot open the case; assigned examiner can.
    assert client.get("/api/v1/research-cases/case-1",
                      headers=exam2_h()).status_code == 403
    assert client.get("/api/v1/research-cases/case-1",
                      headers=exam1_h()).status_code == 200
    # Student never sees examiner identity via assignments list.
    stu = client.get("/api/v1/examiners/assignments?case_id=case-1",
                     headers=stu1_h())
    assert stu.status_code == 200 and stu.json() == []


def test_assign_requires_exam_stage_and_complete_profile():
    client, db, ids = _setup(stage=5)
    r = _assign(client)
    assert r.status_code == 422 and "examination stages" in r.json()["detail"]
    client, db, ids = _setup(stage=19)
    r = _assign(client, examiner="u-exam3")  # no profile
    assert r.status_code == 422 and "profile" in r.json()["detail"]
    r = _assign(client, examiner="u-stu1")  # not an examiner
    assert r.status_code == 422


def test_unassign_with_reason():
    client, db, ids = _setup()
    aid = _assign(client).json()["id"]
    r = client.post(f"/api/v1/examiners/assignments/{aid}/unassign",
                    json={"reason": "Examiner unavailable"},
                    headers=coord_h())
    assert r.status_code == 200 and r.json()["status"] == "unassigned"
    # Access ends with the assignment.
    assert client.get("/api/v1/research-cases/case-1",
                      headers=exam1_h()).status_code == 403


# --- evaluation --------------------------------------------------------------
def test_evaluation_lifecycle_and_release_visibility():
    client, db, ids = _setup()
    aid = _assign(client).json()["id"]
    # Other examiner cannot evaluate.
    r = client.post(f"/api/v1/examiners/assignments/{aid}/evaluation",
                    json={"recommendation": "accept"}, headers=exam2_h())
    assert r.status_code == 403
    # Draft, then edit, then final.
    r = client.post(f"/api/v1/examiners/assignments/{aid}/evaluation",
                    json={"recommendation": "minor_corrections",
                          "comments": "Fix ch.2", "final": False},
                    headers=exam1_h())
    assert r.status_code == 200 and r.json()["status"] == "draft"
    # Student sees nothing before release (not even the draft).
    stu = client.get("/api/v1/examiners/evaluations?case_id=case-1",
                     headers=stu1_h())
    assert stu.json() == []
    r = client.post(f"/api/v1/examiners/assignments/{aid}/evaluation",
                    json={"recommendation": "minor_corrections",
                          "comments": "Fix ch.2 references", "final": True},
                    headers=exam1_h())
    assert r.status_code == 200 and r.json()["status"] == "submitted"
    eid = r.json()["id"]
    # Locked after final.
    r = client.post(f"/api/v1/examiners/assignments/{aid}/evaluation",
                    json={"recommendation": "accept"}, headers=exam1_h())
    assert r.status_code == 409
    # Still hidden from the student until released; supervisor sees it.
    assert client.get("/api/v1/examiners/evaluations?case_id=case-1",
                      headers=stu1_h()).json() == []
    sup = client.get("/api/v1/examiners/evaluations?case_id=case-1",
                     headers=sup1_h())
    assert len(sup.json()) == 1 and sup.json()[0]["examiner_name"]
    # Other student sees nothing.
    assert client.get("/api/v1/examiners/evaluations?case_id=case-1",
                      headers=stu2_h()).json() == []
    # Release -> student sees outcome, identity withheld.
    r = client.post(f"/api/v1/examiners/evaluations/{eid}/release",
                    headers=coord_h())
    assert r.status_code == 200 and r.json()["released"] is True
    stu = client.get("/api/v1/examiners/evaluations?case_id=case-1",
                     headers=stu1_h())
    assert len(stu.json()) == 1
    assert stu.json()[0]["recommendation"] == "minor_corrections"
    assert stu.json()[0]["examiner_name"] is None
    assert stu.json()[0]["examiner_user_id"] is None


def test_evaluation_reopen():
    client, db, ids = _setup()
    aid = _assign(client).json()["id"]
    eid = client.post(f"/api/v1/examiners/assignments/{aid}/evaluation",
                      json={"recommendation": "accept"},
                      headers=exam1_h()).json()["id"]
    r = client.post(f"/api/v1/examiners/evaluations/{eid}/reopen",
                    json={"reason": "Wrong file reviewed"}, headers=coord_h())
    assert r.status_code == 200 and r.json()["status"] == "draft"
    r = client.post(f"/api/v1/examiners/assignments/{aid}/evaluation",
                    json={"recommendation": "major_corrections"},
                    headers=exam1_h())
    assert r.status_code == 200


# --- viva --------------------------------------------------------------------
def _schedule(client, headers=None, case_id="case-1"):
    return client.post("/api/v1/viva/schedules", json={
        "case_id": case_id, "scheduled_at": "2026-12-20T10:00:00+05:00",
        "venue": "Viva Hall", "mode": "in_person",
        "panel_user_ids": ["u-exam1"], "panel_names": ["External Guest"]},
        headers=headers or coord_h())


def test_viva_schedule_reschedule_cancel():
    client, db, ids = _setup(stage=21)
    r = _schedule(client)
    assert r.status_code == 201, r.text
    vid = r.json()["id"]
    assert len(r.json()["panel"]) == 2
    assert _schedule(client).status_code == 409  # one scheduled viva
    r = client.post(f"/api/v1/viva/schedules/{vid}/reschedule", json={
        "scheduled_at": "2026-12-22T11:00:00+05:00",
        "reason": "Examiner travel"}, headers=coord_h())
    assert r.status_code == 200
    # Student can read own viva; other student cannot.
    assert len(client.get("/api/v1/viva/schedules?case_id=case-1",
                          headers=stu1_h()).json()) == 1
    assert client.get("/api/v1/viva/schedules?case_id=case-1",
                      headers=stu2_h()).json() == []
    r = client.post(f"/api/v1/viva/schedules/{vid}/cancel",
                    json={"reason": "Panel unavailable"}, headers=coord_h())
    assert r.status_code == 200 and r.json()["status"] == "cancelled"


def test_viva_schedule_stage_gate():
    client, db, ids = _setup(stage=11)
    r = _schedule(client)
    assert r.status_code == 422 and "viva stages" in r.json()["detail"]


@pytest.mark.parametrize("outcome,extra,to_stage,status", [
    ("pass", {}, 25, "in_progress"),
    ("pass_with_corrections", {"corrections_required": "Fix refs"}, 24, "in_progress"),
    ("re_viva", {"remarks": "Weak defence"}, 21, "in_progress"),
    ("fail", {"remarks": "Not doctoral standard"}, 23, "rejected"),
])
def test_viva_result_stage_effects(outcome, extra, to_stage, status):
    client, db, ids = _setup(stage=22)
    vid = _schedule(client).json()["id"]
    r = client.post(f"/api/v1/viva/schedules/{vid}/result",
                    json={"outcome": outcome, **extra}, headers=coord_h())
    assert r.status_code == 201, r.text
    assert r.json()["current_stage_order"] == to_stage
    assert r.json()["current_status"] == status
    # Result recorded once only.
    r2 = client.post(f"/api/v1/viva/schedules/{vid}/result",
                     json={"outcome": "pass"}, headers=coord_h())
    assert r2.status_code == 422


def test_viva_result_validation_and_roles():
    client, db, ids = _setup(stage=22)
    vid = _schedule(client).json()["id"]
    # Student cannot record a result.
    assert client.post(f"/api/v1/viva/schedules/{vid}/result",
                       json={"outcome": "pass"},
                       headers=stu1_h()).status_code == 403
    # Corrections/remarks required where applicable.
    assert client.post(f"/api/v1/viva/schedules/{vid}/result",
                       json={"outcome": "pass_with_corrections"},
                       headers=coord_h()).status_code == 422
    assert client.post(f"/api/v1/viva/schedules/{vid}/result",
                       json={"outcome": "fail"},
                       headers=coord_h()).status_code == 422


# --- submissions -------------------------------------------------------------
def _doc(db, doc_id, category, case_id="case-1"):
    d = models.ThesisDocument(
        id=doc_id, tenant_id="t-gu", case_id=case_id, category=category,
        file_name=f"{doc_id}.pdf", mime_type="application/pdf",
        file_size_bytes=100, storage_key=f"k/{doc_id}",
        uploaded_by="u-stu1")
    db.add(d)
    db.commit()
    return d


def test_submission_versioning_review_and_gate():
    client, db, ids = _setup(stage=4)
    _doc(db, "doc-syn1", "synopsis")
    _doc(db, "doc-syn2", "synopsis")
    r = client.post("/api/v1/submissions", json={
        "case_id": "case-1", "kind": "synopsis", "document_id": "doc-syn1"},
        headers=stu1_h())
    assert r.status_code == 201, r.text
    assert r.json()["version"] == 1 and r.json()["status"] == "submitted"
    sid = r.json()["id"]
    # Student cannot review own; other student cannot submit.
    assert client.post(f"/api/v1/submissions/{sid}/review",
                       json={"decision": "accept"},
                       headers=stu1_h()).status_code == 403
    assert client.post("/api/v1/submissions", json={
        "case_id": "case-1", "kind": "synopsis", "document_id": "doc-syn2"},
        headers=stu2_h()).status_code == 403
    # Return needs remarks; supervisor returns, student resubmits v2.
    assert client.post(f"/api/v1/submissions/{sid}/review",
                       json={"decision": "return"},
                       headers=sup1_h()).status_code == 422
    r = client.post(f"/api/v1/submissions/{sid}/review",
                    json={"decision": "return", "comment": "Sharpen aims"},
                    headers=sup1_h())
    assert r.status_code == 200 and r.json()["status"] == "returned"
    r = client.post("/api/v1/submissions", json={
        "case_id": "case-1", "kind": "synopsis", "document_id": "doc-syn2"},
        headers=stu1_h())
    assert r.json()["version"] == 2
    sid2 = r.json()["id"]
    r = client.post(f"/api/v1/submissions/{sid2}/review",
                    json={"decision": "accept"}, headers=sup1_h())
    assert r.json()["status"] == "accepted"
    # Accepted submission satisfies the stage-4 synopsis document gate:
    # delete the document rows' visibility by checking the gate helper.
    from app.services.transitions import missing_required_docs
    from app.services import workflow as wf
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == "case-1").first()
    assert missing_required_docs(db, case, wf.get_stage(4)) == []
    # Wrong category rejected.
    _doc(db, "doc-thesis", "thesis")
    assert client.post("/api/v1/submissions", json={
        "case_id": "case-1", "kind": "synopsis",
        "document_id": "doc-thesis"}, headers=stu1_h()).status_code == 422


# --- seal --------------------------------------------------------------------
def test_seal_unconfigured_honesty(monkeypatch):
    monkeypatch.delenv("SEAL_HMAC_KEY", raising=False)
    client, db, ids = _setup(stage=22)
    vid = _schedule(client).json()["id"]
    r = client.post(f"/api/v1/viva/schedules/{vid}/result",
                    json={"outcome": "pass"}, headers=coord_h())
    assert r.status_code == 201
    assert r.json()["seal_configured"] is False
    assert r.json()["sealed"] is False and r.json()["seal"] is None
    v = client.get(f"/api/v1/viva/results/{r.json()['id']}/verify-seal",
                   headers=coord_h())
    assert v.json()["configured"] is False and v.json()["valid"] is None


def test_seal_compute_verify_and_tamper(monkeypatch):
    monkeypatch.setenv("SEAL_HMAC_KEY", "test-seal-key-0123456789abcdef")
    client, db, ids = _setup(stage=22)
    vid = _schedule(client).json()["id"]
    r = client.post(f"/api/v1/viva/schedules/{vid}/result",
                    json={"outcome": "pass"}, headers=coord_h())
    assert r.status_code == 201, r.text
    assert r.json()["sealed"] is True and len(r.json()["seal"]) == 64
    rid = r.json()["id"]
    v = client.get(f"/api/v1/viva/results/{rid}/verify-seal",
                   headers=coord_h())
    assert v.json()["valid"] is True
    # Tamper with the stored outcome -> seal mismatch.
    row = db.query(models.VivaResult).filter(
        models.VivaResult.id == rid).first()
    row.outcome = "fail"
    db.commit()
    v = client.get(f"/api/v1/viva/results/{rid}/verify-seal",
                   headers=coord_h())
    assert v.json()["valid"] is False
    # Student cannot verify (staff only).
    assert client.get(f"/api/v1/viva/results/{rid}/verify-seal",
                      headers=stu1_h()).status_code == 403


def test_basr_decision_sealed_and_chain(monkeypatch):
    monkeypatch.setenv("SEAL_HMAC_KEY", "test-seal-key-0123456789abcdef")
    client, db, ids = _setup(stage=9)
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == "case-1").first()
    case.current_status = "under_review"
    db.commit()
    basr_h = auth_headers("u-basr", "basr@gu.edu.pk", "t-gu",
                          ["basr_director"])
    r = client.post("/api/v1/basr/decisions", json={
        "case_id": "case-1", "decision_type": "deferred",
        "remarks": "Awaiting committee"}, headers=basr_h)
    assert r.status_code == 201, r.text
    assert r.json()["sealed"] is True
    did = r.json()["id"]
    v = client.get(f"/api/v1/basr/decisions/{did}/verify-seal",
                   headers=basr_h)
    assert v.json()["valid"] is True
    # Second decision chains onto the first seal.
    r2 = client.post("/api/v1/basr/decisions", json={
        "case_id": "case-1", "decision_type": "approved"}, headers=basr_h)
    assert r2.status_code == 201, r2.text
    seals = db.query(models.RecordSeal).order_by(
        models.RecordSeal.created_at).all()
    assert len(seals) == 2 and seals[1].prev_seal == seals[0].seal


# --- cross-tenant ------------------------------------------------------------
def test_cross_tenant_denial():
    client, db, ids = _setup(stage=21)
    other_coord = auth_headers("u-ocoord", "coord@demo.edu.pk", "t-other",
                               ["coordinator"])
    assert client.post("/api/v1/viva/schedules", json={
        "case_id": "case-1", "scheduled_at": "2026-12-20T10:00:00+05:00"},
        headers=other_coord).status_code == 404
    assert client.post(
        "/api/v1/examiners/assignments?case_id=case-1",
        json={"examiner_user_id": "u-exam1"},
        headers=other_coord).status_code == 404
    assert client.get("/api/v1/submissions?case_id=case-1",
                      headers=other_coord).json() == []
