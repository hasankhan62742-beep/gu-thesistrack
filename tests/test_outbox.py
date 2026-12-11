"""Transactional outbox (borrow #5): dedup, atomic claim, retry /
backoff / dead-letter, admin retry endpoint + RBAC, send-email enqueue.
"""
from datetime import datetime, timedelta, timezone

import pytest

from _api_helpers import build_client, admin_h, stu1_h
import app.models as models
from app.services import outbox as outbox_svc
from app.services.outbox import SendResult


@pytest.fixture()
def api():
    client, db, ids = build_client()
    yield client, db, ids


def _enqueue(db, **kw):
    kw.setdefault("tenant_id", "t-gu")
    kw.setdefault("channel", "email")
    kw.setdefault("event_type", "basr_decision_recorded")
    kw.setdefault("recipient", "stu1@gu-thesistrack.edu.pk")
    kw.setdefault("title", "BASR decision")
    kw.setdefault("body", "Your case was decided.")
    return outbox_svc.enqueue(db, **kw)


def test_duplicate_event_key_single_message(api):
    client, db, ids = api
    m1 = _enqueue(db, dedup_key="basr_decision:d1:email")
    m2 = _enqueue(db, dedup_key="basr_decision:d1:email")
    db.commit()
    assert m1.id == m2.id
    assert db.query(models.OutboxMessage).count() == 1


def test_claim_is_atomic_one_winner(api):
    client, db, ids = api
    _enqueue(db, dedup_key="evt-1")
    db.commit()
    first = outbox_svc.claim_batch(db, limit=10)
    assert len(first) == 1
    assert first[0].status == "claimed"
    assert first[0].lease_owner is not None
    db.commit()
    # Second claim attempt (a second worker) wins nothing.
    second = outbox_svc.claim_batch(db, limit=10)
    assert second == []
    db.commit()


def test_failed_delivery_retries_with_backoff_then_dead_letters(api):
    client, db, ids = api
    _enqueue(db, dedup_key="evt-flaky", max_attempts=2)
    db.commit()

    def always_fail(row):
        return SendResult(sent=False, error="Resend 500")

    s1 = outbox_svc.drain(db, always_fail, limit=10)
    assert s1 == {"claimed": 1, "sent": 0, "failed": 1, "dead_lettered": 0}
    row = db.query(models.OutboxMessage).first()
    assert row.status == "failed" and row.attempt_count == 1
    assert row.next_attempt_at is not None  # backoff scheduled
    assert db.query(models.OutboxDeliveryAttempt).count() == 1

    # Not due yet -> second drain claims nothing.
    assert outbox_svc.drain(db, always_fail, limit=10)["claimed"] == 0

    # Force due, drain again -> attempts exhausted -> dead-lettered.
    row.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    s2 = outbox_svc.drain(db, always_fail, limit=10)
    assert s2["dead_lettered"] == 1
    row = db.query(models.OutboxMessage).first()
    assert row.status == "dead_lettered" and row.attempt_count == 2
    assert db.query(models.OutboxDeliveryAttempt).count() == 2


def test_stale_lease_recovery(api):
    client, db, ids = api
    _enqueue(db, dedup_key="evt-stale")
    db.commit()
    claimed = outbox_svc.claim_batch(db, limit=10, lease_seconds=1)
    assert len(claimed) == 1
    db.commit()
    # Simulate a worker that died: lease expired, message still claimed.
    row = db.query(models.OutboxMessage).first()
    row.lease_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    recovered = outbox_svc.recover_stale_leases(db)
    assert recovered == 1
    row = db.query(models.OutboxMessage).first()
    assert row.status == "pending"
    # Recovery schedules exponential backoff, so the message is not due
    # immediately — force it due, then it can be claimed again.
    assert row.next_attempt_at > datetime.now(timezone.utc)
    row.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    assert len(outbox_svc.claim_batch(db, limit=10)) == 1


def test_successful_delivery_marks_sent(api):
    client, db, ids = api
    _enqueue(db, dedup_key="evt-ok")
    db.commit()
    summary = outbox_svc.drain(
        db, lambda row: SendResult(sent=True, provider_message_id="re_123"), limit=10)
    assert summary == {"claimed": 1, "sent": 1, "failed": 0, "dead_lettered": 0}
    row = db.query(models.OutboxMessage).first()
    assert row.status == "sent" and row.provider_message_id == "re_123"
    assert row.sent_at is not None


def _dead_letter_one(db):
    _enqueue(db, dedup_key="evt-dead", max_attempts=1)
    db.commit()
    outbox_svc.drain(db, lambda row: SendResult(sent=False, error="boom"), limit=10)
    return db.query(models.OutboxMessage).first()


def test_admin_retry_requeues_dead_lettered(api):
    client, db, ids = api
    row = _dead_letter_one(db)
    assert row.status == "dead_lettered"
    r = client.post(f"/api/v1/admin/outbox/{row.id}/retry", headers=admin_h())
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending"
    assert r.json()["attempt_count"] == 0
    # The endpoint runs in its own session: expire the fixture session's
    # cached copy before re-reading.
    db.expire_all()
    assert db.query(models.OutboxMessage).first().status == "pending"


def test_admin_retry_non_admin_403(api):
    client, db, ids = api
    row = _dead_letter_one(db)
    r = client.post(f"/api/v1/admin/outbox/{row.id}/retry", headers=stu1_h())
    assert r.status_code == 403
    assert db.query(models.OutboxMessage).first().status == "dead_lettered"


def test_admin_retry_pending_message_409(api):
    client, db, ids = api
    row = _enqueue(db, dedup_key="evt-pending")
    db.commit()
    r = client.post(f"/api/v1/admin/outbox/{row.id}/retry", headers=admin_h())
    assert r.status_code == 409


def test_send_email_enqueues_not_sends(api):
    client, db, ids = api
    body = {"email": "stu1@gu-thesistrack.edu.pk", "event_type": "basr_decision_recorded",
            "title": "Decision", "body": "Approved.", "dedup_key": "dec:d1:email"}
    r = client.post("/api/v1/notifications/send-email", json=body, headers=admin_h())
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending"
    # Same dedup key again -> same message, still one row.
    r2 = client.post("/api/v1/notifications/send-email", json=body, headers=admin_h())
    assert r2.json()["id"] == r.json()["id"]
    assert db.query(models.OutboxMessage).count() == 1
    # Students may not enqueue email.
    assert client.post("/api/v1/notifications/send-email", json=body, headers=stu1_h()).status_code == 403


def test_drain_endpoint_refuses_when_email_not_live(api, monkeypatch):
    client, db, ids = api
    _enqueue(db, dedup_key="evt-drain-refuse")
    db.commit()
    r = client.post("/api/v1/admin/outbox/drain", headers=admin_h())
    assert r.status_code == 409  # NOTIFICATION_MODE=demo in tests
    assert db.query(models.OutboxMessage).first().status == "pending"


def test_drain_endpoint_delivers_when_live(api, monkeypatch):
    client, db, ids = api
    from app.routers import admin as admin_router
    from app.services.notifications import NotificationRecord
    _enqueue(db, dedup_key="evt-drain-live")
    db.commit()
    monkeypatch.setattr(admin_router, "EMAIL_PROVIDER", "resend")
    monkeypatch.setattr(admin_router._email_service, "mode", "live")
    monkeypatch.setattr(
        admin_router._email_service, "_send_email_resend",
        lambda email, event_type, title, body: NotificationRecord(
            event_type=event_type, channel="email", recipient=email, title=title,
            body=body, status="sent", external_id="re_test123",
            detail="Sent via Resend (test fake)."))
    r = client.post("/api/v1/admin/outbox/drain", headers=admin_h())
    assert r.status_code == 200, r.text
    assert r.json()["sent"] == 1
    row = db.query(models.OutboxMessage).first()
    assert row.status == "sent" and row.provider_message_id == "re_test123"
    # Non-admin may not drain.
    assert client.post("/api/v1/admin/outbox/drain", headers=stu1_h()).status_code == 403
