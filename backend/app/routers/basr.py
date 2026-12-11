"""BASR workspace: meetings, agenda, decisions. Decisions are recorded
by humans only — the system never auto-approves or auto-rejects a case."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..auth import CurrentUser, require_roles
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/basr", tags=["basr"])

@router.get("/queue")
def basr_queue(db: Session = Depends(get_db),
               user: CurrentUser = Depends(require_roles("basr_director", "university_admin", "coordinator"))):
    rows = db.query(models.ResearchCase).filter(models.ResearchCase.tenant_id == user.tenant_id,
                                                models.ResearchCase.current_status.in_(["submitted", "under_review"])).all()
    return [{"case_ref": r.case_ref, "title": r.title, "status": r.current_status} for r in rows]

@router.post("/decisions", status_code=201)
def record_decision(body: schemas.BasrDecisionCreate, db: Session = Depends(get_db),
                    user: CurrentUser = Depends(require_roles("basr_director", "university_admin"))):
    if body.decision_type not in ("approved", "approved_with_conditions", "revision_required", "deferred", "rejected"):
        raise HTTPException(422, "Invalid decision type")
    d = models.BasrDecision(tenant_id=user.tenant_id, agenda_item_id=body.agenda_item_id, case_id=body.case_id,
                            meeting_id=body.meeting_id, decision_type=body.decision_type,
                            decision_date=body.decision_date, approval_ref=body.approval_ref,
                            decision_maker=body.decision_maker, remarks=body.remarks)
    db.add(d)
    db.add(models.AuditLog(tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
                           action="basr.decision", resource_type="research_case", resource_id=body.case_id,
                           details=f"BASR decision {body.decision_type} by {body.decision_maker}"))
    db.commit(); db.refresh(d)
    return {"id": d.id, "decision_type": d.decision_type, "approval_ref": d.approval_ref}

@router.get("/meetings")
def list_meetings(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_roles("basr_director", "university_admin", "coordinator"))):
    rows = db.query(models.BasrMeeting).filter(models.BasrMeeting.tenant_id == user.tenant_id).all()
    return [{"id": r.id, "meeting_ref": r.meeting_ref, "meeting_date": str(r.meeting_date), "status": r.status} for r in rows]
