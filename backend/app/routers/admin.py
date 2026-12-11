"""University administration: users, roles, faculties, departments,
programs, settings. Admin-only."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..audit import write_audit
from ..auth import CurrentUser, assert_same_tenant, hash_password, require_roles, ALL_ROLES
from ..database import get_db
from .. import models, schemas
from ..services import outbox as outbox_svc
from ..services.notifications import EMAIL_PROVIDER, NotificationService
from .documents import cleanup_expired_upload_sessions

router = APIRouter(prefix="/admin", tags=["admin"])

# The drain worker delivers queued email through the Resend adapter.
# In tests this instance's _send_email_resend is monkeypatched; in
# production it performs the real Resend call (see services/notifications).
_email_service = NotificationService()


def _outbox_out(row: models.OutboxMessage) -> schemas.OutboxMessageOut:
    return schemas.OutboxMessageOut(
        id=row.id, dedup_key=row.dedup_key, channel=row.channel,
        event_type=row.event_type, recipient=row.recipient, title=row.title,
        status=row.status, attempt_count=row.attempt_count,
        max_attempts=row.max_attempts, next_attempt_at=row.next_attempt_at,
        last_error=row.last_error, provider_message_id=row.provider_message_id,
        sent_at=row.sent_at, created_at=row.created_at,
    )


@router.get("/outbox", response_model=list[schemas.OutboxMessageOut])
def list_outbox(status: str | None = Query(None),
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    q = db.query(models.OutboxMessage).filter(models.OutboxMessage.tenant_id == user.tenant_id)
    if status:
        q = q.filter(models.OutboxMessage.status == status)
    rows = q.order_by(models.OutboxMessage.created_at.desc()).limit(200).all()
    return [_outbox_out(r) for r in rows]


@router.post("/outbox/drain")
def drain_outbox(limit: int = Query(20, ge=1, le=100),
                 db: Session = Depends(get_db),
                 user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    """Drain the transactional outbox (borrow #5): claim due messages
    and deliver them via the Resend adapter. Callable from a cron or a
    worker command (see backend/scripts/drain_outbox.py).

    Refuses to run while email is not live — burning retry attempts on
    messages that were never really attempted would be dishonest
    bookkeeping. Messages simply stay queued until live mode is on."""
    if not _email_service.is_live or EMAIL_PROVIDER != "resend":
        raise HTTPException(
            409,
            "Email delivery is not live (NOTIFICATION_MODE != live or "
            "EMAIL_PROVIDER != resend); queued messages stay pending and "
            "no delivery is attempted.",
        )

    def _sender(row: models.OutboxMessage) -> outbox_svc.SendResult:
        rec = _email_service._send_email_resend(
            row.recipient, row.event_type, row.title, row.body)
        if rec.status == "sent":
            return outbox_svc.SendResult(sent=True, provider_message_id=rec.external_id)
        return outbox_svc.SendResult(sent=False, error=rec.detail)

    summary = outbox_svc.drain(db, _sender, limit=limit, tenant_id=user.tenant_id)
    write_audit(db, tenant_id=user.tenant_id, action="outbox.drain",
                resource_type="outbox", actor=user,
                details=f"Outbox drain by admin: {summary}")
    db.commit()
    return summary


@router.post("/outbox/{message_id}/retry", response_model=schemas.OutboxMessageOut)
def retry_outbox_message(message_id: str, db: Session = Depends(get_db),
                         user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    row = (db.query(models.OutboxMessage)
           .filter(models.OutboxMessage.id == message_id,
                   models.OutboxMessage.tenant_id == user.tenant_id).first())
    if not row:
        raise HTTPException(404, "Outbox message not found")
    try:
        outbox_svc.retry_message(db, row)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    write_audit(db, tenant_id=user.tenant_id, action="outbox.retry",
                resource_type="outbox_message", resource_id=row.id, actor=user,
                details=f"Admin re-queued {row.status} message to {row.recipient} ({row.event_type})")
    db.commit()
    db.refresh(row)
    return _outbox_out(row)


@router.post("/upload-sessions/cleanup")
def cleanup_upload_sessions(db: Session = Depends(get_db),
                            user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    """Expire stale staged-upload sessions (borrow #1). Sessions that
    were never verified hold no document record; their storage bytes
    are orphaned by design and swept by a lifecycle rule on the
    `sessions/` storage prefix."""
    expired = cleanup_expired_upload_sessions(db)
    return {"expired": expired}

@router.post("/users", response_model=schemas.UserOut, status_code=201)
def create_user(body: schemas.UserCreate, db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    # SECURITY FIX (Layer 2): an admin may only create users in their OWN
    # tenant — previously body.tenant_id was trusted unchecked, so an
    # admin of tenant A could create accounts in tenant B.
    assert_same_tenant(user, body.tenant_id)
    unknown = [r for r in body.roles if r not in ALL_ROLES]
    if unknown:
        raise HTTPException(422, f"Unknown role(s): {', '.join(unknown)}")
    if db.query(models.User).filter(models.User.email == body.email).first():
        raise HTTPException(409, "Email already registered")
    u = models.User(tenant_id=body.tenant_id, email=body.email, full_name=body.full_name,
                    phone=body.phone, password_hash=hash_password(body.password))
    db.add(u); db.flush()
    for role_name in body.roles:
        role = db.query(models.Role).filter(models.Role.name == role_name).first()
        if role:
            db.add(models.UserRole(user_id=u.id, role_id=role.id, tenant_id=body.tenant_id, granted_by=user.id))
    # Audit the account creation and every role grant (Layer 2).
    write_audit(db, tenant_id=body.tenant_id, action="user.created",
                resource_type="user", resource_id=u.id, actor=user,
                details=f"Account created for {body.email} with roles: {', '.join(body.roles)}")
    for role_name in body.roles:
        write_audit(db, tenant_id=body.tenant_id, action="role.granted",
                    resource_type="user", resource_id=u.id, actor=user,
                    details=f"Role '{role_name}' granted to {body.email}")
    db.commit(); db.refresh(u)
    return schemas.UserOut(id=u.id, email=u.email, full_name=u.full_name, tenant_id=u.tenant_id, roles=body.roles)

@router.get("/roles")
def list_roles(user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    return {"roles": ALL_ROLES}

@router.get("/integrations")
def list_integrations(db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    rows = db.query(models.IntegrationSetting).filter(models.IntegrationSetting.tenant_id == user.tenant_id).all()
    return [{"provider": r.provider, "is_configured": r.is_configured, "is_enabled": r.is_enabled,
             "last_test_status": r.last_test_status} for r in rows]
