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
from ..services.transitions import (
    apply_stage_move, check_transition, stage_order_of,
)


def _case_out(db: Session, r: models.ResearchCase) -> schemas.CaseOut:
    """Case + stored stage + display names (student/supervisor/dept)."""
    order = stage_order_of(r)
    student = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == r.student_id).first()
    student_name = registration_no = department_id = department_name = None
    if student:
        registration_no = student.registration_no
        department_id = student.department_id
        su = db.query(models.User).filter(
            models.User.id == student.user_id).first()
        student_name = su.full_name if su else None
        dept = db.query(models.Department).filter(
            models.Department.id == student.department_id).first()
        department_name = dept.name if dept else None
    supervisor_name = None
    if r.supervisor_id:
        sup = db.query(models.Supervisor).filter(
            models.Supervisor.id == r.supervisor_id).first()
        if sup:
            pu = db.query(models.User).filter(
                models.User.id == sup.user_id).first()
            supervisor_name = pu.full_name if pu else None
    return schemas.CaseOut(
        id=r.id, case_ref=r.case_ref, student_id=r.student_id, title=r.title,
        current_stage_id=r.current_stage_id, current_stage_order=order,
        current_stage_name=wf.get_stage(order).name,
        stage_entered_at=r.stage_entered_at,
        current_status=r.current_status, progress_percent=r.progress_percent,
        is_demo=bool(r.is_demo), supervisor_id=r.supervisor_id,
        research_area=r.research_area, student_name=student_name,
        registration_no=registration_no, supervisor_name=supervisor_name,
        department_id=department_id, department_name=department_name,
        basr_ref=r.basr_ref)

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
    if department_id:
        q = q.join(models.ResearchStudent,
                   models.ResearchCase.student_id == models.ResearchStudent.id).filter(
            models.ResearchStudent.department_id == department_id)
    rows = q.order_by(models.ResearchCase.created_at.desc()).offset(
        (page - 1) * page_size).limit(page_size).all()
    return [_case_out(db, r) for r in rows]

@router.get("/{case_id}", response_model=schemas.CaseOut)
def get_case(case_id: str, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")
    assert_case_access(user, case, db)
    return _case_out(db, case)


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
                               current_stage_order=1,
                               current_status="not_started", progress_percent=0)
    db.add(case); db.flush()
    db.add(models.CaseStageHistory(
        tenant_id=user.tenant_id, case_id=case.id, from_stage_order=None,
        to_stage_order=1, action="created", actor_id=user.id,
        actor_email=user.email, reason="Case created."))
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="case.created", resource_type="research_case",
        resource_id=case.id, details=f"Case {case.case_ref} created: {case.title}"))
    db.commit(); db.refresh(case)
    return _case_out(db, case)


def _load_case(db: Session, user: CurrentUser, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == case_id,
        models.ResearchCase.deleted_at.is_(None)).first()
    if not case:
        raise HTTPException(404, "Case not found")
    assert_case_access(user, case, db)  # tenant + relationship, default-deny
    return case


@router.post("/{case_id}/transition", response_model=schemas.CaseTransitionOut)
def transition_case(case_id: str, body: schemas.CaseTransitionRequest,
                    db: Session = Depends(get_db),
                    user: CurrentUser = Depends(get_current_user)):
    """Advance one stage or return to an earlier stage.

    Enforcement lives in services/transitions.check_transition (owner
    role + relationship + required documents + BASR gate); the BASR
    gate itself is crossed only by a recorded BASR decision.
    """
    case = _load_case(db, user, case_id)
    current = stage_order_of(case)
    target = body.target_stage_order
    if body.action == "advance" and target is None:
        target = current + 1
    ok, message, status = check_transition(
        db, user, case, body.action, target, body.reason, body.override)
    if not ok:
        raise HTTPException(status, message)
    apply_stage_move(db, user, case, to_order=target, action=body.action,
                     reason=body.reason, override=body.override)
    db.commit(); db.refresh(case)
    return schemas.CaseTransitionOut(
        case=_case_out(db, case), from_stage_order=current,
        to_stage_order=target, action=body.action,
        message=(f"Case {case.case_ref} moved to stage {target} — "
                 f"{wf.get_stage(target).name}."))


@router.get("/{case_id}/stage-history",
            response_model=list[schemas.CaseStageHistoryOut])
def case_stage_history(case_id: str, db: Session = Depends(get_db),
                       user: CurrentUser = Depends(get_current_user)):
    case = _load_case(db, user, case_id)
    rows = db.query(models.CaseStageHistory).filter(
        models.CaseStageHistory.case_id == case.id,
        models.CaseStageHistory.tenant_id == user.tenant_id).order_by(
        models.CaseStageHistory.created_at.desc()).limit(200).all()
    return [schemas.CaseStageHistoryOut(
        id=r.id, case_id=r.case_id, from_stage_order=r.from_stage_order,
        to_stage_order=r.to_stage_order, action=r.action,
        actor_email=r.actor_email, reason=r.reason,
        is_override=bool(r.is_override), created_at=r.created_at)
        for r in rows]


@router.get("/{case_id}/comments", response_model=list[schemas.CaseCommentOut])
def list_case_comments(case_id: str, db: Session = Depends(get_db),
                       user: CurrentUser = Depends(get_current_user)):
    case = _load_case(db, user, case_id)
    rows = db.query(models.CaseComment).filter(
        models.CaseComment.case_id == case.id,
        models.CaseComment.tenant_id == user.tenant_id,
        models.CaseComment.deleted_at.is_(None)).order_by(
        models.CaseComment.created_at.desc()).limit(200).all()
    return [schemas.CaseCommentOut(
        id=r.id, case_id=r.case_id, author_id=r.author_id,
        author_name=r.author_name, author_role=r.author_role, body=r.body,
        created_at=r.created_at) for r in rows]


@router.post("/{case_id}/comments", response_model=schemas.CaseCommentOut,
             status_code=201)
def add_case_comment(case_id: str, body: schemas.CaseCommentCreate,
                     db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    case = _load_case(db, user, case_id)
    text = body.body.strip()
    if not text:
        raise HTTPException(422, "Comment cannot be empty.")
    author = db.query(models.User).filter(models.User.id == user.id).first()
    row = models.CaseComment(
        tenant_id=user.tenant_id, case_id=case.id, author_id=user.id,
        author_name=(author.full_name if author else user.email),
        author_role=user.roles[0] if user.roles else None, body=text)
    db.add(row)
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="case.comment", resource_type="research_case",
        resource_id=case.id,
        details=f"Comment on {case.case_ref}: {text[:160]}"))
    db.commit(); db.refresh(row)
    return schemas.CaseCommentOut(
        id=row.id, case_id=row.case_id, author_id=row.author_id,
        author_name=row.author_name, author_role=row.author_role,
        body=row.body, created_at=row.created_at)
