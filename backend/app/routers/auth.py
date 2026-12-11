"""Auth endpoints (Layer 1 + 2 + 3).

POST /api/v1/auth/login — JWT login. Registration is admin-only
(see admin router); passwords are bcrypt-hashed, never stored plaintext.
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

import json
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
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

router = APIRouter(prefix="/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address, default_limits=[])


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
               "roles": role_names, "purpose": "mfa",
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
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid recovery code")
    return False


@router.post("/login", response_model=schemas.TokenResponse)
@limiter.limit("5/minute")
def login(request: Request, body: schemas.LoginRequest, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    user = db.query(models.User).filter(
        models.User.email == body.email, models.User.deleted_at.is_(None)).first()
    if user is None:
        # Generic error: never reveal whether the email exists.
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid email or password")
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
        revoke_refresh_token_family(db, row.family_id)
        write_audit(db, tenant_id=row.tenant_id, action="auth.refresh_reuse",
                    resource_type="user", resource_id=row.user_id,
                    details=f"Rotated refresh token re-presented; family {row.family_id} revoked",
                    ip_address=_client_ip(request))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token revoked")
    if status_ != "ok" or row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")
    user = db.query(models.User).filter(models.User.id == row.user_id).first()
    if user is None or not user.is_active:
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
            row.revoked_at = datetime.now(timezone.utc)
            db.add(row)
            db.commit()
    else:
        caller = user_from_bearer(request)
        if caller is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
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
def mfa_setup(request: Request, db: Session = Depends(get_db),
              user: CurrentUser = Depends(get_current_user)):
    """Start MFA enrolment: generates a TOTP secret (returned ONCE with
    its otpauth:// URL for the authenticator app) and 8 one-time
    recovery codes (also once). MFA is NOT active until /mfa/verify-setup
    succeeds with a valid code from the authenticator."""
    row = db.query(models.User).filter(models.User.id == user.id).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    secret = new_totp_secret()
    codes = generate_recovery_codes()
    row.mfa_secret_enc = encrypt_secret(secret)
    row.mfa_recovery_hashes = json.dumps([hash_recovery_code(c) for c in codes])
    db.add(row)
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


@router.get("/me", response_model=schemas.UserOut)
def me(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    row = db.query(models.User).filter(models.User.id == user.id).first()
    return schemas.UserOut(id=user.id, email=user.email, full_name=user.email,
                           tenant_id=user.tenant_id, roles=user.roles,
                           mfa_enabled=bool(row.mfa_enabled) if row else False,
                           mfa_setup_required=_mfa_required_for(user.roles)
                           and not (row.mfa_enabled if row else False))
