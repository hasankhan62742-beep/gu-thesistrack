"""Research cases: list (tenant-scoped, paginated), get (row-level
access enforced), create, and stage transitions via the workflow engine."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..auth import (
    CurrentUser, assert_case_access, assert_same_tenant, get_current_user,
    has_permission, require_permission, resolve_student_id,
    resolve_supervisor_id,
)
from ..capabilities import compute_case_capabilities
from ..database import get_db
from .. import models, schemas
from ..services import workflow as wf

router = APIRouter(prefix="/research-cases", tags=["research-cases"])

@router.get("", response_model=list[schemas.CaseOut])
def list_cases(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
               status: str | None = None, department_id: str | None = None,
               db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    q = db.query(models.ResearchCase).filter(models.ResearchCase.tenant_id == user.tenant_id,
                                             models.ResearchCase.deleted_at.is_(None))
    if not (has_permission(user, "cases:read")
            or has_permission(user, "cases:read_exam_stage")):
        # Default-deny scoping (audit H1): only own/assigned cases.
        allowed_ids: set[str] = set()
        if "student" in user.roles:
            sid = user.student_id or resolve_student_id(db, user)
            if sid:
                allowed_ids |= {r.id for r in db.query(models.ResearchCase.id).filter(
                    models.ResearchCase.tenant_id == user.tenant_id,
                    models.ResearchCase.student_id == sid).all()}
        if "supervisor" in user.roles:
            sup_id = resolve_supervisor_id(db, user)
            if sup_id:
                allowed_ids |= {r.id for r in db.query(models.ResearchCase.id).filter(
                    models.ResearchCase.tenant_id == user.tenant_id,
                    models.ResearchCase.supervisor_id == sup_id).all()}
        if "co_supervisor" in user.roles:
            row = db.query(models.CoSupervisor).filter(
                models.CoSupervisor.user_id == user.id,
                models.CoSupervisor.tenant_id == user.tenant_id).first()
            if row:
                allowed_ids |= {r.id for r in db.query(models.ResearchCase.id).filter(
                    models.ResearchCase.tenant_id == user.tenant_id,
                    models.ResearchCase.co_supervisor_id == row.id).all()}
        if "external_examiner" in user.roles:
            allowed_ids |= {r.case_id for r in db.query(models.ExaminerAssignment).filter(
                models.ExaminerAssignment.examiner_user_id == user.id,
                models.ExaminerAssignment.status == "assigned").all()}
        if not allowed_ids:
            return []
        q = q.filter(models.ResearchCase.id.in_(allowed_ids))
    if status:
        q = q.filter(models.ResearchCase.current_status == status)
    rows = q.offset((page - 1) * page_size).limit(page_size).all()
    return [schemas.CaseOut(id=r.id, case_ref=r.case_ref, student_id=r.student_id, title=r.title,
                            current_stage_id=r.current_stage_id, current_status=r.current_status,
                            progress_percent=r.progress_percent, is_demo=r.is_demo) for r in rows]

@router.get("/{case_id}", response_model=schemas.CaseOut)
def get_case(case_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")
    assert_case_access(user, case, db)
    return schemas.CaseOut(id=case.id, case_ref=case.case_ref, student_id=case.student_id, title=case.title,
                           current_stage_id=case.current_stage_id, current_status=case.current_status,
                           progress_percent=case.progress_percent, is_demo=case.is_demo)


@router.get("/{case_id}/capabilities", response_model=schemas.CaseCapabilitiesOut)
def get_case_capabilities(case_id: str, db: Session = Depends(get_db),
                          user: CurrentUser = Depends(get_current_user)):
    """Per-record capabilities (borrow #4), advisory by design.

    Enforces only tenant scoping (403 cross-tenant, 404 unknown, 401
    unauthenticated); relationship rules (own case, assigned examiner /
    supervisor, conflict of interest, workflow state) are reported as
    allowed/blocked actions with reasons by compute_case_capabilities,
    never as an HTTP error — so the UI can explain *why* something is
    unavailable instead of hitting a dead control. The enforcing
    endpoints (GET /{case_id}, POST, stage transitions) still 403.
    """
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")
    assert_case_access(user, case, db)
    return compute_case_capabilities(db, user, case)

@router.post("", response_model=schemas.CaseOut, status_code=201)
def create_case(body: schemas.CaseCreate, db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_permission("cases:manage"))):
    # Referenced rows must exist in the caller's tenant (audit M3).
    student = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == body.student_id,
        models.ResearchStudent.tenant_id == user.tenant_id).first()
    if not student:
        raise HTTPException(422, "student_id does not exist in this tenant")
    if body.supervisor_id:
        sup = db.query(models.Supervisor).filter(
            models.Supervisor.id == body.supervisor_id,
            models.Supervisor.tenant_id == user.tenant_id).first()
        if not sup:
            raise HTTPException(422, "supervisor_id does not exist in this tenant")
    # case_ref is sequential per tenant in production; here a readable ref.
    count = db.query(models.ResearchCase).filter(models.ResearchCase.tenant_id == user.tenant_id).count()
    case = models.ResearchCase(tenant_id=user.tenant_id, case_ref=f"TT-GU-2026-{count+1:04d}",
                               student_id=body.student_id, title=body.title,
                               research_area=body.research_area, supervisor_id=body.supervisor_id,
                               current_status="not_started", progress_percent=0)
    db.add(case); db.commit(); db.refresh(case)
    return schemas.CaseOut(id=case.id, case_ref=case.case_ref, student_id=case.student_id, title=case.title,
                           current_status=case.current_status, progress_percent=0)
