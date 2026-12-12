"""Sweep wiring: ticket replies, compliance rule toggles + human
verification, policy documents, escalation thresholds, BASR meetings,
similarity report review. All persisted, role-gated, audit-logged."""
from _api_helpers import build_client, admin_h, stu1_h, stu2_h, coord_h, other_h


def _ticket(client, headers):
    r = client.post("/api/v1/support-tickets", headers=headers,
                    json={"subject": "Upload help", "description": "Cannot upload",
                          "priority": "high"})
    assert r.status_code == 201, r.text
    return r.json()


def test_ticket_replies_and_status():
    client, db, ids = build_client()
    t = _ticket(client, stu1_h())
    assert t["priority"] == "high" and t["user_name"]
    # owner replies; other student cannot see or reply
    r = client.post(f"/api/v1/support-tickets/{t['id']}/replies",
                    headers=stu1_h(), json={"body": "Still stuck"})
    assert r.status_code == 201, r.text
    assert client.get(f"/api/v1/support-tickets/{t['id']}/replies",
                      headers=stu2_h()).status_code == 403
    assert client.post(f"/api/v1/support-tickets/{t['id']}/replies",
                       headers=other_h(), json={"body": "x"}).status_code == 403
    # staff reply + status change; student cannot change status
    r = client.post(f"/api/v1/support-tickets/{t['id']}/replies",
                    headers=coord_h(), json={"body": "Try PDF under 25MB"})
    assert r.status_code == 201
    rows = client.get(f"/api/v1/support-tickets/{t['id']}/replies",
                      headers=stu1_h()).json()
    assert [x["body"] for x in rows] == ["Still stuck", "Try PDF under 25MB"]
    assert client.patch(f"/api/v1/support-tickets/{t['id']}",
                        headers=stu1_h(),
                        json={"status": "resolved"}).status_code == 403
    r = client.patch(f"/api/v1/support-tickets/{t['id']}", headers=coord_h(),
                     json={"status": "closed"})
    assert r.status_code == 200 and r.json()["status"] == "closed"
    # closed ticket refuses replies
    assert client.post(f"/api/v1/support-tickets/{t['id']}/replies",
                       headers=stu1_h(),
                       json={"body": "again"}).status_code == 422


def test_compliance_rule_toggle_persisted_and_admin_only():
    client, db, ids = build_client()
    rules = client.get("/api/v1/compliance/rules", headers=stu1_h()).json()
    assert len(rules) == 10 and all(r["is_active"] for r in rules)
    # student cannot toggle
    assert client.patch("/api/v1/compliance/rules/BASR-01", headers=stu1_h(),
                        json={"is_active": False}).status_code == 403
    r = client.patch("/api/v1/compliance/rules/BASR-01", headers=admin_h(),
                     json={"is_active": False})
    assert r.status_code == 200
    rules = client.get("/api/v1/compliance/rules", headers=stu1_h()).json()
    assert [x for x in rules if x["rule_id"] == "BASR-01"][0]["is_active"] is False
    # run honours the toggle (deactivated -> not_configured) and needs a real case
    assert client.post("/api/v1/compliance/run", headers=stu1_h(),
                       json={"case_id": "nope", "text": "x"}).status_code == 422
    r = client.post("/api/v1/compliance/run", headers=stu1_h(),
                    json={"case_id": "case-1", "text": "Abstract. Keywords: a, b."})
    assert r.status_code == 200, r.text
    first = [x for x in r.json()["results"] if x["rule_id"] == "BASR-01"][0]
    assert first["result"] == "not_configured"
    # human verification recorded; other student blocked
    assert client.post("/api/v1/compliance/verify", headers=stu2_h(),
                       json={"case_id": "case-1"}).status_code == 403
    r = client.post("/api/v1/compliance/verify", headers=stu1_h(),
                    json={"case_id": "case-1"})
    assert r.status_code == 200 and r.json()["recorded"] is True


def test_policy_documents_lifecycle():
    client, db, ids = build_client()
    assert client.get("/api/v1/admin/policies",
                      headers=stu1_h()).status_code == 403
    r = client.post("/api/v1/admin/policies", headers=admin_h(),
                    json={"title": "BASR General Instructions",
                          "ref_no": "GU-BASR/109/26"})
    assert r.status_code == 201, r.text
    pol = r.json()
    assert pol["is_approved"] is False and pol["version"] == 1
    r = client.patch(f"/api/v1/admin/policies/{pol['id']}", headers=admin_h(),
                     json={"is_approved": True, "bump_version": True})
    assert r.status_code == 200
    assert r.json()["is_approved"] is True and r.json()["version"] == 2
    rows = client.get("/api/v1/admin/policies", headers=coord_h()).json()
    assert len(rows) == 1


def test_escalation_thresholds_persisted():
    client, db, ids = build_client()
    r = client.get("/api/v1/admin/escalation", headers=coord_h())
    assert r.status_code == 200 and r.json()["basr_queue_days"] == 21
    assert client.patch("/api/v1/admin/escalation", headers=coord_h(),
                        json={"basr_queue_days": 10}).status_code == 403
    r = client.patch("/api/v1/admin/escalation", headers=admin_h(),
                     json={"basr_queue_days": 10})
    assert r.status_code == 200 and r.json()["basr_queue_days"] == 10
    assert client.patch("/api/v1/admin/escalation", headers=admin_h(),
                        json={"basr_queue_days": 0}).status_code == 422


def test_basr_meetings_and_agenda():
    client, db, ids = build_client()
    # basr_director role user via admin grant path: use admin (decide roles
    # include university_admin)
    r = client.post("/api/v1/basr/meetings", headers=admin_h(),
                    json={"meeting_date": "2026-12-20", "venue": "Committee Room",
                          "chairperson": "Director BASR"})
    assert r.status_code == 201, r.text
    m = r.json()
    assert m["meeting_ref"].startswith("GU-BASR-MTG/2026/")
    assert client.post("/api/v1/basr/meetings", headers=stu1_h(),
                       json={"meeting_date": "2026-12-20"}).status_code == 403
    r = client.post(f"/api/v1/basr/meetings/{m['id']}/agenda",
                    headers=admin_h(), json={"case_id": "case-1"})
    assert r.status_code == 201 and len(r.json()["agenda"]) == 1
    # duplicate agenda item refused
    assert client.post(f"/api/v1/basr/meetings/{m['id']}/agenda",
                       headers=admin_h(),
                       json={"case_id": "case-1"}).status_code == 409
    r = client.patch(f"/api/v1/basr/meetings/{m['id']}?status=held",
                     headers=admin_h())
    assert r.status_code == 200 and r.json()["status"] == "held"
    rows = client.get("/api/v1/basr/meetings/full", headers=coord_h()).json()
    assert len(rows) == 1 and rows[0]["agenda"][0]["case_ref"] == "TT-GU-2026-0001"


def test_similarity_report_record_list_review():
    client, db, ids = build_client()
    r = client.post("/api/v1/integrity/similarity-reports", headers=coord_h(),
                    json={"case_id": "case-1", "provider": "Uploaded report",
                          "similarity_percent": 12.5,
                          "report_date": "2026-12-01"})
    assert r.status_code == 201, r.text
    rows = client.get("/api/v1/integrity/similarity-reports",
                      headers=stu1_h()).json()
    assert len(rows) == 1 and rows[0]["review_decision"] == "pending"
    # other student sees nothing
    assert client.get("/api/v1/integrity/similarity-reports",
                      headers=stu2_h()).json() == []
    rid = rows[0]["id"]
    assert client.patch(f"/api/v1/integrity/similarity-reports/{rid}",
                        headers=stu1_h(),
                        json={"review_decision": "accepted"}).status_code == 403
    r = client.patch(f"/api/v1/integrity/similarity-reports/{rid}",
                     headers=coord_h(), json={"review_decision": "accepted"})
    assert r.status_code == 200 and r.json()["review_decision"] == "accepted"
