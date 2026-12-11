"""Notifications: in-app (real), email/WhatsApp (adapter — DEMO mode
simulates and never claims delivery).

SECURITY FIX (Layer 2): sending is staff-only (notifications:manage).
Previously any authenticated user — including a student — could send
in-app notifications to any user_id or WhatsApp messages to any phone
number, because the send endpoints only required authentication.
Sends are now Pydantic-validated bodies, not raw query params, and the
in-app target must belong to the caller's tenant."""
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
    """Stored in-app notifications for this tenant (students: their own only).

    Rows are written by the notification service when events fire; an empty
    production database returns [] — never fabricated notifications."""
    q = db.query(models.Notification).filter(models.Notification.tenant_id == user.tenant_id)
    if "student" in user.roles and "university_admin" not in user.roles and "super_admin" not in user.roles:
        q = q.filter(models.Notification.user_id == user.id)
    rows = (q.order_by(models.Notification.created_at.desc())
            .offset((page - 1) * page_size).limit(page_size).all())
    return [{"id": r.id, "user_id": r.user_id, "case_id": r.case_id, "event_type": r.event_type,
             "channel": r.channel, "title": r.title, "body": r.body, "status": r.status,
             "read_at": r.read_at.isoformat() if r.read_at else None,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]

@router.get("/events")
def events(user: CurrentUser = Depends(get_current_user)):
    return {"events": NOTIFICATION_EVENTS, "mode": _service.mode,
            "note": "DEMO mode: email/WhatsApp are simulated, never claimed as delivered."}

@router.post("/send-in-app")
def send_in_app(body: schemas.NotificationSendRequest,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_permission("notifications:manage"))):
    target = db.query(models.User).filter(models.User.id == body.user_id).first()
    if target is None:
        raise HTTPException(404, "Recipient not found")
    assert_same_tenant(user, target.tenant_id)
    msg = _service.send_in_app(body.user_id, body.event_type, body.title, body.body)
    return {"status": msg.status, "channel": msg.channel, "detail": msg.detail}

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
    row = _service.send_email_via_outbox(
        db, tenant_id=user.tenant_id, email=body.email,
        event_type=body.event_type, title=body.title, body=body.body,
        dedup_key=body.dedup_key)
    db.commit()
    return {"id": row.id, "status": row.status, "channel": row.channel,
            "detail": "Queued in the transactional outbox; delivery happens in the drain worker, never here."}


@router.post("/send-whatsapp")
def send_whatsapp(body: schemas.WhatsappSendRequest,
                  user: CurrentUser = Depends(require_permission("notifications:manage"))):
    msg = _service.send_whatsapp(body.phone, body.event_type, body.title, body.body,
                                 consent=body.consent, verified=body.verified)
    return {"status": msg.status, "channel": msg.channel, "detail": msg.detail}

@router.post("/whatsapp/webhook-verify")
def webhook_verify(payload: bytes, signature: str):
    # Signature verification helper; returns False when no secret configured.
    return {"valid": verify_whatsapp_signature(payload, signature)}
