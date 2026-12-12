"""Authentication (JWT + bcrypt) and RBAC / tenant isolation.

Passwords are NEVER stored in plaintext: passlib bcrypt hashing only.
Roles/permissions are enforced here, on the server — frontend role
checks are cosmetic only and must never be trusted.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Iterable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from pydantic import BaseModel

_DEV_SECRET = "dev-only-change-me-in-production"
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", _DEV_SECRET)
if os.environ.get("ENVIRONMENT", "development").lower() == "production":
    # Fail closed (audit C2): a missing/default/short JWT secret in
    # production would let anyone with repo access forge admin tokens.
    if SECRET_KEY == _DEV_SECRET or len(SECRET_KEY) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY must be set to a random value of at least "
            "32 characters in production")
ALGORITHM = "HS256"
# Short-lived access tokens (Layer 2): 15 minutes by default, env-overridable.
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.environ.get("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
# Login lockout (Layer 1): 5 consecutive failures -> 15-minute lock.
MAX_FAILED_LOGINS = int(os.environ.get("MAX_FAILED_LOGINS", "5"))
LOCKOUT_MINUTES = int(os.environ.get("LOCKOUT_MINUTES", "15"))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
_bearer = HTTPBearer(auto_error=False)

# ---------------------------------------------------------------- roles
# Permission strings are "<resource>:<action>". A role maps to a set.
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "super_admin": {"*"},
    "university_admin": {
        "tenant:read", "tenant:update", "users:manage", "roles:manage",
        "faculties:manage", "departments:manage", "programs:manage",
        "workflows:configure", "policies:manage", "cases:read", "cases:manage",
        "analytics:read", "audit:read", "notifications:manage",
        "integrations:manage", "documents:read",
    },
    "basr_director": {
        "basr:read", "basr:decide", "basr:meetings", "cases:read",
        "analytics:read", "documents:read",
    },
    "oric_admin": {"cases:read", "analytics:read", "documents:read", "progress:read"},
    "dean": {"cases:read", "analytics:read", "departments:read"},
    "hod": {
        "cases:read", "cases:review", "cases:forward", "supervisors:read",
        "analytics:read", "documents:read",
    },
    "coordinator": {
        "cases:read", "cases:manage", "documents:read", "progress:manage",
        "notifications:manage",
    },
    "supervisor": {
        "cases:read_assigned", "cases:review", "documents:read_assigned",
        "meetings:record", "progress:review", "compliance:read",
    },
    "co_supervisor": {
        "cases:read_assigned", "cases:review", "documents:read_assigned",
    },
    "external_examiner": {
        "cases:read_assigned", "documents:read_assigned", "evaluation:submit",
        "viva:read_assigned",
    },
    "student": {
        "cases:read_own", "cases:submit_own", "documents:upload_own",
        "documents:read_own", "notifications:read_own", "tickets:create",
        "progress:read_own",
    },
    "coe_staff": {
        "cases:read_exam_stage", "examiners:read", "viva:manage",
        "degree:manage", "documents:read",
    },
}
ALL_ROLES = sorted(ROLE_PERMISSIONS)


class CurrentUser(BaseModel):
    id: str
    email: str
    tenant_id: str
    roles: list[str]
    student_id: str | None = None  # research_students.id when role == student


def hash_password(plain: str) -> str:
    if len(plain.encode()) > 72:
        raise ValueError("Password must be at most 72 bytes (bcrypt limit).")
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(plain, hashed)
    except Exception:
        return False


def create_access_token(data: dict, expires_minutes: int = ACCESS_TOKEN_EXPIRE_MINUTES) -> str:
    payload = dict(data)
    payload.setdefault("type", "access")
    payload["exp"] = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload["iat"] = datetime.now(timezone.utc)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid token") from exc


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    if creds is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Not authenticated")
    payload = decode_token(creds.credentials)
    # Audit C1: MFA challenge tokens carry purpose/type "mfa" and must
    # never work as access tokens. Tokens minted before the type claim
    # existed (no type, no purpose) are accepted until they expire
    # (15 min) so a deploy does not log everyone out.
    if payload.get("purpose") == "mfa" or payload.get("type") not in (None, "access"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid token type")
    try:
        return CurrentUser(
            id=str(payload["sub"]), email=payload["email"],
            tenant_id=str(payload["tenant_id"]),
            roles=list(payload.get("roles", [])),
            student_id=payload.get("student_id"),
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Malformed token") from exc


def has_permission(user: CurrentUser, permission: str) -> bool:
    for role in user.roles:
        perms = ROLE_PERMISSIONS.get(role, set())
        if "*" in perms or permission in perms:
            return True
    return False


def require_permission(permission: str):
    def _check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not has_permission(user, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Missing permission: {permission}")
        return user
    return _check


def require_roles(*roles: str):
    def _check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not any(r in user.roles for r in roles):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Requires one of roles: {', '.join(roles)}")
        return user
    return _check


def assert_same_tenant(user: CurrentUser, resource_tenant_id: str) -> None:
    """Tenant isolation: a user may never touch another tenant's records."""
    if user.tenant_id != str(resource_tenant_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Cross-tenant access denied")


def assert_case_access(user: CurrentUser, case: "object", db=None) -> None:
    """Row-level case access — DEFAULT DENY (audit H1).

    Allowed only when one of these holds:
    - staff role with ``cases:read`` (or CoE ``cases:read_exam_stage``)
      inside the same tenant;
    - the owning student;
    - the assigned supervisor / co-supervisor (resolved via DB);
    - an examiner explicitly assigned to the case.
    Everyone else — including users with no roles, unassigned
    supervisors/co-supervisors/examiners, and other students — is 403.
    """
    assert_same_tenant(user, getattr(case, "tenant_id"))
    if has_permission(user, "cases:read") or has_permission(user, "cases:read_exam_stage"):
        return
    if "student" in user.roles:
        sid = user.student_id or (resolve_student_id(db, user) if db is not None else None)
        if sid and getattr(case, "student_id", None) == sid:
            return
    if db is not None and "supervisor" in user.roles:
        sup_id = resolve_supervisor_id(db, user)
        if sup_id and getattr(case, "supervisor_id", None) == sup_id:
            return
    if db is not None and "co_supervisor" in user.roles:
        try:
            from . import models
            row = db.query(models.CoSupervisor).filter(
                models.CoSupervisor.user_id == user.id,
                models.CoSupervisor.tenant_id == user.tenant_id).first()
            if row and getattr(case, "co_supervisor_id", None) == row.id:
                return
        except Exception:
            pass
    if "external_examiner" in user.roles:
        assigned = getattr(case, "examiner_ids", None) or []
        if user.id in assigned:
            return
        if db is not None:
            try:
                from . import models
                row = db.query(models.ExaminerAssignment).filter(
                    models.ExaminerAssignment.case_id == getattr(case, "id", None),
                    models.ExaminerAssignment.examiner_user_id == user.id,
                    models.ExaminerAssignment.status == "assigned").first()
                if row:
                    return
            except Exception:
                pass
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                        detail="You do not have access to this case")

def permissions_for_roles(roles: Iterable[str]) -> set[str]:
    out: set[str] = set()
    for role in roles:
        out |= ROLE_PERMISSIONS.get(role, set())
    return out


def resolve_student_id(db, user: CurrentUser) -> str | None:
    """research_students.id for a student user (looked up by users.id).

    The JWT does not always carry student_id (older tokens), so routers
    resolve it from the database instead of trusting the client.
    Returns the token's student_id when present, else the DB lookup.
    """
    if user.student_id:
        return user.student_id
    try:
        from . import models  # local import: avoids a models <-> auth cycle
        row = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.user_id == user.id,
            models.ResearchStudent.tenant_id == user.tenant_id,
        ).first()
        return row.id if row else None
    except Exception:
        return None


def resolve_supervisor_id(db, user: CurrentUser) -> str | None:
    """supervisors.id for a supervisor user (looked up by users.id)."""
    try:
        from . import models  # local import: avoids a models <-> auth cycle
        row = db.query(models.Supervisor).filter(
            models.Supervisor.user_id == user.id,
            models.Supervisor.tenant_id == user.tenant_id,
        ).first()
        return row.id if row else None
    except Exception:
        return None


# ---------------------------------------------------------------- refresh tokens
# Opaque refresh tokens (Layer 2): the raw token is shown to the client
# exactly once; only its SHA-256 hash is stored. Single-use + rotation:
# every successful refresh revokes the presented token and issues a new
# one in the same family. Presenting an already-rotated token is treated
# as token theft: the whole family is revoked (see verify_refresh_token).
def _hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_refresh_token(db, user_id: str, tenant_id: str) -> tuple[str, "object"]:
    """Create a refresh token row; returns (raw_token, row). Caller commits."""
    from . import models  # local import: avoids a models <-> auth cycle
    raw = secrets.token_urlsafe(48)
    row = models.RefreshToken(
        user_id=user_id, tenant_id=tenant_id, family_id=str(uuid.uuid4()),
        token_hash=_hash_refresh_token(raw),
        expires_at=datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(row)
    db.flush()
    return raw, row


def rotate_refresh_token(db, row) -> tuple[str, "object"]:
    """Revoke ``row`` and issue its replacement in the same family."""
    from . import models  # local import: avoids a models <-> auth cycle
    raw = secrets.token_urlsafe(48)
    replacement = models.RefreshToken(
        user_id=row.user_id, tenant_id=row.tenant_id, family_id=row.family_id,
        token_hash=_hash_refresh_token(raw),
        expires_at=datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(replacement)
    db.flush()
    row.revoked_at = datetime.now(timezone.utc)
    row.replaced_by_id = replacement.id
    return raw, replacement


def verify_refresh_token(db, raw: str):
    """Look up a presented refresh token.

    Returns (row, status) where status is one of:
      "ok"            — usable; caller should rotate it immediately.
      "expired"       — past expires_at (or not found: same answer, so a
                        stolen-token probe learns nothing).
      "revoked"       — already used / logged out (no rotation recorded).
      "reuse"         — already rotated: the token was presented AFTER its
                        replacement was issued, i.e. likely theft. The
                        caller MUST revoke the whole family + audit it.
    """
    from . import models  # local import: avoids a models <-> auth cycle
    row = db.query(models.RefreshToken).filter(
        models.RefreshToken.token_hash == _hash_refresh_token(raw)).first()
    now = datetime.now(timezone.utc)
    if row is None:
        return None, "expired"
    if row.expires_at.tzinfo is None:
        row.expires_at = row.expires_at.replace(tzinfo=timezone.utc)
    if row.expires_at <= now:
        return row, "expired"
    if row.revoked_at is not None:
        return row, ("reuse" if row.replaced_by_id else "revoked")
    return row, "ok"


def revoke_refresh_token_family(db, family_id: str) -> None:
    """Revoke every token in a family (theft response / password change)."""
    from . import models  # local import: avoids a models <-> auth cycle
    now = datetime.now(timezone.utc)
    db.query(models.RefreshToken).filter(
        models.RefreshToken.family_id == family_id,
        models.RefreshToken.revoked_at.is_(None),
    ).update({"revoked_at": now}, synchronize_session=False)


def revoke_all_refresh_tokens(db, user_id: str) -> None:
    """Revoke every refresh token for a user (password change / logout-all)."""
    from . import models  # local import: avoids a models <-> auth cycle
    now = datetime.now(timezone.utc)
    db.query(models.RefreshToken).filter(
        models.RefreshToken.user_id == user_id,
        models.RefreshToken.revoked_at.is_(None),
    ).update({"revoked_at": now}, synchronize_session=False)
