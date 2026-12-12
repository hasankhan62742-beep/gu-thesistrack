"""BASR workspace: meetings, agenda, decisions. Decisions are recorded
by humans only — the system never auto-approves or auto-rejects a case.

Capabilities (borrow #4): GET /decisions/{id} returns the decision
with its capability response, and GET /decisions/{id}/capabilities
returns the capabilities alone. A decision record itself is immutable
(append-only audit trigger, borrow #3), so the capability set is
view + record-a-further-decision, computed from the case's workflow
state (see app/capabilities.py)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..auth import (
    CurrentUser, assert_case_access, assert_same_tenant, get_current_user,
    has_permission, require_roles,
)
from ..capabilities import compute_basr_decision_capabilities
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/basr", tags=["basr"])


def _assert_decision_read(db: Session, user: CurrentUser, d: models.BasrDecision) -> None:
    """BASR decisions: basr:read holders, or users with access to the
    underlying case (audit H2). Students/examiners of other cases: 403."""
    if has_permission(user, "basr:read"):
        return
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == d.case_id).first()
    if not case:
        raise HTTPException(403, "You do not have access to this decision")
    assert_case_access(user, case, db)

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
    # Referenced rows must exist in the caller's tenant (audit M3), and
    # attribution comes from the token, never caller-supplied text.
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == body.case_id,
        models.ResearchCase.tenant_id == user.tenant_id).first()
    if not case:
        raise HTTPException(422, "case_id does not exist in this tenant")
    agenda = db.query(models.BasrAgendaItem).filter(
        models.BasrAgendaItem.id == body.agenda_item_id,
        models.BasrAgendaItem.tenant_id == user.tenant_id,
        models.BasrAgendaItem.case_id == body.case_id).first()
    if not agenda:
        raise HTTPException(422, "agenda_item_id does not exist for this case in this tenant")
    if body.meeting_id:
        meeting = db.query(models.BasrMeeting).filter(
            models.BasrMeeting.id == body.meeting_id,
            models.BasrMeeting.tenant_id == user.tenant_id).first()
        if not meeting:
            raise HTTPException(422, "meeting_id does not exist in this tenant")
    body.decision_maker = user.email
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

@router.get("/decisions/{decision_id}")
def get_decision(decision_id: str, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    d = db.query(models.BasrDecision).filter(models.BasrDecision.id == decision_id).first()
    if not d:
        raise HTTPException(404, "Decision not found")
    assert_same_tenant(user, d.tenant_id)
    _assert_decision_read(db, user, d)
    caps = compute_basr_decision_capabilities(db, user, d)
    return {"id": d.id, "case_id": d.case_id, "meeting_id": d.meeting_id,
            "agenda_item_id": d.agenda_item_id, "decision_type": d.decision_type,
            "decision_date": str(d.decision_date), "approval_ref": d.approval_ref,
            "decision_maker": d.decision_maker, "remarks": d.remarks,
            "capabilities": caps}


@router.get("/decisions/{decision_id}/capabilities",
            response_model=schemas.BasrDecisionCapabilitiesOut)
def get_decision_capabilities(decision_id: str, db: Session = Depends(get_db),
                              user: CurrentUser = Depends(get_current_user)):
    d = db.query(models.BasrDecision).filter(models.BasrDecision.id == decision_id).first()
    if not d:
        raise HTTPException(404, "Decision not found")
    assert_same_tenant(user, d.tenant_id)
    _assert_decision_read(db, user, d)
    return compute_basr_decision_capabilities(db, user, d)


@router.get("/meetings")
def list_meetings(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_roles("basr_director", "university_admin", "coordinator"))):
    rows = db.query(models.BasrMeeting).filter(models.BasrMeeting.tenant_id == user.tenant_id).all()
    return [{"id": r.id, "meeting_ref": r.meeting_ref, "meeting_date": str(r.meeting_date), "status": r.status} for r in rows]
