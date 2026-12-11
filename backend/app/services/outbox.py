"""Transactional outbox (Borrow #5).

Pattern: PGSMS ``OutboxMessage`` / ``OutboxDeliveryAttempt`` +
``src/lib/outbox/service.ts`` (MIT, "Team DevOps") — pattern adapted,
not copied. One deliberate improvement over PGSMS: PGSMS's own audit
(M8) warns its email is at-least-once because it has NO dedup key.
We add one — ``(tenant_id, dedup_key)`` is UNIQUE in the database, so
the same event can never enqueue twice even if the caller retries.

Lifecycle: pending -> claimed -> sent | failed -> pending (retry, with
exponential backoff via ``next_attempt_at``) -> dead_lettered after
``max_attempts``.

Atomic claiming: a single UPDATE ... WHERE status='pending' stamps a
lease owner + lease expiry. Two workers running the same UPDATE can
never claim the same row: the WHERE clause only matches rows that are
still pending (and due), and each UPDATE commits the lease before the
other worker's UPDATE sees the row. The claimer then selects only the
rows carrying its own lease owner id.

Delivery itself is NOT in this module: the drain worker calls a
``sender`` callable (the Resend path in services/notifications.py), so
this module stays testable without network access and without
importing the notification adapters.
"""
from __future__ import annotations

import json
import secrets
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .. import models

DEFAULT_MAX_ATTEMPTS = 5
DEFAULT_LEASE_SECONDS = 120
BASE_BACKOFF_SECONDS = 30
MAX_BACKOFF_SECONDS = 3600  # 1 hour


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _backoff_seconds(attempt_count: int) -> int:
    """Exponential backoff: 30s, 60s, 120s, 240s, ... capped at 1 hour."""
    return min(BASE_BACKOFF_SECONDS * (2 ** max(0, attempt_count - 1)), MAX_BACKOFF_SECONDS)


@dataclass
class SendResult:
    """What the sender callable must return for one message."""
    sent: bool
    provider_message_id: str | None = None
    error: str | None = None


def enqueue(db: Session, *, tenant_id: str, channel: str, event_type: str,
            recipient: str, title: str, body: str,
            dedup_key: str | None = None,
            max_attempts: int = DEFAULT_MAX_ATTEMPTS) -> models.OutboxMessage:
    """Enqueue a message. Idempotent on ``dedup_key``: if a message with
    the same (tenant, dedup_key) already exists, the existing row is
    returned and NO second message is created. Caller owns the commit."""
    if dedup_key:
        existing = (
            db.query(models.OutboxMessage)
            .filter(models.OutboxMessage.tenant_id == tenant_id,
                    models.OutboxMessage.dedup_key == dedup_key)
            .first()
        )
        if existing is not None:
            return existing
    row = models.OutboxMessage(
        tenant_id=tenant_id, dedup_key=dedup_key, channel=channel,
        event_type=event_type, recipient=recipient, title=title, body=body,
        status="pending", max_attempts=max_attempts,
        next_attempt_at=_now(),
    )
    db.add(row)
    db.flush()
    return row


def claim_batch(db: Session, *, limit: int = 20,
                lease_seconds: int = DEFAULT_LEASE_SECONDS,
                tenant_id: str | None = None) -> list[models.OutboxMessage]:
    """Atomically claim up to ``limit`` due pending messages.

    One UPDATE stamps a fresh lease owner id on rows that are still
    pending (or failed-but-due for retry) and due (``next_attempt_at <=
    now``); the rows are then selected back by that lease owner. A
    second concurrent claimer cannot win the same rows because their
    status is no longer pending/failed by the time its UPDATE runs.
    Stale leases (a worker that died mid-delivery) are recovered by
    :func:`recover_stale_leases` before claiming, so they become
    pending again.
    """
    now = _now()
    recover_stale_leases(db, now=now)
    lease_owner = f"worker-{secrets.token_hex(8)}"
    lease_expires = now + timedelta(seconds=lease_seconds)
    # Claimable: pending (never tried) AND failed-but-due (retry with
    # backoff). A failed message whose next_attempt_at is still in the
    # future is not due yet and stays put.
    q = (
        db.query(models.OutboxMessage)
        .filter(models.OutboxMessage.status.in_(("pending", "failed")),
                models.OutboxMessage.next_attempt_at <= now)
        .order_by(models.OutboxMessage.created_at)
    )
    if tenant_id:
        q = q.filter(models.OutboxMessage.tenant_id == tenant_id)
    ids = [r.id for r in q.limit(limit).all()]
    if not ids:
        return []
    # Single UPDATE ... WHERE status IN (...): the atomic claim.
    db.query(models.OutboxMessage).filter(
        models.OutboxMessage.id.in_(ids),
        models.OutboxMessage.status.in_(("pending", "failed")),
    ).update(
        {"status": "claimed", "lease_owner": lease_owner,
         "lease_expires_at": lease_expires},
        synchronize_session=False,
    )
    db.flush()
    return (
        db.query(models.OutboxMessage)
        .filter(models.OutboxMessage.lease_owner == lease_owner)
        .order_by(models.OutboxMessage.created_at)
        .all()
    )


def recover_stale_leases(db: Session, *, now: datetime | None = None) -> int:
    """Return claimed messages whose lease expired to pending (with
    backoff), so a crashed worker never strands a message forever.
    Returns the number of messages recovered."""
    now = now or _now()
    stale = (
        db.query(models.OutboxMessage)
        .filter(models.OutboxMessage.status == "claimed",
                models.OutboxMessage.lease_expires_at <= now)
        .all()
    )
    for row in stale:
        row.status = "pending"
        row.lease_owner = None
        row.lease_expires_at = None
        row.next_attempt_at = now + timedelta(seconds=_backoff_seconds(row.attempt_count))
    if stale:
        db.flush()
    return len(stale)


def _record_attempt(db: Session, row: models.OutboxMessage, *, outcome: str,
                    provider_message_id: str | None, error: str | None,
                    duration_ms: int) -> None:
    db.add(models.OutboxDeliveryAttempt(
        tenant_id=row.tenant_id, message_id=row.id, outcome=outcome,
        provider_message_id=provider_message_id, error=error,
        duration_ms=duration_ms,
    ))


def deliver_one(db: Session, row: models.OutboxMessage, sender) -> models.OutboxMessage:
    """Deliver one claimed message via ``sender(row) -> SendResult``.
    On success: status sent. On failure: attempt_count += 1, backoff,
    and dead_lettered once max_attempts is exhausted. Caller commits."""
    started = time.monotonic()
    try:
        result = sender(row)
    except Exception as exc:  # sender must never take the drain down
        result = SendResult(sent=False, error=f"sender raised: {exc!r}"[:500])
    duration_ms = int((time.monotonic() - started) * 1000)
    now = _now()
    if result.sent:
        row.status = "sent"
        row.provider_message_id = result.provider_message_id
        row.sent_at = now
        row.last_error = None
        row.lease_owner = None
        row.lease_expires_at = None
        _record_attempt(db, row, outcome="sent",
                        provider_message_id=result.provider_message_id,
                        error=None, duration_ms=duration_ms)
    else:
        row.attempt_count += 1
        row.last_error = (result.error or "delivery failed")[:1000]
        row.lease_owner = None
        row.lease_expires_at = None
        _record_attempt(db, row, outcome="failed",
                        provider_message_id=result.provider_message_id,
                        error=row.last_error, duration_ms=duration_ms)
        if row.attempt_count >= row.max_attempts:
            row.status = "dead_lettered"
            row.next_attempt_at = None
        else:
            row.status = "failed"
            row.next_attempt_at = now + timedelta(seconds=_backoff_seconds(row.attempt_count))
    db.flush()
    return row


def drain(db: Session, sender, *, limit: int = 20,
          lease_seconds: int = DEFAULT_LEASE_SECONDS,
          tenant_id: str | None = None) -> dict:
    """Claim due messages and deliver them. Returns a summary dict.
    Safe to call from a cron endpoint or a worker command; claiming is
    atomic, so concurrent drains cannot double-deliver."""
    claimed = claim_batch(db, limit=limit, lease_seconds=lease_seconds,
                          tenant_id=tenant_id)
    summary = {"claimed": len(claimed), "sent": 0, "failed": 0, "dead_lettered": 0}
    for row in claimed:
        deliver_one(db, row, sender)
        if row.status == "sent":
            summary["sent"] += 1
        elif row.status == "dead_lettered":
            summary["dead_lettered"] += 1
        else:
            summary["failed"] += 1
    db.commit()
    return summary


def retry_message(db: Session, row: models.OutboxMessage) -> models.OutboxMessage:
    """Admin retry: re-queue a failed or dead-lettered message from
    scratch (attempts reset — it is a deliberate human decision, not
    an automatic retry). Only failed/dead_lettered may be retried."""
    if row.status not in ("failed", "dead_lettered"):
        raise ValueError(f"Only failed or dead-lettered messages can be retried (status={row.status})")
    row.status = "pending"
    row.attempt_count = 0
    row.next_attempt_at = _now()
    row.last_error = None
    row.lease_owner = None
    row.lease_expires_at = None
    db.flush()
    return row


def enqueue_email(db: Session, *, tenant_id: str, event_type: str,
                  recipient_email: str, title: str, body: str,
                  dedup_key: str | None = None) -> models.OutboxMessage:
    """Enqueue an email through the outbox (the notification service's
    send path — see services/notifications.py). Delivery happens in
    :func:`drain`, never fire-and-forget at enqueue time."""
    return enqueue(db, tenant_id=tenant_id, channel="email",
                   event_type=event_type, recipient=recipient_email,
                   title=title, body=body, dedup_key=dedup_key)
