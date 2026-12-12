"""Progress reports: list (tenant-scoped, role-scoped), create, get, update.

Students see/submit only their own cases' reports. Supervisors review
reports for cases they supervise (supervisor_feedback + status).
Coordinators / university admins manage reports across their tenant.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import (
    CurrentUser, get_current_user, has_permission, resolve_student_id,
    resolve_supervisor_id,
)
from ..database import get_db

router = APIRouter(prefix="/progress-reports", tags=["progress-reports"])


def _visible_case_ids(db: Session, user: CurrentUser) -> list[str] | None:
    """Case ids the caller may see, or None for 'all in tenant'.

    Default-deny (audit H2): only staff with cases:read see the whole
    tenant; everyone else sees own/assigned cases only; no-role and
    unassigned users see nothing."""
    if has_permission(user, "cases:read"):
        return None
    allowed: set[str] = set()
    if "student" in user.roles:
        sid = user.student_id or resolve_student_id(db, user)
        if sid:
            allowed |= {c.id for c in db.query(models.ResearchCase.id).filter(
                models.ResearchCase.tenant_id == user.tenant_id,
                models.ResearchCase.student_id == sid).all()}
    if "supervisor" in user.roles:
        sup_id = resolve_supervisor_id(db, user)
        if sup_id:
            allowed |= {c.id for c in db.query(models.ResearchCase.id).filter(
                models.ResearchCase.tenant_id == user.tenant_id,
                models.ResearchCase.supervisor_id == sup_id).all()}
    if "co_supervisor" in user.roles:
        row = db.query(models.CoSupervisor).filter(
            models.CoSupervisor.user_id == user.id,
            models.CoSupervisor.tenant_id == user.tenant_id).first()
        if row:
            allowed |= {c.id for c in db.query(models.ResearchCase.id).filter(
                models.ResearchCase.tenant_id == user.tenant_id,
                models.ResearchCase.co_supervisor_id == row.id).all()}
    return sorted(allowed)


def _out(r: models.ProgressReport) -> schemas.ProgressReportOut:
    return schemas.ProgressReportOut(
        id=r.id, case_id=r.case_id, period_label=r.period_label,
        submitted_by=r.submitted_by, content=r.content,
        supervisor_feedback=r.supervisor_feedback, status=r.status,
        submitted_at=r.submitted_at)


def _get_case(db: Session, user: CurrentUser, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")
    if case.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    visible = _visible_case_ids(db, user)
    if visible is not None and case.id not in visible:
        raise HTTPException(403, "You may not access reports for this case")
    return case


@router.get("", response_model=list[schemas.ProgressReportOut])
def list_reports(case_id: str | None = Query(None), page: int = Query(1, ge=1),
                 page_size: int = Query(20, ge=1, le=100),
                 db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    q = db.query(models.ProgressReport).filter(models.ProgressReport.tenant_id == user.tenant_id)
    if case_id:
        _get_case(db, user, case_id)
        q = q.filter(models.ProgressReport.case_id == case_id)
    else:
        visible = _visible_case_ids(db, user)
        if visible is not None:
            q = q.filter(models.ProgressReport.case_id.in_(visible)) if visible else q.filter(False)
    rows = q.order_by(models.ProgressReport.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return [_out(r) for r in rows]


@router.get("/{report_id}", response_model=schemas.ProgressReportOut)
def get_report(report_id: str, db: Session = Depends(get_db),
               user: CurrentUser = Depends(get_current_user)):
    r = db.query(models.ProgressReport).filter(models.ProgressReport.id == report_id).first()
    if not r:
        raise HTTPException(404, "Progress report not found")
    _get_case(db, user, r.case_id)
    return _out(r)


@router.post("", response_model=schemas.ProgressReportOut, status_code=201)
def create_report(body: schemas.ProgressReportCreate, db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    case = _get_case(db, user, body.case_id)
    if not ({"student", "supervisor", "co_supervisor", "coordinator",
             "university_admin", "super_admin"} & set(user.roles)):
        raise HTTPException(403, "You may not submit progress reports")
    r = models.ProgressReport(tenant_id=user.tenant_id, case_id=case.id,
                              period_label=body.period_label, submitted_by=user.id,
                              content=body.content, status="submitted")
    db.add(r); db.commit(); db.refresh(r)
    return _out(r)


@router.patch("/{report_id}", response_model=schemas.ProgressReportOut)
def update_report(report_id: str, body: schemas.ProgressReportUpdate,
                  db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    r = db.query(models.ProgressReport).filter(models.ProgressReport.id == report_id).first()
    if not r:
        raise HTTPException(404, "Progress report not found")
    if r.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    # Only reviewers (supervisor of the case, coordinator, admin) may add
    # feedback / change status; the submitting student may not self-review.
    allowed = has_permission(user, "progress:review") or has_permission(user, "progress:manage") \
        or "university_admin" in user.roles or "super_admin" in user.roles
    if not allowed:
        raise HTTPException(403, "Only a supervisor, coordinator or admin may review a progress report")
    if "supervisor" in user.roles and "coordinator" not in user.roles and "university_admin" not in user.roles:
        sup_id = resolve_supervisor_id(db, user)
        case = db.query(models.ResearchCase).filter(models.ResearchCase.id == r.case_id).first()
        if not case or case.supervisor_id != sup_id:
            raise HTTPException(403, "Supervisors may review only their own cases' reports")
    if body.supervisor_feedback is not None:
        r.supervisor_feedback = body.supervisor_feedback
    if body.status is not None:
        if body.status not in ("submitted", "reviewed", "approved", "revision_requested"):
            raise HTTPException(400, f"Unknown status '{body.status}'")
        r.status = body.status
    db.commit(); db.refresh(r)
    return _out(r)
