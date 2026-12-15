"""Workflow events queue email (owner order 15 Dec 2026): transitions and
BASR decisions email recipients (never the actor), deduped, and an email
failure never breaks the workflow transaction."""
import pytest

from _api_helpers import build_client, coord_h, auth_headers
import app.models as models
from app.services.transitions import notify_case_parties


@pytest.fixture()
def api():
    client, db, ids = build_client()
    yield client, db, ids


def _outbox(db, event=None):
    q = db.query(models.OutboxMessage).filter(
        models.OutboxMessage.channel == "email")
    if event:
        q = q.filter(models.OutboxMessage.event_type == event)
    return q.all()


def test_transition_queues_email_for_recipients_not_actor(api):
    client, db, ids = api
    r = client.post("/api/v1/research-cases/case-1/transition",
                    json={"action": "advance"}, headers=coord_h())
    assert r.status_code == 200, r.text
    rows = _outbox(db, "case_stage_changed")
    recipients = {row.recipient for row in rows}
    assert recipients == {"stu1@gu-thesistrack.edu.pk",
                          "sup1@gu-thesistrack.edu.pk"}
    assert all(row.status == "pending" for row in rows)
    assert all("TT-GU-2026-0001" in row.title for row in rows)
    assert all("gu-thesistrack.vercel.app" in row.body for row in rows)


def test_basr_decision_queues_one_email_per_recipient(api):
    client, db, ids = api
    case = db.query(models.ResearchCase).filter_by(id="case-1").first()
    case.current_stage_order = 9
    case.current_status = "under_review"
    # BASR director user + role
    from app.auth import hash_password
    db.add(models.User(id="u-basr", email="basr@gu-thesistrack.edu.pk",
                       password_hash=hash_password("BasrPass123"),
                       full_name="BASR Director", tenant_id="t-gu",
                       is_active=True, is_verified=True))
    db.flush()
    db.add(models.UserRole(user_id="u-basr", role_id="role-basr_director",
                           tenant_id="t-gu"))
    db.commit()
    headers = auth_headers("u-basr", "basr@gu-thesistrack.edu.pk",
                           "t-gu", ["basr_director"])
    r = client.post("/api/v1/basr/decisions",
                    json={"case_id": "case-1", "decision_type": "approved",
                          "remarks": "Approved in test."},
                    headers=headers)
    assert r.status_code in (200, 201), r.text
    rows = _outbox(db, "basr_decision_recorded")
    assert {row.recipient for row in rows} == {
        "stu1@gu-thesistrack.edu.pk", "sup1@gu-thesistrack.edu.pk"}
    # stage-move email suppressed: no duplicate stage email for decision
    assert _outbox(db, "case_stage_changed") == []


def test_dedup_same_event_twice(api):
    client, db, ids = api
    case = db.query(models.ResearchCase).filter_by(id="case-1").first()
    for _ in range(2):
        notify_case_parties(db, case, event_type="case.comment",
                            title="New comment on TT-GU-2026-0001",
                            body="A new comment was added.",
                            exclude_user_id="u-coord")
        db.commit()
    rows = _outbox(db, "case.comment")
    assert len(rows) == 2  # student + supervisor, once each


def test_email_failure_does_not_break_transition(api, monkeypatch):
    client, db, ids = api
    import app.services.outbox as outbox_svc

    def boom(*a, **k):
        raise RuntimeError("outbox down")

    monkeypatch.setattr(outbox_svc, "enqueue_email", boom)
    r = client.post("/api/v1/research-cases/case-1/transition",
                    json={"action": "advance"}, headers=coord_h())
    assert r.status_code == 200, r.text
    case = db.query(models.ResearchCase).filter_by(id="case-1").first()
    db.refresh(case)
    assert case.current_stage_order == 2
