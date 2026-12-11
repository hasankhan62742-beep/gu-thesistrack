"""Examiner nomination & assignment. External examiners only ever
see cases explicitly assigned to them (enforced in auth.assert_case_access)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..auth import CurrentUser, require_roles
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/examiners", tags=["examiners"])

@router.post("/nominations", status_code=201)
def nominate(body: schemas.ExaminerNominationCreate, db: Session = Depends(get_db),
             user: CurrentUser = Depends(require_roles("hod", "basr_director", "university_admin"))):
    n = models.ExaminerNomination(tenant_id=user.tenant_id, case_id=body.case_id, examiner_name=body.examiner_name,
                                  examiner_email=body.examiner_email, institution=body.institution,
                                  expertise=body.expertise, nominated_by=user.id)
    db.add(n); db.commit(); db.refresh(n)
    return {"id": n.id, "status": n.status}

@router.get("/nominations")
def list_nominations(case_id: str | None = None, db: Session = Depends(get_db),
                     user: CurrentUser = Depends(require_roles("hod", "basr_director", "university_admin", "coe_staff"))):
    q = db.query(models.ExaminerNomination).filter(models.ExaminerNomination.tenant_id == user.tenant_id)
    if case_id:
        q = q.filter(models.ExaminerNomination.case_id == case_id)
    return [{"id": r.id, "examiner_name": r.examiner_name, "institution": r.institution, "status": r.status} for r in q.all()]
