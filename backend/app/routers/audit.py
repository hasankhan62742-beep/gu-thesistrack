"""Audit logs — read-only, tenant-scoped."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..auth import CurrentUser, require_roles
from ..database import get_db
from .. import models

router = APIRouter(prefix="/audit", tags=["audit"])

@router.get("/logs")
def logs(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
         db: Session = Depends(get_db),
         user: CurrentUser = Depends(require_roles("university_admin", "super_admin", "basr_director"))):
    rows = (db.query(models.AuditLog).filter(models.AuditLog.tenant_id == user.tenant_id)
            .order_by(models.AuditLog.created_at.desc())
            .offset((page - 1) * page_size).limit(page_size).all())
    return [{"id": r.id, "actor_email": r.actor_email, "action": r.action, "resource_type": r.resource_type,
             "resource_id": r.resource_id, "details": r.details, "created_at": r.created_at.isoformat()} for r in rows]
