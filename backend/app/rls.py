"""Per-request Postgres Row-Level Security (RLS) session context (Layer 2).

Mechanism: for every authenticated request the app sets three
transaction-local settings on the connection the request's session
uses — ``app.tenant_id``, ``app.user_id`` and ``app.user_role`` — via
``SELECT set_config(..., true)`` (equivalent to SET LOCAL). The policies
in ``db/migrations/0003_rls.sql`` read those settings with
``current_setting('app.tenant_id', true)``.

The settings are applied with a SQLAlchemy ``after_begin`` listener,
so they are (re-)applied every time a transaction begins on the
session — including after a mid-request ``db.commit()`` (which ends
the transaction and would otherwise drop the SET LOCAL values). The
values are transaction-local, so they can never leak to another
request through the connection pool.

Only PostgreSQL: on SQLite (local dev / tests) this is a no-op.
``get_db`` resolves the user from the request's Bearer token without
touching the database; an absent/invalid token means no context is
set and RLS then fails closed (no rows) for tenant tables.
"""
from __future__ import annotations

from sqlalchemy import event, text
from sqlalchemy.orm import Session

from .auth import CurrentUser, decode_token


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


def install_rls_context(session: Session, user: CurrentUser | None) -> None:
    """Attach the after_begin listener that sets RLS context (Postgres only)."""
    if user is None:
        return
    try:
        if session.bind.dialect.name != "postgresql":
            return
    except Exception:
        return

    tenant_id, user_id, role = user.tenant_id, user.id, _primary_role_for_rls(user.roles)

    def _on_begin(sess, transaction, connection):
        connection.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant_id})
        connection.execute(
            text("SELECT set_config('app.user_id', :u, true)"), {"u": user_id})
        connection.execute(
            text("SELECT set_config('app.user_role', :r, true)"), {"r": role})

    event.listen(session, "after_begin", _on_begin)
