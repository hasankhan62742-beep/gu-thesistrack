"""Audit-log writer (Layer 2).

Every security-relevant event goes through :func:`write_audit` so the
audit trail is uniform: login success/failure, lockout, role grants,
BASR decisions (already written in the BASR router — kept there),
document upload/download, password changes, MFA changes and refresh
token reuse. The caller owns the commit; this helper only adds the row.

Note: ``audit_logs.tenant_id`` is NOT NULL, so an event with no known
tenant (e.g. a login attempt for an email that does not exist) cannot
be written to this table and is intentionally skipped — the IP rate
limiter is the control for those attempts. Never invent a tenant id
for an audit row.
"""
from __future__ import annotations

from . import models


def write_audit(db, *, tenant_id: str, action: str, resource_type: str,
                resource_id: str | None = None, actor=None,
                actor_email: str | None = None, details: str | None = None,
                ip_address: str | None = None) -> models.AuditLog:
    row = models.AuditLog(
        tenant_id=tenant_id,
        actor_id=getattr(actor, "id", None),
        actor_email=actor_email or getattr(actor, "email", None),
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
    )
    db.add(row)
    return row
