"""Intake: profile-complete creates student/supervisor records, student
creates own case, one active case per student, coordinator creates +
assigns, assignment scoping + notifications, students list scoping,
cross-tenant denial."""
import pytest

from _api_helpers import (
    admin_h, auth_headers, build_client, coord_h, other_h, stu1_h, stu2_h,
    sup1_h,
)
from app.auth import hash_password
import app.models as models


@pytest.fixture()
def ctx():
    client, db, ids = build_client()
    db.add_all([
        models.Faculty(id="fac-sci", tenant_id="t-gu",
                       name="Faculty of Sciences", code="SCI"),
        models.Faculty(id="fac-arts", tenant_id="t-gu",
                       name="Faculty of Arts", code="ARTS"),
        models.Department(id="dept-math", tenant_id="t-gu",
                          faculty_id="fac-sci", name="Mathematics",
                          code="MATH"),
        models.Department(id="dept-urdu", tenant_id="t-gu",
                          faculty_id="fac-arts", name="Urdu", code="URDU"),
    ])
    db.commit()
    return client, db, ids


def _fresh_user(db, uid, email, roles, tenant="t-gu"):
    u = models.User(id=uid, email=email,
                    password_hash=hash_password("FreshPass123!"),
                    full_name=email.split("@")[0], tenant_id=tenant,
                    is_active=True, is_verified=True)
    db.add(u)
    db.commit()
    return auth_headers(uid, email, tenant, roles)


def _complete_student_profile(client, headers, reg="2025-GU-777"):
    r = client.patch("/api/v1/auth/me/profile", headers=headers, json={
        "registration_number": reg,
        "faculty_id": "fac-sci",
        "department_id": "dept-math",
        "semester": 2,
    })
    assert r.status_code == 200, r.text
    return r.json()


def test_complete_profile_creates_student_record(ctx):
    client, db, ids = ctx
    h = _fresh_user(db, "u-newstu", "newstu@gu.edu.pk", ["student"])
    body = _complete_student_profile(client, h)
    assert body["intake"]["student"]["profile_complete"] is True
    assert body["intake"]["student"]["record_id"]
    record = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.user_id == "u-newstu").first()
    assert record is not None
    assert record.registration_no == "2025-GU-777"
    assert record.department_id == "dept-math"
    assert record.semester == 2
    # Profile edits keep the record in sync.
    r = client.patch("/api/v1/auth/me/profile", headers=h,
                     json={"semester": 3})
    assert r.status_code == 200, r.text
    db.expire_all()
    record = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.user_id == "u-newstu").first()
    assert record.semester == 3


def test_incomplete_profile_creates_no_record_and_names_missing(ctx):
    client, db, ids = ctx
    h = _fresh_user(db, "u-partstu", "partstu@gu.edu.pk", ["student"])
    r = client.patch("/api/v1/auth/me/profile", headers=h,
                     json={"registration_number": "2025-GU-778"})
    assert r.status_code == 200, r.text
    intake = r.json()["intake"]["student"]
    assert intake["profile_complete"] is False
    assert intake["record_id"] is None
    assert set(intake["missing_fields"]) == {"faculty", "department",
                                             "semester"}
    assert db.query(models.ResearchStudent).filter(
        models.ResearchStudent.user_id == "u-partstu").first() is None
    # Case creation is blocked with the missing fields named.
    r = client.post("/api/v1/research-cases", headers=h,
                    json={"title": "My thesis", "program_level": "MPhil"})
    assert r.status_code == 422
    assert "semester" in r.json()["detail"]


def test_registration_number_clash_rejected(ctx):
    client, db, ids = ctx
    # stu-1 already holds GU-2024-001.
    h = _fresh_user(db, "u-clash", "clash@gu.edu.pk", ["student"])
    r = client.patch("/api/v1/auth/me/profile", headers=h, json={
        "registration_number": "GU-2024-001",
        "faculty_id": "fac-sci", "department_id": "dept-math",
        "semester": 1,
    })
    assert r.status_code == 422
    assert "already registered" in r.json()["detail"]


def test_supervisor_and_co_supervisor_records_from_profile(ctx):
    client, db, ids = ctx
    h = _fresh_user(db, "u-newsup", "newsup@gu.edu.pk",
                    ["supervisor", "co_supervisor"])
    r = client.patch("/api/v1/auth/me/profile", headers=h, json={
        "designation": "Associate Professor",
        "department_id": "dept-math",
    })
    assert r.status_code == 200, r.text
    sup = db.query(models.Supervisor).filter(
        models.Supervisor.user_id == "u-newsup").first()
    co = db.query(models.CoSupervisor).filter(
        models.CoSupervisor.user_id == "u-newsup").first()
    assert sup is not None and sup.designation == "Associate Professor"
    assert co is not None and co.department_id == "dept-math"
    # Directory lists both kinds, tenant-scoped.
    rows = client.get("/api/v1/supervisors", headers=stu1_h()).json()
    kinds = {(r["user_id"], r["kind"]) for r in rows}
    assert ("u-newsup", "supervisor") in kinds
    assert ("u-newsup", "co_supervisor") in kinds
    # Unauthenticated is refused.
    assert client.get("/api/v1/supervisors").status_code == 401
    assert client.get("/api/v1/students").status_code == 401
    assert client.get("/api/v1/intake/me").status_code == 401


def test_student_creates_own_case(ctx):
    client, db, ids = ctx
    h = _fresh_user(db, "u-creator", "creator@gu.edu.pk", ["student"])
    _complete_student_profile(client, h, reg="2025-GU-900")
    r = client.post("/api/v1/research-cases", headers=h, json={
        "title": "Flood risk modelling in South Punjab",
        "research_area": "Hydrology", "program_level": "MPhil"})
    assert r.status_code == 201, r.text
    case = r.json()
    assert case["current_stage_order"] == 1
    assert case["program_level"] == "MPhil"
    assert case["department_name"] == "Mathematics"
    assert case["registration_no"] == "2025-GU-900"
    # Stage history + audit written; program linked on the record.
    history = db.query(models.CaseStageHistory).filter(
        models.CaseStageHistory.case_id == case["id"]).all()
    assert len(history) == 1 and history[0].action == "created"
    record = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.user_id == "u-creator").first()
    assert record.program_id is not None
    # Intake status now shows the active case.
    intake = client.get("/api/v1/intake/me", headers=h).json()
    assert intake["student"]["active_case_ref"] == case["case_ref"]


def test_student_cannot_create_for_another_or_assign_supervisor(ctx):
    client, db, ids = ctx
    h = _fresh_user(db, "u-selfish", "selfish@gu.edu.pk", ["student"])
    _complete_student_profile(client, h, reg="2025-GU-901")
    r = client.post("/api/v1/research-cases", headers=h, json={
        "student_id": "stu-2", "title": "Not mine"})
    assert r.status_code == 403
    r = client.post("/api/v1/research-cases", headers=h, json={
        "title": "Mine", "supervisor_id": "sup-1"})
    assert r.status_code == 403
    assert "assigned by" in r.json()["detail"]


def test_duplicate_active_case_blocked_and_coordinator_override(ctx):
    client, db, ids = ctx
    # stu-1 already has case-1 in_progress.
    r = client.post("/api/v1/research-cases", headers=stu1_h(), json={
        "title": "Second thesis", "program_level": "PhD"})
    # stu1 profile is incomplete in the fixture, so complete it first —
    # the duplicate rule is what must block, not the profile.
    if r.status_code == 422:
        _complete_student_profile(client, stu1_h(), reg="GU-2024-001")
        r = client.post("/api/v1/research-cases", headers=stu1_h(), json={
            "title": "Second thesis", "program_level": "PhD"})
    assert r.status_code == 409, r.text
    assert "active case" in r.json()["detail"]
    # Coordinator without override is also blocked...
    r = client.post("/api/v1/research-cases", headers=coord_h(), json={
        "student_id": "stu-1", "title": "Second thesis"})
    assert r.status_code == 409
    # ...but with the explicit override it is created and audited.
    r = client.post("/api/v1/research-cases", headers=coord_h(), json={
        "student_id": "stu-1", "title": "Second thesis",
        "override_duplicate_active": True})
    assert r.status_code == 201, r.text


def test_coordinator_creates_case_and_assigns(ctx):
    client, db, ids = ctx
    h = _fresh_user(db, "u-cosup", "cosup@gu.edu.pk", ["co_supervisor"])
    client.patch("/api/v1/auth/me/profile", headers=h, json={
        "designation": "Lecturer", "department_id": "dept-math"})
    co = db.query(models.CoSupervisor).filter(
        models.CoSupervisor.user_id == "u-cosup").first()
    # stu-2 has case-2 active; use a fresh student record instead.
    hs = _fresh_user(db, "u-coordstu", "coordstu@gu.edu.pk", ["student"])
    _complete_student_profile(client, hs, reg="2025-GU-902")
    record = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.user_id == "u-coordstu").first()
    r = client.post("/api/v1/research-cases", headers=coord_h(), json={
        "student_id": record.id, "title": "Coordinator-created case",
        "program_level": "MS", "supervisor_id": "sup-1",
        "co_supervisor_id": co.id})
    assert r.status_code == 201, r.text
    case = r.json()
    assert case["supervisor_name"]
    assert case["co_supervisor_name"]
    # Student + supervisor notified in-app.
    notes = db.query(models.Notification).filter(
        models.Notification.case_id == case["id"]).all()
    assert {n.user_id for n in notes} >= {"u-coordstu", "u-sup1"}


def test_assign_supervisor_scoping_and_notifications(ctx):
    client, db, ids = ctx
    # Student cannot assign.
    r = client.post("/api/v1/research-cases/case-1/assign-supervisor",
                    headers=stu1_h(), json={"supervisor_id": None})
    assert r.status_code == 403
    # HoD of Urdu cannot assign on a Mathematics case.
    hod_h = _fresh_user(db, "u-hod-urdu", "hodurdu@gu.edu.pk", ["hod"])
    client.patch("/api/v1/auth/me/profile", headers=hod_h, json={
        "designation": "HoD Urdu", "department_id": "dept-urdu"})
    # stu-1's record department is dept-1 in the fixture; point it at
    # Mathematics so the scope check has something real to compare.
    record = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == "stu-1").first()
    record.department_id = "dept-math"
    db.commit()
    r = client.post("/api/v1/research-cases/case-1/assign-supervisor",
                    headers=hod_h, json={"supervisor_id": None})
    assert r.status_code == 403
    # Coordinator clears then reassigns; student notified.
    r = client.post("/api/v1/research-cases/case-1/assign-supervisor",
                    headers=coord_h(), json={"supervisor_id": None})
    assert r.status_code == 200, r.text
    assert r.json()["supervisor_id"] is None
    r = client.post("/api/v1/research-cases/case-1/assign-supervisor",
                    headers=coord_h(), json={"supervisor_id": "sup-1"})
    assert r.status_code == 200, r.text
    assert r.json()["supervisor_name"]
    notes = db.query(models.Notification).filter(
        models.Notification.case_id == "case-1",
        models.Notification.event_type == "case.supervisor_assigned").all()
    assert {n.user_id for n in notes} >= {"u-stu1", "u-sup1"}
    # Cross-tenant supervisor id is rejected, not silently accepted.
    r = client.post("/api/v1/research-cases/case-1/assign-supervisor",
                    headers=coord_h(),
                    json={"supervisor_id": "sup-does-not-exist"})
    assert r.status_code == 422


def test_students_list_scoping(ctx):
    client, db, ids = ctx
    admin_rows = client.get("/api/v1/students", headers=admin_h()).json()
    assert {r["id"] for r in admin_rows} >= {"stu-1", "stu-2"}
    assert all(r["id"] != "stu-9" for r in admin_rows)  # other tenant
    stu_rows = client.get("/api/v1/students", headers=stu1_h()).json()
    assert [r["id"] for r in stu_rows] == ["stu-1"]
    sup_rows = client.get("/api/v1/students", headers=sup1_h()).json()
    assert {r["id"] for r in sup_rows} == {"stu-1", "stu-2"}
    # HoD scoped to own department.
    record = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == "stu-1").first()
    record.department_id = "dept-math"
    db.commit()
    hod_h = _fresh_user(db, "u-hod-math", "hodmath@gu.edu.pk", ["hod"])
    client.patch("/api/v1/auth/me/profile", headers=hod_h, json={
        "designation": "HoD Mathematics", "department_id": "dept-math"})
    hod_rows = client.get("/api/v1/students", headers=hod_h).json()
    assert {r["id"] for r in hod_rows} == {"stu-1"}
    # Case stage is reported on the row.
    row = next(r for r in admin_rows if r["id"] == "stu-1")
    assert row["case_ref"] == "TT-GU-2026-0001"
    assert row["case_stage_order"] is not None


def test_cross_tenant_denial(ctx):
    client, db, ids = ctx
    # Other-tenant student sees only their own record.
    rows = client.get("/api/v1/students", headers=other_h()).json()
    assert [r["id"] for r in rows] == ["stu-9"]
    # Coordinator in the other tenant cannot create for a GU student.
    coord_other = auth_headers("u-coord-other", "coord@demo.edu.pk",
                               "t-other", ["coordinator"])
    r = client.post("/api/v1/research-cases", headers=coord_other, json={
        "student_id": "stu-1", "title": "Cross tenant"})
    assert r.status_code == 422
    # Supervisor directory does not leak across tenants.
    rows = client.get("/api/v1/supervisors", headers=other_h()).json()
    assert all(r["user_id"] != "u-sup1" for r in rows)
