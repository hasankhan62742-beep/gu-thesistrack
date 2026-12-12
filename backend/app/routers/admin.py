"""University administration: users, roles, faculties, departments,
programs, settings. Admin-only.

Everyone self-signs-up as a student (see routers/auth.py); every other
role — BASR director, supervisor, HoD, … — is granted here, by the
university admin, from inside the app."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session
from ..audit import write_audit
from ..auth import (
    CurrentUser, assert_same_tenant, hash_password, require_roles, ALL_ROLES,
    revoke_all_refresh_tokens,
)
from ..database import get_db
from ..profiles import load_profiles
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
    expired = cleanup_expired_upload_sessions(db, tenant_id=user.tenant_id)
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
    if "super_admin" in body.roles and "super_admin" not in user.roles:
        raise HTTPException(403, "Only a Super Admin may grant the Super Admin role")
    body.email = body.email.strip().lower()
    if db.query(models.User).filter(models.User.email == body.email).first():
        raise HTTPException(409, "Email already registered")
    # Admin-created accounts are trusted: active + verified, so the
    # self-signup email-verification gate never locks staff out.
    u = models.User(tenant_id=body.tenant_id, email=body.email, full_name=body.full_name,
                    phone=body.phone, password_hash=hash_password(body.password),
                    is_active=True, is_verified=True)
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

def _set_tenant_context(db: Session, tenant_id: str) -> None:
    """Transaction-local RLS context (Postgres only) so tenant-scoped
    writes pass the FORCED-RLS policies — same pattern as self-signup."""
    try:
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            db.execute(text("SELECT set_config('app.tenant_id', :t, true)"),
                       {"t": tenant_id})
    except Exception:
        pass


def _admin_user_out(db: Session, u: models.User,
                    profile: schemas.ProfileOut | None = None
                    ) -> schemas.AdminUserOut:
    role_ids = [r.role_id for r in u.roles]
    names = []
    if role_ids:
        names = sorted(r.name for r in db.query(models.Role)
                       .filter(models.Role.id.in_(role_ids)).all())
    if profile is None:
        profile = load_profiles(db, u.tenant_id, [u.id])[u.id]
    return schemas.AdminUserOut(
        id=u.id, full_name=u.full_name, email=u.email, roles=names,
        is_active=bool(u.is_active), is_verified=bool(u.is_verified),
        created_at=u.created_at, profile=profile)


def _target_user(db: Session, admin: CurrentUser, user_id: str) -> models.User:
    target = (db.query(models.User)
              .filter(models.User.id == user_id,
                      models.User.deleted_at.is_(None)).first())
    if target is None or target.tenant_id != admin.tenant_id:
        # Same response either way — other tenants' users are invisible.
        raise HTTPException(404, "User not found")
    return target


@router.get("/users", response_model=list[schemas.AdminUserOut])
def list_users(db: Session = Depends(get_db),
               user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    """Tenant-scoped user list for the admin Users & Roles table.
    Includes each user's self-built profile — the admin sees everything."""
    _set_tenant_context(db, user.tenant_id)
    rows = (db.query(models.User)
            .filter(models.User.tenant_id == user.tenant_id,
                    models.User.deleted_at.is_(None))
            .order_by(models.User.created_at.asc()).limit(500).all())
    profiles = load_profiles(db, user.tenant_id, [u.id for u in rows])
    return [_admin_user_out(db, u, profiles[u.id]) for u in rows]


@router.patch("/users/{user_id}/roles", response_model=schemas.AdminUserOut)
def update_user_roles(user_id: str, body: schemas.UpdateUserRolesRequest,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    """Replace a user's role set. This is how a self-signed-up student
    becomes BASR director / supervisor / HoD etc. — admin-granted only."""
    unknown = [r for r in body.roles if r not in ALL_ROLES]
    if unknown:
        raise HTTPException(422, f"Unknown role(s): {', '.join(unknown)}")
    new_roles = sorted(set(body.roles))
    if "super_admin" in new_roles and "super_admin" not in user.roles:
        raise HTTPException(403, "Only a Super Admin may grant the Super Admin role")
    _set_tenant_context(db, user.tenant_id)
    target = _target_user(db, user, user_id)
    old_roles = _admin_user_out(db, target).roles
    for admin_role in ("university_admin", "super_admin"):
        if target.id == user.id and admin_role in old_roles \
                and admin_role not in new_roles:
            raise HTTPException(
                400, "You cannot remove your own admin role — "
                     "ask another admin to do it.")
    # Last-admin protection: never leave the tenant with no admin.
    if "university_admin" in old_roles and "university_admin" not in new_roles:
        admin_role_row = db.query(models.Role).filter(
            models.Role.name == "university_admin").first()
        if admin_role_row:
            others = db.query(models.UserRole).filter(
                models.UserRole.role_id == admin_role_row.id,
                models.UserRole.tenant_id == user.tenant_id,
                models.UserRole.user_id != target.id).count()
            if others == 0:
                raise HTTPException(
                    400, "Cannot remove the last University Admin of this tenant.")
    role_rows = {r.name: r for r in db.query(models.Role)
                 .filter(models.Role.name.in_(new_roles)).all()}
    missing = [r for r in new_roles if r not in role_rows]
    if missing:
        raise HTTPException(422, f"Role(s) not configured: {', '.join(missing)}")
    db.query(models.UserRole).filter(
        models.UserRole.user_id == target.id).delete()
    for name in new_roles:
        db.add(models.UserRole(user_id=target.id, role_id=role_rows[name].id,
                               tenant_id=target.tenant_id, granted_by=user.id))
    # Role change takes effect immediately: kill existing sessions so
    # stale role claims cannot ride the refresh chain (audit H4/M2).
    revoke_all_refresh_tokens(db, target.id)
    write_audit(db, tenant_id=user.tenant_id, action="user.roles_updated",
                resource_type="user", resource_id=target.id, actor=user,
                details=(f"Roles for {target.email}: "
                         f"{', '.join(old_roles) or '(none)'} -> "
                         f"{', '.join(new_roles)}"))
    db.commit()
    db.refresh(target)
    return _admin_user_out(db, target)


@router.patch("/users/{user_id}", response_model=schemas.AdminUserOut)
def update_user_active(user_id: str, body: schemas.UpdateUserActiveRequest,
                       db: Session = Depends(get_db),
                       user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    """Disable / re-enable an account (login refuses inactive accounts)."""
    _set_tenant_context(db, user.tenant_id)
    target = _target_user(db, user, user_id)
    if target.id == user.id and not body.is_active:
        raise HTTPException(400, "You cannot disable your own account.")
    target.is_active = body.is_active
    db.add(target)
    if not body.is_active:
        revoke_all_refresh_tokens(db, target.id)
    write_audit(db, tenant_id=user.tenant_id,
                action="user.enabled" if body.is_active else "user.disabled",
                resource_type="user", resource_id=target.id, actor=user,
                details=f"Account {target.email} "
                        f"{'enabled' if body.is_active else 'disabled'} by admin")
    db.commit()
    db.refresh(target)
    return _admin_user_out(db, target)


@router.get("/roles")
def list_roles(user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    return {"roles": ALL_ROLES}

@router.get("/integrations")
def list_integrations(db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    rows = db.query(models.IntegrationSetting).filter(models.IntegrationSetting.tenant_id == user.tenant_id).all()
    return [{"provider": r.provider, "is_configured": r.is_configured, "is_enabled": r.is_enabled,
             "last_test_status": r.last_test_status} for r in rows]
