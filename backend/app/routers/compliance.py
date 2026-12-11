"""AI compliance assistant: run the configurable rule engine over a
draft; results are informational and require human verification."""
from fastapi import APIRouter, Depends
from ..auth import CurrentUser, get_current_user
from .. import schemas
from ..services import compliance as comp

router = APIRouter(prefix="/compliance", tags=["compliance"])

@router.get("/rules")
def list_rules(user: CurrentUser = Depends(get_current_user)):
    return [{"rule_id": r.rule_id, "description": r.description, "version": r.version,
             "source_ref": r.source_ref, "is_active": r.is_active, "is_approved": r.is_approved}
            for r in comp.DEFAULT_RULES]

@router.post("/run")
def run_check(body: schemas.ComplianceRunRequest, user: CurrentUser = Depends(get_current_user)):
    return comp.run_compliance_check(body.text, doc_meta=body.doc_meta)
