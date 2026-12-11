"""Analytics: aggregates computed ONLY from the tenant's own stored
records. Empty databases return meaningful empty states, never
fabricated numbers."""
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..auth import CurrentUser, require_roles
from ..database import get_db
from .. import models

router = APIRouter(prefix="/analytics", tags=["analytics"])

@router.get("/overview")
def overview(db: Session = Depends(get_db),
             user: CurrentUser = Depends(require_roles("university_admin", "basr_director", "oric_admin", "dean", "hod", "super_admin"))):
    total = db.query(func.count(models.ResearchCase.id)).filter(models.ResearchCase.tenant_id == user.tenant_id).scalar() or 0
    by_status = dict(db.query(models.ResearchCase.current_status, func.count(models.ResearchCase.id))
                     .filter(models.ResearchCase.tenant_id == user.tenant_id)
                     .group_by(models.ResearchCase.current_status).all())
    students = db.query(func.count(models.ResearchStudent.id)).filter(models.ResearchStudent.tenant_id == user.tenant_id).scalar() or 0
    return {"tenant_id": user.tenant_id, "total_cases": total, "total_scholars": students,
            "cases_by_status": by_status,
            "note": "Computed from stored records only. With no records, all counts are 0."}
