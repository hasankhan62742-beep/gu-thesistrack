"""Notifications: in-app (real), email/WhatsApp (adapter — DEMO mode
simulates and never claims delivery).

SECURITY FIX (Layer 2): sending is staff-only (notifications:manage).
Previously any authenticated user — including a student — could send
in-app notifications to any user_id or WhatsApp messages to any phone
number, because the send endpoints only required authentication.
Sends are now Pydantic-validated bodies, not raw query params, and the
in-app target must belong to the caller's tenant."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..auth import CurrentUser, assert_same_tenant, get_current_user, require_permission
from ..database import get_db
from .. import models, schemas
from ..services.notifications import NotificationService, NOTIFICATION_EVENTS, verify_whatsapp_signature

router = APIRouter(prefix="/notifications", tags=["notifications"])
_service = NotificationService()

@router.get("")
def list_notifications(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                       db: Session = Depends(get_db),
                       user: CurrentUser = Depends(get_current_user)):
    """The caller's OWN stored in-app notifications.

    Notifications are personal: every role (admin included) sees only
    rows addressed to them. Returning other users' rows to managers
    made the unread badge count notifications the caller could never
    mark read, so the badge never cleared.
    Rows are written by the notification service when events fire; an empty
    production database returns [] — never fabricated notifications."""
    q = db.query(models.Notification).filter(
        models.Notification.tenant_id == user.tenant_id,
        models.Notification.user_id == user.id)
    rows = (q.order_by(models.Notification.created_at.desc())
            .offset((page - 1) * page_size).limit(page_size).all())
    return [{"id": r.id, "user_id": r.user_id, "case_id": r.case_id, "event_type": r.event_type,
             "channel": r.channel, "title": r.title, "body": r.body, "status": r.status,
             "read_at": r.read_at.isoformat() if r.read_at else None,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]

@router.get("/events")
def events(user: CurrentUser = Depends(get_current_user)):
    return {"events": NOTIFICATION_EVENTS, "mode": _service.mode,
            "note": ("Notification email/WhatsApp sends are not enabled yet; "
                     "email is configured for account verification codes. "
                     "Nothing is claimed as delivered unless it was sent.")}

@router.post("/send-in-app")
def send_in_app(body: schemas.NotificationSendRequest,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_permission("notifications:manage"))):
    target = db.query(models.User).filter(models.User.id == body.user_id).first()
    if target is None:
        raise HTTPException(404, "Recipient not found")
    assert_same_tenant(user, target.tenant_id)
    # Persist a real in-app row (audit M4) instead of an in-memory list.
    row = models.Notification(
        tenant_id=user.tenant_id, user_id=body.user_id, event_type=body.event_type,
        channel="in_app", title=body.title, body=body.body, status="sent")
    db.add(row)
    db.add(models.AuditLog(tenant_id=user.tenant_id, actor_id=user.id,
                           actor_email=user.email, action="notification.send_in_app",
                           resource_type="user", resource_id=body.user_id,
                           details=f"In-app notification: {body.title}"))
    db.commit()
    return {"status": "sent", "channel": "in_app",
            "detail": "Stored in-app notification."}

@router.post("/send-email")
def send_email(body: schemas.EmailSendRequest,
               db: Session = Depends(get_db),
               user: CurrentUser = Depends(require_permission("notifications:manage"))):
    """Enqueue an email in the transactional outbox (borrow #5).

    This endpoint does NOT send the email — it queues it (deduped by
    ``dedup_key`` when given) and returns the queued message id. The
    drain worker (POST /admin/outbox/drain, or scripts/drain_outbox.py)
    delivers it via Resend with retry + dead-lettering. Delivery is
    therefore never claimed here."""
    # Recipient must be a user in the caller's tenant (audit M4): this
    # endpoint must not be a general-purpose mail cannon.
    recipient = db.query(models.User).filter(
        models.User.email == body.email.strip().lower(),
        models.User.tenant_id == user.tenant_id).first()
    if not recipient:
        raise HTTPException(422, "Recipient is not a user in this tenant")
    db.add(models.AuditLog(tenant_id=user.tenant_id, actor_id=user.id,
                           actor_email=user.email, action="notification.send_email",
                           resource_type="user", resource_id=recipient.id,
                           details=f"Email queued: {body.title}"))
    row = _service.send_email_via_outbox(
        db, tenant_id=user.tenant_id, email=body.email,
        event_type=body.event_type, title=body.title, body=body.body,
        dedup_key=body.dedup_key)
    db.commit()
    return {"id": row.id, "status": row.status, "channel": row.channel,
            "detail": "Queued in the transactional outbox; delivery happens in the drain worker, never here."}


@router.post("/send-whatsapp")
def send_whatsapp(body: schemas.WhatsappSendRequest,
                  db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_permission("notifications:manage"))):
    msg = _service.send_whatsapp(body.phone, body.event_type, body.title, body.body,
                                 consent=body.consent, verified=body.verified)
    db.add(models.AuditLog(tenant_id=user.tenant_id, actor_id=user.id,
                           actor_email=user.email, action="notification.send_whatsapp",
                           resource_type="notification", resource_id=None,
                           details=f"WhatsApp attempt status={msg.status}: {body.title}"))
    db.commit()
    return {"status": msg.status, "channel": msg.channel, "detail": msg.detail}

@router.post("/whatsapp/webhook-verify")
def webhook_verify(payload: bytes, signature: str):
    # Signature verification helper; returns False when no secret configured.
    return {"valid": verify_whatsapp_signature(payload, signature)}


@router.post("/{notification_id}/read")
def mark_notification_read(notification_id: str,
                           db: Session = Depends(get_db),
                           user: CurrentUser = Depends(get_current_user)):
    """Mark one of YOUR notifications read (persisted read_at).

    Scoped to the caller's own rows in their tenant: another user's
    notification is a 404, so existence never leaks."""
    row = db.query(models.Notification).filter(
        models.Notification.id == notification_id,
        models.Notification.tenant_id == user.tenant_id,
        models.Notification.user_id == user.id).first()
    if not row:
        raise HTTPException(404, "Notification not found")
    if row.read_at is None:
        row.read_at = datetime.now(timezone.utc)
        db.commit()
    return {"id": row.id, "read_at": row.read_at.isoformat()}


@router.post("/read-all")
def mark_all_notifications_read(db: Session = Depends(get_db),
                                user: CurrentUser = Depends(get_current_user)):
    """Mark all of the caller's unread notifications read."""
    now = datetime.now(timezone.utc)
    updated = db.query(models.Notification).filter(
        models.Notification.tenant_id == user.tenant_id,
        models.Notification.user_id == user.id,
        models.Notification.read_at.is_(None)).update(
        {"read_at": now}, synchronize_session=False)
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="notification.read_all", resource_type="user",
        resource_id=user.id,
        details=f"Marked {updated} notification(s) read."))
    db.commit()
    return {"updated": updated, "read_at": now.isoformat()}
