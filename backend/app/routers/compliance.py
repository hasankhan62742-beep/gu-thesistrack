"""AI compliance assistant: run the configurable rule engine over a
draft; results are informational and require human verification.

Rule activation is persisted per tenant (system_settings) and only
admins may toggle a rule — the toggle is real and audit-logged, and
the run endpoint honours it.
"""
from dataclasses import replace

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import CurrentUser, assert_case_access, get_current_user, require_roles
from ..database import get_db
from .. import models, schemas
from ..services import compliance as comp

router = APIRouter(prefix="/compliance", tags=["compliance"])


def _rules_for_tenant(db: Session, tenant_id: str):
    settings = {s.key: s.value for s in db.query(models.SystemSetting).filter(
        models.SystemSetting.tenant_id == tenant_id,
        models.SystemSetting.key.like("compliance_rule_%")).all()}
    rules = []
    for rule in comp.DEFAULT_RULES:
        raw = settings.get(f"compliance_rule_{rule.rule_id}_active")
        is_active = rule.is_active if raw is None else raw == "true"
        rules.append(replace(rule, is_active=is_active))
    return rules


@router.get("/rules")
def list_rules(db: Session = Depends(get_db),
               user: CurrentUser = Depends(get_current_user)):
    return [{"rule_id": r.rule_id, "description": r.description,
             "version": r.version, "source_ref": r.source_ref,
             "is_active": r.is_active, "is_approved": r.is_approved}
            for r in _rules_for_tenant(db, user.tenant_id)]


@router.patch("/rules/{rule_id}")
def toggle_rule(rule_id: str, body: schemas.ComplianceRuleToggle,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_roles(
                    "university_admin", "super_admin"))):
    if rule_id not in {r.rule_id for r in comp.DEFAULT_RULES}:
        raise HTTPException(404, "Compliance rule not found")
    key = f"compliance_rule_{rule_id}_active"
    row = db.query(models.SystemSetting).filter(
        models.SystemSetting.tenant_id == user.tenant_id,
        models.SystemSetting.key == key).first()
    if row is None:
        row = models.SystemSetting(tenant_id=user.tenant_id, key=key)
        db.add(row)
    row.value = "true" if body.is_active else "false"
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="compliance.rule_toggled", resource_type="compliance_rule",
                resource_id=rule_id,
                details=f"Rule {rule_id} {'activated' if body.is_active else 'deactivated'} by {user.email}")
    db.commit()
    return {"rule_id": rule_id, "is_active": body.is_active}


@router.post("/run")
def run_check(body: schemas.ComplianceRunRequest,
              db: Session = Depends(get_db),
              user: CurrentUser = Depends(get_current_user)):
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == body.case_id,
        models.ResearchCase.tenant_id == user.tenant_id).first()
    if not case:
        raise HTTPException(422, "case_id does not exist in this tenant")
    assert_case_access(user, case, db)
    return comp.run_compliance_check(
        body.text, rules=_rules_for_tenant(db, user.tenant_id),
        doc_meta=body.doc_meta)


@router.post("/verify")
def human_verify(body: dict, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    """Record a human verification sign-off for a compliance check.
    Audit-logged server-side; informational score acknowledged."""
    case_id = str(body.get("case_id") or "")
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == case_id,
        models.ResearchCase.tenant_id == user.tenant_id).first()
    if not case:
        raise HTTPException(422, "case_id does not exist in this tenant")
    assert_case_access(user, case, db)
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="compliance.human_verified",
                resource_type="research_case", resource_id=case.id,
                details=(f"Human verification sign-off for compliance check on "
                         f"{case.case_ref} by {user.email}; informational score "
                         f"acknowledged, not an official approval."))
    db.commit()
    return {"recorded": True, "case_ref": case.case_ref}
