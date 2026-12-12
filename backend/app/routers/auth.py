"""Auth endpoints (Layer 1 + 2 + 3).

POST /api/v1/auth/register — self-signup (student role only): creates an
unverified account and emails a 6-digit verification code (real Resend
send, never simulated). POST /auth/verify-email completes signup;
POST /auth/resend-verification re-issues a code (60s cooldown). Staff
accounts are still created by the admin only (see admin router).

POST /api/v1/auth/login — JWT login; passwords are bcrypt-hashed, never
stored plaintext. Unverified self-signup accounts cannot log in
(403 email_not_verified) until the emailed code is confirmed.
Rate-limited to 5 attempts/minute per client IP (slowapi) AND locked
after 5 consecutive failed logins for 15 minutes (per account).

Access tokens live 15 minutes; refresh tokens are opaque, hashed at
rest, single-use and rotated on every use (reuse of a rotated token
revokes the whole token family — see app/auth.py).

MFA (TOTP) is enforced server-side for admin / BASR / ORIC roles once
enrolled: login with a correct password but no second factor returns
401 {"detail": {"code": "mfa_required", "mfa_token": ...}} and no
tokens; POST /auth/mfa/verify completes the login. Recovery codes are
one-time and hashed.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import write_audit
from ..auth import (
    LOCKOUT_MINUTES,
    MAX_FAILED_LOGINS,
    CurrentUser,
    create_access_token,
    create_refresh_token,
    get_current_user,
    hash_password,
    revoke_all_refresh_tokens,
    revoke_refresh_token_family,
    rotate_refresh_token,
    verify_password,
    verify_refresh_token,
)
from ..database import get_db
from ..mfa import (
    MFA_ROLES,
    decrypt_secret,
    encrypt_secret,
    generate_recovery_codes,
    hash_recovery_code,
    new_totp_secret,
    provisioning_uri,
    recovery_code_matches,
    verify_totp,
)
from .. import intake as intake_svc
from ..profiles import load_profiles, validate_avatar

router = APIRouter(prefix="/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address, default_limits=[])

logger = logging.getLogger(__name__)

# --- Self-signup email verification -------------------------------------
# Self-signup always lands in the pilot tenant with the student role only.
# The tenant id is needed up front because RLS is FORCED: the tenants row
# itself is only visible when app.tenant_id matches it, so the context is
# set from this id before any query (same pattern as the prod seed).
SIGNUP_TENANT_ID = os.environ.get(
    "SELF_SIGNUP_TENANT_ID", "0e2e3e37-9722-46c3-8a52-dc82fc036adc")
VERIFICATION_CODE_TTL_MINUTES = 15
VERIFICATION_MAX_ATTEMPTS = 5
VERIFICATION_RESEND_COOLDOWN_SECONDS = 60

# --- Password reset by email code (migration 0011) -----------------------
# Same shape as signup verification (6-digit code, hashed at rest,
# 15-min expiry, 5-try cap, 60s resend cooldown) but purpose-separated
# columns and hash input, so a signup code can never reset a password
# and a reset code can never verify an account.
RESET_CODE_TTL_MINUTES = 15
RESET_MAX_ATTEMPTS = 5
RESET_RESEND_COOLDOWN_SECONDS = 60

# Precomputed bcrypt hash for timing-equalised unknown-email logins.
_DUMMY_PASSWORD_HASH = hash_password("timing-equalisation-dummy-password")

_REGISTER_MESSAGE = ("If this email can be registered, a 6-digit verification "
                     "code has been sent to it. Enter the code to finish "
                     "creating your account.")
_RESEND_MESSAGE = ("If an unverified account exists for this email, a new "
                   "verification code has been sent to it.")
_FORGOT_MESSAGE = ("If an account exists for this email, a 6-digit "
                   "password reset code has been sent to it. Enter the "
                   "code to choose a new password.")


def _set_tenant_context(db: Session, tenant_id: str) -> None:
    """Record the resolved tenant in the request's RLS context
    (Postgres only; no-op on SQLite). The after_begin listener in
    app/rls.py re-applies it after every commit, so tenant-scoped
    writes later in the request pass the FORCED-RLS policies under
    the restricted app role (a bare set_config would be dropped by
    the first mid-request commit — e.g. the audit row written after
    a failed login)."""
    from ..rls import set_rls_tenant
    set_rls_tenant(db, tenant_id)


def _hash_verification_code(user_id: str, code: str) -> str:
    """SHA-256 of "<user_id>:<code>" — the user id is the per-user salt,
    so identical codes for different users hash differently and the code
    itself is never stored."""
    return hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()


def _issue_verification_code(db: Session, user: models.User, now: datetime) -> str:
    """Generate a fresh 6-digit code, store only its hash, return the code
    (for the email — it is never logged or returned by the API)."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    user.verification_code_hash = _hash_verification_code(user.id, code)
    user.verification_expires_at = now + timedelta(minutes=VERIFICATION_CODE_TTL_MINUTES)
    # Attempts are NOT reset on re-issue within 24h (audit H7): the
    # 5-try cap must not be renewable by requesting fresh codes.
    last = _aware(user.verification_last_sent_at)
    if last is None or (now - last).total_seconds() >= 24 * 3600:
        user.verification_attempts = 0
    user.verification_last_sent_at = now
    db.add(user)
    return code


def _send_verification_email(email: str, code: str) -> None:
    """Really send the code via Resend (transactional — NOT gated by
    NOTIFICATION_MODE). Failures are logged server-side with the provider
    detail; the API response stays success-shaped either way, and a send
    is never claimed in the logs when it did not happen."""
    from ..services.notifications import NotificationService

    body = (
        "Assalam-o-Alaikum,\n\n"
        "Your GU ThesisTrack verification code is:\n\n"
        f"    {code}\n\n"
        f"This code expires in {VERIFICATION_CODE_TTL_MINUTES} minutes. "
        "Enter it on the verification screen to finish creating your account.\n\n"
        "If you did not create a GU ThesisTrack account, you can ignore this email.\n\n"
        "— GU ThesisTrack team\n"
        "GU ThesisTrack — Research Lifecycle & Thesis Governance\n"
        "Prototype — Proposed for Ghazi University"
    )
    record = NotificationService().send_transactional_email(
        email, "GU ThesisTrack \u2014 your verification code", body)
    if record.status != "sent":
        logger.error("Verification email to %s NOT sent: %s", email, record.detail)


def _hash_reset_code(user_id: str, code: str) -> str:
    """SHA-256 of "reset:<user_id>:<code>" — purpose-separated from the
    signup verification hash; the code itself is never stored."""
    return hashlib.sha256(f"reset:{user_id}:{code}".encode()).hexdigest()


def _issue_reset_code(db: Session, user: models.User, now: datetime) -> str:
    """Generate a fresh 6-digit reset code, store only its hash, return
    the code (for the email — never logged or returned by the API).
    Attempts are NOT reset on re-issue within 24h (same rule as signup
    verification, audit H7): the 5-try cap must not be renewable by
    requesting fresh codes."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    user.reset_code_hash = _hash_reset_code(user.id, code)
    user.reset_expires_at = now + timedelta(minutes=RESET_CODE_TTL_MINUTES)
    last = _aware(user.reset_last_sent_at)
    if last is None or (now - last).total_seconds() >= 24 * 3600:
        user.reset_attempts = 0
    user.reset_last_sent_at = now
    db.add(user)
    return code


def _send_reset_email(email: str, code: str) -> None:
    """Really send the reset code via Resend (transactional — NOT gated
    by NOTIFICATION_MODE). Failures are logged server-side; the API
    response stays success-shaped either way (no enumeration), and a
    send is never claimed in the logs when it did not happen."""
    from ..services.notifications import NotificationService

    body = (
        "Assalam-o-Alaikum,\n\n"
        "Your GU ThesisTrack password reset code is:\n\n"
        f"    {code}\n\n"
        f"This code expires in {RESET_CODE_TTL_MINUTES} minutes. "
        "Enter it on the password reset screen to choose a new password.\n\n"
        "If you did not request a password reset, you can ignore this "
        "email — your password will not change.\n\n"
        "— GU ThesisTrack team\n"
        "GU ThesisTrack — Research Lifecycle & Thesis Governance\n"
        "Prototype — Proposed for Ghazi University"
    )
    record = NotificationService().send_transactional_email(
        email, "GU ThesisTrack \u2014 password reset code", body)
    if record.status != "sent":
        logger.error("Password reset email to %s NOT sent: %s", email, record.detail)


def _aware(dt: datetime | None) -> datetime | None:
    """Normalise a DB datetime to timezone-aware UTC (SQLite returns naive)."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _client_ip(request: Request | None) -> str | None:
    try:
        return request.client.host if request is not None and request.client else None
    except Exception:
        return None


def _role_names(db: Session, user: models.User) -> list[str]:
    role_ids = [r.role_id for r in user.roles]
    if not role_ids:
        return []
    return [r.name for r in db.query(models.Role).filter(models.Role.id.in_(role_ids)).all()]


def _mfa_required_for(role_names: list[str]) -> bool:
    return bool(set(role_names) & MFA_ROLES)


def _mfa_token_for(user: models.User, role_names: list[str]) -> str:
    """Short-lived (5 min) token authorising exactly one MFA completion."""
    from ..auth import SECRET_KEY, ALGORITHM
    now = datetime.now(timezone.utc)
    payload = {"sub": user.id, "email": user.email, "tenant_id": user.tenant_id,
               "roles": role_names, "purpose": "mfa", "type": "mfa",
               "exp": now + timedelta(minutes=5), "iat": now}
    return pyjwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def _decode_mfa_token(token: str) -> dict:
    from ..auth import SECRET_KEY, ALGORITHM
    try:
        payload = pyjwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except pyjwt.ExpiredSignatureError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "MFA session expired — sign in again") from exc
    except pyjwt.InvalidTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid MFA session") from exc
    if payload.get("purpose") != "mfa":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid MFA session")
    return payload


def _issue_tokens(db: Session, user: models.User, role_names: list[str],
                  request: Request | None) -> schemas.TokenResponse:
    student_row = None
    if "student" in role_names:
        student_row = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.user_id == user.id).first()
    access = create_access_token({"sub": user.id, "email": user.email, "tenant_id": user.tenant_id,
                                  "roles": role_names,
                                  "student_id": student_row.id if student_row else None})
    raw_refresh, _row = create_refresh_token(db, user.id, user.tenant_id)
    write_audit(db, tenant_id=user.tenant_id, action="auth.login_success",
                resource_type="user", resource_id=user.id, actor=user,
                details="Login succeeded", ip_address=_client_ip(request))
    db.commit()
    return schemas.TokenResponse(
        access_token=access, tenant_id=user.tenant_id, roles=role_names,
        refresh_token=raw_refresh,
        mfa_setup_required=_mfa_required_for(role_names) and not user.mfa_enabled)


def _record_mfa_failure(db: Session, user: models.User) -> None:
    """Second-factor failures count toward the login lockout (audit M1)."""
    user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
    if user.failed_login_attempts >= MAX_FAILED_LOGINS:
        user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
    db.add(user)
    db.commit()


def _check_second_factor(db: Session, user: models.User, role_names: list[str],
                         totp_code: str | None, recovery_code: str | None) -> bool:
    """True when the presented second factor is valid. Consumes a
    recovery code on use. Raises 401 on a bad factor."""
    if not user.mfa_enabled:
        return True
    if totp_code:
        try:
            secret = decrypt_secret(user.mfa_secret_enc or "")
        except ValueError as exc:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                                "MFA is misconfigured for this account — contact an administrator") from exc
        if verify_totp(secret, totp_code):
            return True
        _record_mfa_failure(db, user)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid two-factor code")
    if recovery_code:
        stored = json.loads(user.mfa_recovery_hashes or "[]")
        if recovery_code_matches(recovery_code, stored):
            remaining = [h for h in stored if h != hash_recovery_code(recovery_code)]
            user.mfa_recovery_hashes = json.dumps(remaining)
            db.add(user)
            db.commit()
            write_audit(db, tenant_id=user.tenant_id, action="auth.mfa_recovery_used",
                        resource_type="user", resource_id=user.id, actor=user,
                        details=f"Recovery code used ({len(remaining)} remaining)")
            db.commit()
            return True
        _record_mfa_failure(db, user)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid recovery code")
    return False


@router.post("/register", response_model=schemas.MessageResponse)
@limiter.limit("5/minute")
def register(request: Request, body: schemas.RegisterRequest,
             db: Session = Depends(get_db)):
    """Self-signup: student role only, email must be verified by code
    before the account can log in. Staff roles are never granted here."""
    now = datetime.now(timezone.utc)
    email = body.email.strip().lower()
    _set_tenant_context(db, SIGNUP_TENANT_ID)
    tenant = db.query(models.Tenant).filter(
        models.Tenant.id == SIGNUP_TENANT_ID).first()
    if tenant is None:
        logger.error("Self-signup tenant %s not found", SIGNUP_TENANT_ID)
        raise HTTPException(status_code=500,
                            detail="Registration is not available right now.")

    existing = db.query(models.User).filter(
        models.User.email == email, models.User.deleted_at.is_(None)).first()
    if existing is not None and existing.is_verified:
        # Generic wording only — beyond this, existence is not revealed.
        raise HTTPException(
            status_code=409,
            detail={"code": "account_may_exist",
                    "message": "An account may already exist for this email. "
                               "Try logging in."})

    if existing is not None:
        # Unverified re-registration (audit H7): NEVER overwrite the
        # name/password (account pre-hijacking), and honour the same
        # 60s send cooldown as resend (email-bombing / quota burn).
        last_sent = _aware(existing.verification_last_sent_at)
        if last_sent is not None and (now - last_sent).total_seconds() \
                < VERIFICATION_RESEND_COOLDOWN_SECONDS:
            return schemas.MessageResponse(message=_REGISTER_MESSAGE, email=email)
        user = existing
        action = "auth.register_resent"
    else:
        user = models.User(
            tenant_id=tenant.id, email=email, full_name=body.full_name,
            password_hash=hash_password(body.password),
            is_active=True, is_verified=False)
        db.add(user)
        db.flush()
        role = db.query(models.Role).filter(models.Role.name == "student").first()
        if role is None:
            db.rollback()
            logger.error("Student role missing — cannot complete self-signup")
            raise HTTPException(status_code=500,
                                detail="Registration is not available right now.")
        db.add(models.UserRole(user_id=user.id, role_id=role.id,
                               tenant_id=tenant.id))
        action = "auth.register"

    code = _issue_verification_code(db, user, now)
    write_audit(db, tenant_id=tenant.id, action=action, resource_type="user",
                resource_id=user.id, actor=user,
                details="Self-signup verification code issued",
                ip_address=_client_ip(request))
    try:
        db.commit()
    except IntegrityError:
        # Email exists under another tenant (invisible under RLS context).
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={"code": "account_may_exist",
                    "message": "An account may already exist for this email. "
                               "Try logging in."})
    _send_verification_email(email, code)
    return schemas.MessageResponse(message=_REGISTER_MESSAGE, email=email)


@router.post("/verify-email", response_model=schemas.MessageResponse)
@limiter.limit("10/minute")
def verify_email(request: Request, body: schemas.VerifyEmailRequest,
                 db: Session = Depends(get_db)):
    """Confirm the emailed 6-digit code. Max 5 wrong tries, 15-min expiry."""
    now = datetime.now(timezone.utc)
    email = body.email.strip().lower()
    user = db.query(models.User).filter(
        models.User.email == email, models.User.deleted_at.is_(None)).first()
    invalid = HTTPException(
        status_code=400,
        detail={"code": "invalid_or_expired_code",
                "message": "That code is invalid or expired. "
                           "Request a new code and try again."})
    if user is None:
        raise invalid
    if user.is_verified:
        return schemas.MessageResponse(
            message="Your email is already verified. You can sign in.",
            email=email)
    _set_tenant_context(db, user.tenant_id)
    expires = _aware(user.verification_expires_at)
    if (not user.verification_code_hash or expires is None or expires < now
            or (user.verification_attempts or 0) >= VERIFICATION_MAX_ATTEMPTS):
        raise invalid
    expected = _hash_verification_code(user.id, body.code)
    if not hmac.compare_digest(expected, user.verification_code_hash):
        user.verification_attempts = (user.verification_attempts or 0) + 1
        if user.verification_attempts >= VERIFICATION_MAX_ATTEMPTS:
            # Too many wrong tries — the code is dead; request a new one.
            user.verification_code_hash = None
            user.verification_expires_at = None
        db.add(user)
        db.commit()
        raise invalid
    user.is_verified = True
    user.verification_code_hash = None
    user.verification_expires_at = None
    user.verification_attempts = 0
    db.add(user)
    write_audit(db, tenant_id=user.tenant_id, action="auth.email_verified",
                resource_type="user", resource_id=user.id, actor=user,
                details="Email verified by code",
                ip_address=_client_ip(request))
    db.commit()
    return schemas.MessageResponse(
        message="Email verified. You can now sign in.", email=email)


@router.post("/resend-verification", response_model=schemas.MessageResponse)
@limiter.limit("5/minute")
def resend_verification(request: Request, body: schemas.ResendVerificationRequest,
                        db: Session = Depends(get_db)):
    """Re-issue a verification code. Always the same success-shaped
    response (no account enumeration); 60s cooldown between sends."""
    now = datetime.now(timezone.utc)
    email = body.email.strip().lower()
    user = db.query(models.User).filter(
        models.User.email == email, models.User.deleted_at.is_(None)).first()
    if user is not None and not user.is_verified:
        last_sent = _aware(user.verification_last_sent_at)
        if (last_sent is None or (now - last_sent).total_seconds()
                >= VERIFICATION_RESEND_COOLDOWN_SECONDS):
            _set_tenant_context(db, user.tenant_id)
            code = _issue_verification_code(db, user, now)
            write_audit(db, tenant_id=user.tenant_id,
                        action="auth.verification_resent", resource_type="user",
                        resource_id=user.id, actor=user,
                        details="Verification code re-issued",
                        ip_address=_client_ip(request))
            db.commit()
            _send_verification_email(email, code)
    return schemas.MessageResponse(message=_RESEND_MESSAGE, email=email)


@router.post("/forgot-password", response_model=schemas.MessageResponse)
@limiter.limit("5/minute")
def forgot_password(request: Request, body: schemas.ForgotPasswordRequest,
                    db: Session = Depends(get_db)):
    """Request a password-reset code by email. Always the same
    success-shaped response (no account enumeration): a code is only
    issued when the account exists, is active and verified, the 60s
    cooldown has passed, and the 5-try cap has not been exhausted."""
    now = datetime.now(timezone.utc)
    email = body.email.strip().lower()
    user = db.query(models.User).filter(
        models.User.email == email, models.User.deleted_at.is_(None)).first()
    if user is not None:
        _set_tenant_context(db, user.tenant_id)
        eligible = bool(user.is_active and user.is_verified)
        last_sent = _aware(user.reset_last_sent_at)
        cooldown_ok = (last_sent is None or (now - last_sent).total_seconds()
                       >= RESET_RESEND_COOLDOWN_SECONDS)
        # Attempt cap exhausted within 24h: do not email a code that
        # can never succeed (attempts only reset after 24h, see
        # _issue_reset_code).
        cap_exhausted = (
            (user.reset_attempts or 0) >= RESET_MAX_ATTEMPTS
            and last_sent is not None
            and (now - last_sent).total_seconds() < 24 * 3600)
        issued = False
        code = None
        if eligible and cooldown_ok and not cap_exhausted:
            code = _issue_reset_code(db, user, now)
            issued = True
        write_audit(db, tenant_id=user.tenant_id,
                    action="auth.password_reset_requested",
                    resource_type="user", resource_id=user.id, actor=user,
                    details=("Password reset code issued" if issued
                             else "Password reset requested; no code issued "
                                  "(ineligible, cooldown, or attempt cap)"),
                    ip_address=_client_ip(request))
        db.commit()
        if issued and code is not None:
            _send_reset_email(email, code)
    return schemas.MessageResponse(message=_FORGOT_MESSAGE, email=email)


@router.post("/reset-password", response_model=schemas.MessageResponse)
@limiter.limit("10/minute")
def reset_password(request: Request, body: schemas.ResetPasswordRequest,
                   db: Session = Depends(get_db)):
    """Set a new password with the emailed 6-digit code. Generic errors
    only (unknown / unverified / disabled account, wrong, expired or
    exhausted code all look identical). On success every refresh token
    is revoked and login lockout counters are cleared."""
    now = datetime.now(timezone.utc)
    email = body.email.strip().lower()
    user = db.query(models.User).filter(
        models.User.email == email, models.User.deleted_at.is_(None)).first()
    invalid = HTTPException(
        status_code=400,
        detail={"code": "invalid_or_expired_code",
                "message": "That code is invalid or expired. "
                           "Request a new code and try again."})
    if user is None or not user.is_active or not user.is_verified:
        raise invalid
    _set_tenant_context(db, user.tenant_id)
    expires = _aware(user.reset_expires_at)
    if (not user.reset_code_hash or expires is None or expires < now
            or (user.reset_attempts or 0) >= RESET_MAX_ATTEMPTS):
        raise invalid
    expected = _hash_reset_code(user.id, body.code)
    if not hmac.compare_digest(expected, user.reset_code_hash):
        user.reset_attempts = (user.reset_attempts or 0) + 1
        if user.reset_attempts >= RESET_MAX_ATTEMPTS:
            # Too many wrong tries — the code is dead.
            user.reset_code_hash = None
            user.reset_expires_at = None
        db.add(user)
        write_audit(db, tenant_id=user.tenant_id,
                    action="auth.password_reset_failed",
                    resource_type="user", resource_id=user.id, actor=user,
                    details="Password reset attempted with an invalid code",
                    ip_address=_client_ip(request))
        db.commit()
        raise invalid
    user.password_hash = hash_password(body.new_password)
    user.reset_code_hash = None
    user.reset_expires_at = None
    user.reset_attempts = 0
    user.failed_login_attempts = 0
    user.locked_until = None
    db.add(user)
    revoke_all_refresh_tokens(db, user.id)
    write_audit(db, tenant_id=user.tenant_id,
                action="auth.password_reset_completed",
                resource_type="user", resource_id=user.id, actor=user,
                details="Password reset by email code; all sessions revoked",
                ip_address=_client_ip(request))
    db.commit()
    return schemas.MessageResponse(
        message="Password reset. You can now sign in with your new password.",
        email=email)


@router.post("/login", response_model=schemas.TokenResponse)
@limiter.limit("5/minute")
def login(request: Request, body: schemas.LoginRequest, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    user = db.query(models.User).filter(
        models.User.email == body.email.strip().lower(),
        models.User.deleted_at.is_(None)).first()
    if user is None:
        # Dummy bcrypt verify so timing does not reveal existence (M7).
        verify_password(body.password, _DUMMY_PASSWORD_HASH)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid email or password")
    # RLS: from here on every read/write is tenant-scoped (user_roles,
    # refresh_tokens, audit_logs policies bind under the restricted
    # app role), so set the tenant context before touching them.
    _set_tenant_context(db, user.tenant_id)
    if user.locked_until is not None:
        locked_until = user.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise HTTPException(status_code=423,
                                detail="Account temporarily locked after repeated failed logins. Try again later.")
    if not user.is_active or not verify_password(body.password, user.password_hash):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            db.add(user)
            db.commit()
            write_audit(db, tenant_id=user.tenant_id, action="auth.lockout",
                        resource_type="user", resource_id=user.id, actor=user,
                        details=f"Account locked after {user.failed_login_attempts} failed logins",
                        ip_address=_client_ip(request))
            db.commit()
            raise HTTPException(status_code=423,
                                detail="Account temporarily locked after repeated failed logins. Try again later.")
        db.add(user)
        db.commit()
        write_audit(db, tenant_id=user.tenant_id, action="auth.login_failure",
                    resource_type="user", resource_id=user.id, actor=user,
                    details="Failed login attempt", ip_address=_client_ip(request))
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid email or password")

    if not user.is_verified:
        # Correct password, but the emailed code was never confirmed.
        # Self-signup accounts stay locked out until verification; the
        # frontend offers the resend/code-entry path on this response.
        user.failed_login_attempts = 0
        user.locked_until = None
        db.add(user)
        _set_tenant_context(db, user.tenant_id)
        write_audit(db, tenant_id=user.tenant_id,
                    action="auth.login_blocked_unverified",
                    resource_type="user", resource_id=user.id, actor=user,
                    details="Login blocked: email not verified",
                    ip_address=_client_ip(request))
        db.commit()
        raise HTTPException(
            status_code=403,
            detail={"code": "email_not_verified",
                    "message": "Please verify your email first. Enter the "
                               "6-digit code we sent you, or request a new one."})

    role_names = _role_names(db, user)
    # MFA gate (server-side, not UI-only): correct password + MFA enrolled
    # but no second factor -> challenge, no tokens issued.
    if user.mfa_enabled and _mfa_required_for(role_names):
        if body.totp_code or body.recovery_code:
            _check_second_factor(db, user, role_names, body.totp_code, body.recovery_code)
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "mfa_required", "mfa_token": _mfa_token_for(user, role_names)})

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.add(user)
    return _issue_tokens(db, user, role_names, request)


@router.post("/mfa/verify", response_model=schemas.TokenResponse)
@limiter.limit("10/minute")
def mfa_verify(request: Request, body: schemas.MfaVerifyRequest, db: Session = Depends(get_db)):
    """Complete a login challenged for MFA (see /login mfa_required)."""
    payload = _decode_mfa_token(body.mfa_token)
    user = db.query(models.User).filter(models.User.id == payload["sub"]).first()
    if user is None or user.tenant_id != payload["tenant_id"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid MFA session")
    _set_tenant_context(db, user.tenant_id)
    role_names = _role_names(db, user)
    if not user.mfa_enabled:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "MFA is not enabled for this account")
    _check_second_factor(db, user, role_names, body.totp_code, body.recovery_code)
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    return _issue_tokens(db, user, role_names, request)


@router.post("/refresh", response_model=schemas.TokenResponse)
@limiter.limit("30/minute")
def refresh(request: Request, body: schemas.RefreshRequest, db: Session = Depends(get_db)):
    row, status_ = verify_refresh_token(db, body.refresh_token)
    if status_ == "reuse" and row is not None:
        # Token-theft signal: the presented token was already rotated.
        _set_tenant_context(db, row.tenant_id)
        revoke_refresh_token_family(db, row.family_id)
        write_audit(db, tenant_id=row.tenant_id, action="auth.refresh_reuse",
                    resource_type="user", resource_id=row.user_id,
                    details=f"Rotated refresh token re-presented; family {row.family_id} revoked",
                    ip_address=_client_ip(request))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token revoked")
    if status_ != "ok" or row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")
    _set_tenant_context(db, row.tenant_id)
    user = db.query(models.User).filter(models.User.id == row.user_id).first()
    if (user is None or not user.is_active or not user.is_verified
            or user.deleted_at is not None or user.tenant_id != row.tenant_id):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")
    role_names = _role_names(db, user)
    raw, _replacement = rotate_refresh_token(db, row)
    row.last_used_at = datetime.now(timezone.utc)
    student_row = None
    if "student" in role_names:
        student_row = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.user_id == user.id).first()
    access = create_access_token({"sub": user.id, "email": user.email, "tenant_id": user.tenant_id,
                                  "roles": role_names,
                                  "student_id": student_row.id if student_row else None})
    db.commit()
    return schemas.TokenResponse(access_token=access, tenant_id=user.tenant_id,
                                 roles=role_names, refresh_token=raw,
                                 mfa_setup_required=_mfa_required_for(role_names) and not user.mfa_enabled)


@router.post("/logout")
@limiter.limit("30/minute")
def logout(request: Request, body: schemas.LogoutRequest | None = None,
           db: Session = Depends(get_db)):
    """Revoke the presented refresh token; with no token, revoke ALL of
    the caller's refresh tokens (logout everywhere). No access token is
    required: a client whose access token already expired must still be
    able to log out with its refresh token."""
    from ..rls import user_from_bearer
    if body is not None and body.refresh_token:
        row, status_ = verify_refresh_token(db, body.refresh_token)
        if row is not None and status_ in ("ok", "revoked"):
            _set_tenant_context(db, row.tenant_id)
            row.revoked_at = datetime.now(timezone.utc)
            db.add(row)
            db.commit()
    else:
        caller = user_from_bearer(request)
        if caller is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
        _set_tenant_context(db, caller.tenant_id)
        revoke_all_refresh_tokens(db, caller.id)
        db.commit()
    return {"detail": "Logged out"}


@router.post("/change-password")
@limiter.limit("10/minute")
def change_password(request: Request, body: schemas.ChangePasswordRequest,
                    db: Session = Depends(get_db),
                    user: CurrentUser = Depends(get_current_user)):
    """Change password (strong-policy enforced by the schema) and revoke
    ALL refresh tokens, so every other session is signed out."""
    row = db.query(models.User).filter(models.User.id == user.id).first()
    if row is None or not verify_password(body.current_password, row.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Current password is incorrect")
    row.password_hash = hash_password(body.new_password)
    db.add(row)
    revoke_all_refresh_tokens(db, row.id)
    write_audit(db, tenant_id=row.tenant_id, action="auth.password_changed",
                resource_type="user", resource_id=row.id, actor=row,
                details="Password changed; all sessions revoked",
                ip_address=_client_ip(request))
    db.commit()
    return {"detail": "Password changed; all other sessions have been signed out"}


# ------------------------------------------------------------------ MFA setup
@router.post("/mfa/setup", response_model=schemas.MfaSetupResponse)
@limiter.limit("10/minute")
def mfa_setup(request: Request, body: schemas.MfaSetupRequest,
              db: Session = Depends(get_db),
              user: CurrentUser = Depends(get_current_user)):
    """Start MFA enrolment: generates a TOTP secret (returned ONCE with
    its otpauth:// URL for the authenticator app) and 8 one-time
    recovery codes (also once). MFA is NOT active until /mfa/verify-setup
    succeeds with a valid code from the authenticator."""
    row = db.query(models.User).filter(models.User.id == user.id).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    # Audit H5: a stolen access token alone must not replace the second
    # factor. Password always; current TOTP too when MFA is enabled.
    if not verify_password(body.password, row.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Password is incorrect")
    if row.mfa_enabled:
        try:
            current_secret = decrypt_secret(row.mfa_secret_enc)
        except Exception as exc:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                                "MFA is misconfigured for this account") from exc
        if not body.totp_code or not verify_totp(current_secret, body.totp_code):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Current two-factor code required to replace MFA")
    secret = new_totp_secret()
    codes = generate_recovery_codes()
    row.mfa_secret_enc = encrypt_secret(secret)
    row.mfa_recovery_hashes = json.dumps([hash_recovery_code(c) for c in codes])
    db.add(row)
    write_audit(db, tenant_id=row.tenant_id, action="auth.mfa_setup_started",
                resource_type="user", resource_id=row.id, actor=row,
                details="MFA setup/rotation started (password verified)",
                ip_address=_client_ip(request))
    db.commit()
    return schemas.MfaSetupResponse(
        otpauth_url=provisioning_uri(secret, user.email),
        secret=secret, recovery_codes=codes)


@router.post("/mfa/verify-setup")
@limiter.limit("10/minute")
def mfa_verify_setup(request: Request, body: schemas.MfaVerifySetupRequest,
                     db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    row = db.query(models.User).filter(models.User.id == user.id).first()
    if row is None or not row.mfa_secret_enc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "MFA setup has not been started")
    try:
        secret = decrypt_secret(row.mfa_secret_enc)
    except ValueError as exc:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                            "MFA is misconfigured for this account — contact an administrator") from exc
    if not verify_totp(secret, body.totp_code):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid two-factor code")
    row.mfa_enabled = True
    db.add(row)
    write_audit(db, tenant_id=row.tenant_id, action="auth.mfa_enabled",
                resource_type="user", resource_id=row.id, actor=row,
                details="TOTP MFA enabled", ip_address=_client_ip(request))
    db.commit()
    return {"detail": "MFA enabled"}


@router.post("/mfa/disable")
@limiter.limit("10/minute")
def mfa_disable(request: Request, body: schemas.MfaDisableRequest,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user)):
    row = db.query(models.User).filter(models.User.id == user.id).first()
    if row is None or not verify_password(body.password, row.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Password is incorrect")
    if row.mfa_enabled:
        try:
            secret = decrypt_secret(row.mfa_secret_enc or "")
        except ValueError as exc:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                                "MFA is misconfigured for this account — contact an administrator") from exc
        if not verify_totp(secret, body.totp_code):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid two-factor code")
    row.mfa_enabled = False
    row.mfa_secret_enc = None
    row.mfa_recovery_hashes = None
    db.add(row)
    write_audit(db, tenant_id=row.tenant_id, action="auth.mfa_disabled",
                resource_type="user", resource_id=row.id, actor=row,
                details="TOTP MFA disabled", ip_address=_client_ip(request))
    db.commit()
    return {"detail": "MFA disabled"}


def _me_out(db: Session, user: CurrentUser) -> schemas.UserOut:
    row = db.query(models.User).filter(models.User.id == user.id).first()
    profile = load_profiles(db, user.tenant_id, [user.id])[user.id]
    # Intake status (syncs records from a complete profile). Defensive:
    # before migration 0010 runs this must not break /auth/me — the
    # dedicated /intake/me endpoint returns the honest 503 instead.
    try:
        intake = intake_svc.intake_status(db, user)
    except Exception:
        db.rollback()
        intake = None
    return schemas.UserOut(
        id=user.id, email=user.email,
        full_name=row.full_name if row else user.email,
        tenant_id=user.tenant_id, roles=user.roles,
        is_active=bool(row.is_active) if row else True,
        mfa_enabled=bool(row.mfa_enabled) if row else False,
        mfa_setup_required=_mfa_required_for(user.roles)
        and not (row.mfa_enabled if row else False),
        profile=profile, intake=intake)


@router.get("/me", response_model=schemas.UserOut)
def me(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return _me_out(db, user)


@router.patch("/me/profile", response_model=schemas.UserOut)
def update_my_profile(request: Request, body: schemas.UpdateProfileRequest,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(get_current_user)):
    """Build/update your own profile. Students: name, registration
    number, faculty, department, semester. Teachers: the same structure
    fields plus designation. Profile picture as a small data URL.
    There is deliberately no way to edit anyone else's profile here."""
    _set_tenant_context(db, user.tenant_id)
    row = db.query(models.User).filter(models.User.id == user.id).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    profile = (db.query(models.UserProfile)
               .filter(models.UserProfile.user_id == user.id,
                       models.UserProfile.deleted_at.is_(None))
               .first())
    if profile is None:
        profile = models.UserProfile(user_id=user.id, tenant_id=user.tenant_id)
        db.add(profile)

    provided = body.model_fields_set
    changed: list[str] = []

    if "full_name" in provided:
        name = (body.full_name or "").strip()
        if not name:
            raise HTTPException(422, "Name cannot be empty.")
        row.full_name = name
        changed.append("full_name")

    # Faculty/department: validate the effective pair after the patch.
    faculty_id = body.faculty_id if "faculty_id" in provided else profile.faculty_id
    department_id = (body.department_id if "department_id" in provided
                     else profile.department_id)
    department = None
    if department_id:
        department = (db.query(models.Department)
                      .filter(models.Department.id == department_id,
                              models.Department.tenant_id == user.tenant_id,
                              models.Department.deleted_at.is_(None))
                      .first())
        if department is None:
            raise HTTPException(422, "Selected department does not exist.")
        if not faculty_id:
            faculty_id = department.faculty_id
    if faculty_id:
        faculty = (db.query(models.Faculty)
                   .filter(models.Faculty.id == faculty_id,
                           models.Faculty.tenant_id == user.tenant_id,
                           models.Faculty.deleted_at.is_(None))
                   .first())
        if faculty is None:
            raise HTTPException(422, "Selected faculty does not exist.")
        if department is not None and department.faculty_id != faculty_id:
            raise HTTPException(
                422, "Selected department does not belong to the "
                     "selected faculty.")
    if "faculty_id" in provided or "department_id" in provided:
        profile.faculty_id = faculty_id or None
        profile.department_id = department_id or None
        changed.append("faculty/department")

    if "semester" in provided:
        profile.semester = body.semester  # 1-12 enforced by the schema
        changed.append("semester")
    if "designation" in provided:
        profile.designation = (body.designation or "").strip() or None
        changed.append("designation")
    if "registration_number" in provided:
        profile.registration_number = (
            (body.registration_number or "").strip() or None)
        changed.append("registration_number")
    if "avatar_data_url" in provided:
        avatar = (body.avatar_data_url or "").strip()
        profile.avatar_data_url = validate_avatar(avatar) if avatar else None
        changed.append("profile picture")

    db.add(row)
    db.add(profile)
    db.flush()
    # Intake: a complete profile creates/updates the research record
    # (student / supervisor / co-supervisor) in the same transaction.
    # A registration-number clash raises 422 and nothing is saved.
    intake_svc.sync_records(db, user, profile)
    write_audit(db, tenant_id=user.tenant_id, action="user.profile_updated",
                resource_type="user", resource_id=user.id, actor=user,
                details=("Profile updated: " + ", ".join(changed))
                        if changed else "Profile saved (no fields)",
                ip_address=_client_ip(request))
    db.commit()
    return _me_out(db, user)
