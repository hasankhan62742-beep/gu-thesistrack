"""Per-request Postgres Row-Level Security (RLS) session context (Layer 2).

Mechanism: for every request the app sets three transaction-local
settings on the connection the request's session uses —
``app.tenant_id``, ``app.user_id`` and ``app.user_role`` — via
``SELECT set_config(..., true)`` (equivalent to SET LOCAL). The policies
in ``db/migrations/0003_rls.sql`` read those settings with
``current_setting('app.tenant_id', true)``.

The settings are applied with a SQLAlchemy ``after_begin`` listener,
so they are (re-)applied every time a transaction begins on the
session — including after a mid-request ``db.commit()`` (which ends
the transaction and would otherwise drop the SET LOCAL values). The
values are transaction-local, so they can never leak to another
request through the connection pool.

Unauthenticated requests get an explicit EMPTY context (''), never an
unset one: an unset custom GUC reads back as NULL on a fresh
connection but as '' through the Supabase pooler, and the bootstrap
policies (migration 0013) treat '' and NULL alike. Setting '' on
every transaction begin also guarantees a pooled connection can never
carry a stale tenant from a previous request.

Unauthenticated endpoints that resolve a tenant mid-request (login,
register, verify-email, forgot/reset password, refresh, logout) call
``set_rls_tenant`` once the tenant is known; the listener then
re-applies that tenant on every subsequent transaction begin, so
writes after a mid-request commit (e.g. the audit row after a failed
login) stay inside the tenant policy.

Only PostgreSQL: on SQLite (local dev / tests) this is a no-op.
``get_db`` resolves the user from the request's Bearer token without
touching the database.
"""
from __future__ import annotations

import logging

from sqlalchemy import event, text
from sqlalchemy.orm import Session

from .auth import CurrentUser, decode_token

logger = logging.getLogger(__name__)

_STATE_KEY = "rls_context"


def _primary_role_for_rls(roles: list[str]) -> str:
    """The single role string RLS policies see.

    Row-scoping policies only special-case single-role ``student`` and
    ``external_examiner`` sessions. A user who also holds a staff role
    is governed by that staff role at the RLS layer; the app-level
    row checks remain authoritative for multi-role users.
    """
    staff = [r for r in roles if r not in ("student", "external_examiner")]
    if staff:
        return staff[0]
    if "student" in roles:
        return "student"
    if "external_examiner" in roles:
        return "external_examiner"
    return roles[0] if roles else ""


def user_from_bearer(request) -> CurrentUser | None:
    """Decode the request's Bearer token into a CurrentUser, or None.

    Never raises: an absent/invalid token simply means 'no RLS context'
    (used by unauthenticated endpoints such as /health and /auth/login).
    """
    try:
        header = request.headers.get("Authorization", "") if request is not None else ""
        if not header.startswith("Bearer "):
            return None
        payload = decode_token(header[len("Bearer "):].strip())
        if payload.get("purpose") == "mfa" or payload.get("type") not in (None, "access"):
            return None  # MFA challenge token: no RLS context (audit C1)
        return CurrentUser(
            id=str(payload["sub"]), email=payload["email"],
            tenant_id=str(payload["tenant_id"]),
            roles=list(payload.get("roles", [])),
            student_id=payload.get("student_id"),
        )
    except Exception:
        return None


def _is_postgres(session: Session) -> bool:
    try:
        return session.bind is not None and session.bind.dialect.name == "postgresql"
    except Exception:
        return False


def _apply(session: Session) -> None:
    state = session.info.get(_STATE_KEY)
    if state is None:
        return
    session.execute(
        text("SELECT set_config('app.tenant_id', :t, true)"),
        {"t": state["tenant_id"]})
    session.execute(
        text("SELECT set_config('app.user_id', :u, true)"),
        {"u": state["user_id"]})
    session.execute(
        text("SELECT set_config('app.user_role', :r, true)"),
        {"r": state["role"]})


def install_rls_context(session: Session, user: CurrentUser | None) -> None:
    """Attach the after_begin listener that sets RLS context (Postgres only).

    Authenticated: the token's tenant/user/role. Unauthenticated: an
    explicit empty context, so bootstrap policies see '' (never a
    stale pooled value) and tenant policies fail closed."""
    if not _is_postgres(session):
        return
    if user is None:
        state = {"tenant_id": "", "user_id": "", "role": ""}
    else:
        state = {"tenant_id": user.tenant_id, "user_id": user.id,
                 "role": _primary_role_for_rls(user.roles)}
    session.info[_STATE_KEY] = state

    def _on_begin(sess, transaction, connection):
        current = sess.info.get(_STATE_KEY)
        if current is None:
            return
        connection.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"),
            {"t": current["tenant_id"]})
        connection.execute(
            text("SELECT set_config('app.user_id', :u, true)"),
            {"u": current["user_id"]})
        connection.execute(
            text("SELECT set_config('app.user_role', :r, true)"),
            {"r": current["role"]})

    event.listen(session, "after_begin", _on_begin)


def set_rls_tenant(session: Session, tenant_id: str) -> None:
    """Record the resolved tenant for this request and apply it now.

    The after_begin listener re-applies it after every commit, so
    tenant-scoped writes later in the request (audit rows, refresh
    tokens) pass the FORCED-RLS policies under the restricted app
    role. No-op on SQLite."""
    if not _is_postgres(session):
        return
    state = session.info.get(_STATE_KEY)
    if state is None:
        # get_db normally installs the listener; if a caller built the
        # session by hand, install the empty-context listener first.
        install_rls_context(session, None)
        state = session.info[_STATE_KEY]
    state["tenant_id"] = tenant_id
    try:
        _apply(session)
    except Exception:
        logger.exception("Failed to set RLS tenant context")
