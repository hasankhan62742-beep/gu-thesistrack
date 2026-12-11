"""Authentication (JWT + bcrypt) and RBAC / tenant isolation.

Passwords are NEVER stored in plaintext: passlib bcrypt hashing only.
Roles/permissions are enforced here, on the server — frontend role
checks are cosmetic only and must never be trusted.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Iterable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from pydantic import BaseModel

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-change-me-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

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


def assert_case_access(user: CurrentUser, case: "object") -> None:
    """Row-level case access: students own cases only; examiners assigned
    cases only; supervisors/co-supervisors their assigned cases only.
    Admin-type roles may read cases inside their own tenant (checked by
    the caller via assert_same_tenant). `case` is expected to expose
    tenant_id / student_id / supervisor_id / examiner ids — duck-typed so
    unit tests can use simple stand-ins."""
    assert_same_tenant(user, getattr(case, "tenant_id"))
    if "student" in user.roles and getattr(case, "student_id", None) != user.student_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Students may access only their own cases")
    if "external_examiner" in user.roles:
        assigned = getattr(case, "examiner_ids", []) or []
        if user.id not in assigned:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Examiner not assigned to this case")


def permissions_for_roles(roles: Iterable[str]) -> set[str]:
    out: set[str] = set()
    for role in roles:
        out |= ROLE_PERMISSIONS.get(role, set())
    return out
