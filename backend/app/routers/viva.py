"""Viva scheduling, results and corrections."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..auth import CurrentUser, require_roles
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/viva", tags=["viva"])

@router.post("/schedules", status_code=201)
def schedule_viva(body: schemas.VivaScheduleCreate, db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_roles("coordinator", "basr_director", "coe_staff", "university_admin"))):
    v = models.VivaSchedule(tenant_id=user.tenant_id, case_id=body.case_id, scheduled_at=body.scheduled_at,
                            venue=body.venue, mode=body.mode)
    db.add(v); db.commit(); db.refresh(v)
    return {"id": v.id, "status": v.status, "scheduled_at": v.scheduled_at.isoformat()}

@router.get("/schedules")
def list_vivas(db: Session = Depends(get_db),
               user: CurrentUser = Depends(require_roles("coordinator", "basr_director", "coe_staff", "university_admin", "hod"))):
    rows = db.query(models.VivaSchedule).filter(models.VivaSchedule.tenant_id == user.tenant_id).all()
    return [{"id": r.id, "case_id": r.case_id, "scheduled_at": r.scheduled_at.isoformat(), "venue": r.venue, "status": r.status} for r in rows]
