"""Workflow engine endpoints: stage catalogue, transitions, timeline."""
from fastapi import APIRouter, Depends, HTTPException
from ..auth import CurrentUser, get_current_user
from .. import schemas
from ..services import workflow as wf

router = APIRouter(prefix="/workflows", tags=["workflows"])

@router.get("/default/stages", response_model=list[schemas.StageOut])
def list_stages(user: CurrentUser = Depends(get_current_user)):
    return [schemas.StageOut(order=s.order, name=s.name, sla_days=s.sla_days, owner_role=s.owner_role,
                             escalation_role=s.escalation_role, required_documents=list(s.required_documents))
            for s in wf.DEFAULT_STAGES]

@router.post("/validate-transition")
def validate_transition(body: schemas.WorkflowTransitionRequest, current_stage_order: int,
                        actor_role: str, user: CurrentUser = Depends(get_current_user)):
    # SECURITY FIX (Layer 2): actor_role is caller-supplied, so it must be
    # one of the caller's OWN roles — previously any authenticated user
    # could validate transitions as e.g. basr_director.
    if actor_role not in user.roles:
        raise HTTPException(403, f"You do not hold the role '{actor_role}'")
    ok, reason = wf.validate_transition(current_stage_order, body.target_stage_order, body.action,
                                        actor_role, authorized_override=body.authorized_override)
    if not ok:
        raise HTTPException(422, reason)
    return {"allowed": True, "reason": reason,
            "progress_percent_after": wf.progress_percent(body.target_stage_order)}

@router.get("/cases/{case_ref}/timeline")
def timeline(case_ref: str, current_stage_order: int, user: CurrentUser = Depends(get_current_user)):
    return {"case_ref": case_ref,
            "stages": [{"order": s.order, "name": s.name,
                        "state": "completed" if s.order < current_stage_order else ("active" if s.order == current_stage_order else "upcoming"),
                        "sla_days": s.sla_days, "owner_role": s.owner_role} for s in wf.DEFAULT_STAGES],
            "progress_percent": wf.progress_percent(current_stage_order)}
