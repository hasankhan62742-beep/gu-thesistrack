"""Progress reports / supervision meetings / support tickets routers."""
import pytest

from _api_helpers import (
    build_client, admin_h, stu1_h, stu2_h, sup1_h, coord_h, other_h,
)


@pytest.fixture()
def api():
    client, db, ids = build_client()
    yield client, db, ids


# --- progress reports -------------------------------------------------------
def test_progress_unauthenticated_401(api):
    client, db, ids = api
    assert client.get("/api/v1/progress-reports").status_code == 401


def test_progress_student_create_and_read_own(api):
    client, db, ids = api
    r = client.post("/api/v1/progress-reports",
                    json={"case_id": ids["case1"], "period_label": "Jan–Mar 2026",
                          "content": "Literature review 80% done."}, headers=stu1_h())
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "submitted"
    report_id = r.json()["id"]
    assert client.get(f"/api/v1/progress-reports/{report_id}", headers=stu1_h()).status_code == 200
    # the other student in the same tenant cannot see it
    assert client.get(f"/api/v1/progress-reports/{report_id}", headers=stu2_h()).status_code == 403
    # cross-tenant student cannot see it either
    assert client.get(f"/api/v1/progress-reports/{report_id}", headers=other_h()).status_code == 403
    # the supervisor sees it in the case list
    mine = client.get("/api/v1/progress-reports", headers=sup1_h()).json()
    assert any(x["id"] == report_id for x in mine)


def test_progress_student_cannot_report_on_another_case(api):
    client, db, ids = api
    r = client.post("/api/v1/progress-reports",
                    json={"case_id": ids["case2"], "period_label": "Q1",
                          "content": "Not my case."}, headers=stu1_h())
    assert r.status_code == 403


def test_progress_supervisor_review_and_student_cannot_self_review(api):
    client, db, ids = api
    r = client.post("/api/v1/progress-reports",
                    json={"case_id": ids["case1"], "period_label": "Q1",
                          "content": "Draft done."}, headers=stu1_h())
    report_id = r.json()["id"]
    # student may not review their own report
    assert client.patch(f"/api/v1/progress-reports/{report_id}",
                        json={"status": "approved"}, headers=stu1_h()).status_code == 403
    # supervisor of the case reviews it
    ok = client.patch(f"/api/v1/progress-reports/{report_id}",
                      json={"supervisor_feedback": "Good progress.", "status": "reviewed"},
                      headers=sup1_h())
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "reviewed"
    assert ok.json()["supervisor_feedback"] == "Good progress."


# --- supervision meetings ---------------------------------------------------
def test_meetings_unauthenticated_401(api):
    client, db, ids = api
    assert client.get("/api/v1/supervision-meetings").status_code == 401


def test_meeting_supervisor_create_student_read(api):
    client, db, ids = api
    r = client.post("/api/v1/supervision-meetings",
                    json={"case_id": ids["case1"], "meeting_date": "2026-12-10T10:00:00Z",
                          "mode": "in_person", "notes": "Reviewed chapter 2.",
                          "next_action": "Revise methodology."}, headers=sup1_h())
    assert r.status_code == 201, r.text
    meeting_id = r.json()["id"]
    assert r.json()["supervisor_id"] == "sup-1"
    assert client.get(f"/api/v1/supervision-meetings/{meeting_id}", headers=stu1_h()).status_code == 200
    assert client.get(f"/api/v1/supervision-meetings/{meeting_id}", headers=stu2_h()).status_code == 403
    assert client.get(f"/api/v1/supervision-meetings/{meeting_id}", headers=other_h()).status_code == 403
    # student may not record a meeting
    bad = client.post("/api/v1/supervision-meetings",
                      json={"case_id": ids["case1"], "meeting_date": "2026-12-11T10:00:00Z"},
                      headers=stu1_h())
    assert bad.status_code == 403
    # supervisor updates the notes
    ok = client.patch(f"/api/v1/supervision-meetings/{meeting_id}",
                      json={"notes": "Reviewed chapters 2 and 3."}, headers=sup1_h())
    assert ok.status_code == 200 and ok.json()["notes"] == "Reviewed chapters 2 and 3."


def test_meeting_list_scoped_to_own_cases(api):
    client, db, ids = api
    client.post("/api/v1/supervision-meetings",
                json={"case_id": ids["case1"], "meeting_date": "2026-12-10T10:00:00Z"},
                headers=sup1_h())
    assert len(client.get("/api/v1/supervision-meetings", headers=stu1_h()).json()) == 1
    assert client.get("/api/v1/supervision-meetings", headers=stu2_h()).json() == []
    assert len(client.get("/api/v1/supervision-meetings", headers=admin_h()).json()) == 1


# --- support tickets --------------------------------------------------------
def test_tickets_unauthenticated_401(api):
    client, db, ids = api
    assert client.get("/api/v1/support-tickets").status_code == 401


def test_ticket_student_create_staff_update(api):
    client, db, ids = api
    r = client.post("/api/v1/support-tickets",
                    json={"subject": "Cannot upload synopsis", "description": "Upload fails.",
                          "case_id": ids["case1"], "priority": "high"}, headers=stu1_h())
    assert r.status_code == 201, r.text
    assert r.json()["ticket_ref"].startswith("TT-TKT-")
    ticket_id = r.json()["id"]
    # student reads their own ticket, but may not change its status
    assert client.get(f"/api/v1/support-tickets/{ticket_id}", headers=stu1_h()).status_code == 200
    assert client.patch(f"/api/v1/support-tickets/{ticket_id}",
                        json={"status": "resolved"}, headers=stu1_h()).status_code == 403
    # coordinator resolves it
    ok = client.patch(f"/api/v1/support-tickets/{ticket_id}",
                      json={"status": "in_progress"}, headers=coord_h())
    assert ok.status_code == 200 and ok.json()["status"] == "in_progress"


def test_ticket_cross_tenant_isolation(api):
    client, db, ids = api
    r = client.post("/api/v1/support-tickets",
                    json={"subject": "Help", "description": "Need help.",
                          "case_id": ids["case1"]}, headers=stu1_h())
    ticket_id = r.json()["id"]
    # other-tenant student: cannot read it, and does not see it in a list
    assert client.get(f"/api/v1/support-tickets/{ticket_id}", headers=other_h()).status_code == 403
    assert client.get("/api/v1/support-tickets", headers=other_h()).json() == []
    # another student in the same tenant cannot read it either
    assert client.get(f"/api/v1/support-tickets/{ticket_id}", headers=stu2_h()).status_code == 403
    # student cannot open a ticket on someone else's case
    bad = client.post("/api/v1/support-tickets",
                      json={"subject": "X", "description": "Y", "case_id": ids["case2"]},
                      headers=stu1_h())
    assert bad.status_code == 403
