"""Research integrity: bibliography parsing, DOI extraction,
duplicate / uncited / missing-reference flags. No misconduct finding
is ever made automatically; similarity requires an institutional
provider integration (see docs).

SECURITY FIX (Layer 2): recording a similarity report previously took
raw query params with no role check and persisted nothing (it returned
a fake "recorded" payload). It now takes a validated Pydantic body,
requires a staff role, verifies the case belongs to the caller's
tenant, and actually persists an IntegrityReport row."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..auth import CurrentUser, assert_case_access, get_current_user, require_roles
from ..database import get_db
from .. import models, schemas
from ..services import integrity as integ

router = APIRouter(prefix="/integrity", tags=["integrity"])

@router.post("/analyze")
def analyze(body: schemas.IntegrityRunRequest, user: CurrentUser = Depends(get_current_user)):
    return integ.analyze_integrity(body.body_text, body.reference_text)

@router.post("/similarity-reports", status_code=201)
def record_similarity_report(body: schemas.SimilarityReportCreate,
                             db: Session = Depends(get_db),
                             user: CurrentUser = Depends(require_roles(
                                 "coordinator", "university_admin", "oric_admin", "super_admin"))):
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == body.case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")
    assert_case_access(user, case)
    row = models.IntegrityReport(
        tenant_id=user.tenant_id, case_id=case.id, provider=body.provider,
        similarity_percent=body.similarity_percent, report_date=body.report_date,
        reviewing_officer_id=user.id, review_decision="pending")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "case_id": row.case_id, "provider": row.provider,
            "similarity_percent": float(row.similarity_percent),
            "report_date": str(row.report_date), "status": "recorded",
            "note": "Similarity score recorded from an uploaded provider report; it does not determine plagiarism."}


def _report_out(db, row):
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == row.case_id).first()
    officer = db.query(models.User).filter(
        models.User.id == row.reviewing_officer_id).first()
    return {"id": row.id, "case_id": row.case_id,
            "case_ref": case.case_ref if case else None,
            "provider": row.provider,
            "similarity_percent": float(row.similarity_percent),
            "report_date": str(row.report_date) if row.report_date else None,
            "reviewing_officer": officer.full_name if officer else None,
            "review_decision": row.review_decision,
            "created_at": row.created_at.isoformat() if row.created_at else None}


@router.get("/similarity-reports")
def list_similarity_reports(db: Session = Depends(get_db),
                            user: CurrentUser = Depends(get_current_user)):
    rows = (db.query(models.IntegrityReport)
            .filter(models.IntegrityReport.tenant_id == user.tenant_id)
            .order_by(models.IntegrityReport.created_at.desc()).all())
    out = []
    for row in rows:
        case = db.query(models.ResearchCase).filter(
            models.ResearchCase.id == row.case_id).first()
        if not case:
            continue
        try:
            assert_case_access(user, case, db)
        except HTTPException:
            continue
        out.append(_report_out(db, row))
    return out


@router.patch("/similarity-reports/{report_id}")
def review_similarity_report(report_id: str, body: dict,
                             db: Session = Depends(get_db),
                             user: CurrentUser = Depends(require_roles(
                                 "coordinator", "university_admin",
                                 "oric_admin", "super_admin"))):
    from ..audit import write_audit
    decision = str(body.get("review_decision") or "")
    if decision not in ("pending", "accepted", "revision_required", "rejected"):
        raise HTTPException(422, "Decision must be pending, accepted, "
                                 "revision_required or rejected.")
    row = db.query(models.IntegrityReport).filter(
        models.IntegrityReport.id == report_id).first()
    if not row:
        raise HTTPException(404, "Similarity report not found")
    if row.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    row.review_decision = decision
    row.reviewing_officer_id = user.id
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="integrity.similarity_reviewed",
                resource_type="integrity_report", resource_id=row.id,
                details=f"Similarity report decision '{decision}' by {user.email}")
    db.commit()
    db.refresh(row)
    return _report_out(db, row)
