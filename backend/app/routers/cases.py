"""Research cases: list (tenant-scoped, paginated), get (row-level
access enforced), intake creation (student own case / coordinator or
admin for any student), supervisor assignment, and stage transitions
via the workflow engine."""
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .. import intake as intake_svc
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
    apply_stage_move, check_transition, notify_case_parties, notify_users,
    stage_order_of,
)


def _starting_case_seq(db: Session, tenant_id: str, prefix: str) -> int:
    """Next case_ref sequence from the highest VISIBLE suffix + 1.

    Under enforced RLS a student only sees their own cases, so this can
    understate the true tenant maximum (that is exactly how a duplicate
    TT-GU-2026-0001 was generated in production on 15 Dec 2026: the
    student's visible count was 0). Callers must therefore treat this
    only as a starting point and retry on the unique constraint.
    Soft-deleted rows are included: uq_case_tenant_ref covers all rows.
    """
    refs = [r[0] for r in db.query(models.ResearchCase.case_ref).filter(
        models.ResearchCase.tenant_id == tenant_id,
        models.ResearchCase.case_ref.like(prefix + "%")).all()]
    best = 0
    for ref in refs:
        m = re.fullmatch(re.escape(prefix) + r"(\d+)", ref or "")
        if m:
            best = max(best, int(m.group(1)))
    return best + 1


def _is_unique_violation(exc: IntegrityError) -> bool:
    pgcode = getattr(getattr(exc, "orig", None), "pgcode", None)
    return pgcode == "23505" or "unique" in str(
        getattr(exc, "orig", exc)).lower()

def _case_out(db: Session, r: models.ResearchCase) -> schemas.CaseOut:
    """Case + stored stage + display names (student/supervisor/dept)."""
    order = stage_order_of(r)
    student = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == r.student_id).first()
    student_name = student_email = registration_no = department_id = department_name = None
    if student:
        registration_no = student.registration_no
        department_id = student.department_id
        su = db.query(models.User).filter(
            models.User.id == student.user_id).first()
        student_name = su.full_name if su else None
        student_email = su.email if su else None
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
    co_supervisor_name = None
    if r.co_supervisor_id:
        co = db.query(models.CoSupervisor).filter(
            models.CoSupervisor.id == r.co_supervisor_id).first()
        if co:
            cu = db.query(models.User).filter(
                models.User.id == co.user_id).first()
            co_supervisor_name = cu.full_name if cu else None
    return schemas.CaseOut(
        id=r.id, case_ref=r.case_ref, student_id=r.student_id, title=r.title,
        current_stage_id=r.current_stage_id, current_stage_order=order,
        current_stage_name=wf.get_stage(order).name,
        stage_entered_at=r.stage_entered_at,
        current_status=r.current_status, progress_percent=r.progress_percent,
        is_demo=bool(r.is_demo), supervisor_id=r.supervisor_id,
        co_supervisor_id=r.co_supervisor_id,
        research_area=r.research_area, program_level=r.program_level,
        student_name=student_name, student_email=student_email,
        registration_no=registration_no, supervisor_name=supervisor_name,
        co_supervisor_name=co_supervisor_name,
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

def _validate_supervisor(db: Session, tenant_id: str,
                         supervisor_id: str | None,
                         ) -> models.Supervisor | None:
    if not supervisor_id:
        return None
    sup = db.query(models.Supervisor).filter(
        models.Supervisor.id == supervisor_id,
        models.Supervisor.tenant_id == tenant_id,
        models.Supervisor.deleted_at.is_(None)).first()
    if not sup:
        raise HTTPException(422, "supervisor_id does not exist in this tenant")
    return sup


def _validate_co_supervisor(db: Session, tenant_id: str,
                            co_supervisor_id: str | None,
                            ) -> models.CoSupervisor | None:
    if not co_supervisor_id:
        return None
    co = db.query(models.CoSupervisor).filter(
        models.CoSupervisor.id == co_supervisor_id,
        models.CoSupervisor.tenant_id == tenant_id,
        models.CoSupervisor.deleted_at.is_(None)).first()
    if not co:
        raise HTTPException(
            422, "co_supervisor_id does not exist in this tenant")
    return co


def _link_program(db: Session, student: models.ResearchStudent,
                  program_level: str | None) -> None:
    """Find-or-create the department Program row for the chosen level
    and link the student record to it (programs are per-department)."""
    if not program_level or not student.department_id:
        return
    program = db.query(models.Program).filter(
        models.Program.tenant_id == student.tenant_id,
        models.Program.department_id == student.department_id,
        models.Program.degree_level == program_level,
        models.Program.deleted_at.is_(None)).first()
    if program is None:
        program = models.Program(
            tenant_id=student.tenant_id,
            department_id=student.department_id,
            name=program_level, degree_level=program_level)
        db.add(program)
        db.flush()
    student.program_id = program.id
    db.add(student)


@router.post("", response_model=schemas.CaseOut, status_code=201)
def create_case(body: schemas.CaseCreate, db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user)):
    """Intake: start a research case at stage 1.

    * Student: own case only, from a complete profile (the research
      record is synced first; missing profile fields are named).
      Supervisor assignment is not a student act.
    * Coordinator/admin (cases:manage): any student record, optional
      supervisor + co-supervisor, optional duplicate-active override.
    One ACTIVE case per student otherwise (409, existing ref named).
    """
    can_manage = has_permission(user, "cases:manage")
    if can_manage:
        if not body.student_id:
            raise HTTPException(
                422, "student_id is required: choose the student record "
                     "this case belongs to.")
        student = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.id == body.student_id,
            models.ResearchStudent.tenant_id == user.tenant_id,
            models.ResearchStudent.deleted_at.is_(None)).first()
        if not student:
            raise HTTPException(
                422, "student_id does not exist in this tenant")
    elif "student" in user.roles:
        if body.supervisor_id or body.co_supervisor_id:
            raise HTTPException(
                403, "Supervisors are assigned by the research "
                     "coordinator or HoD — start the case and they will "
                     "assign your supervisor.")
        profile = intake_svc._profile_of(db, user.tenant_id, user.id)
        missing = intake_svc._missing(profile, intake_svc.STUDENT_REQUIRED)
        if missing:
            raise HTTPException(
                422, "Complete your profile before starting a research "
                     "case. Missing: " + ", ".join(missing) +
                     ". Add them in My Profile, then try again.")
        intake_svc.sync_records(db, user, profile)
        student = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.tenant_id == user.tenant_id,
            models.ResearchStudent.user_id == user.id,
            models.ResearchStudent.deleted_at.is_(None)).first()
        if student is None:  # pragma: no cover - sync just created it
            raise HTTPException(
                422, "Your student record could not be created from "
                     "your profile. Check My Profile and try again.")
        if body.student_id and body.student_id != student.id:
            raise HTTPException(
                403, "Students can only start a case for themselves.")
    else:
        raise HTTPException(
            403, "Your role cannot create research cases. Students start "
                 "their own case; coordinators and admins create cases "
                 "for student records.")

    sup = _validate_supervisor(db, user.tenant_id, body.supervisor_id)
    co = _validate_co_supervisor(db, user.tenant_id, body.co_supervisor_id)
    if sup is not None and sup.user_id == student.user_id:
        raise HTTPException(
            422, "A student cannot be their own supervisor.")
    if co is not None and co.user_id == student.user_id:
        raise HTTPException(
            422, "A student cannot be their own co-supervisor.")
    if sup is not None and co is not None and sup.user_id == co.user_id:
        raise HTTPException(
            422, "Supervisor and co-supervisor must be different people.")

    active = intake_svc.active_case_for(db, user.tenant_id, student.id)
    if active is not None and not (can_manage
                                   and body.override_duplicate_active):
        raise HTTPException(
            409, f"This student already has an active case "
                 f"({active.case_ref}). One active case per student — "
                 "continue that case instead of starting another.")

    _link_program(db, student, body.program_level)
    # case_ref: highest visible suffix + 1, then walk upward on unique
    # conflicts. RLS hides other students' cases from a student session,
    # so the visible maximum can lag the real one; the constraint is
    # the arbiter. Each attempt runs in a savepoint so a conflict does
    # not poison the request transaction (profile sync etc. survive).
    prefix = f"TT-GU-{datetime.now(timezone.utc).year}-"
    seq = _starting_case_seq(db, user.tenant_id, prefix)
    case = None
    for _attempt in range(200):
        candidate = models.ResearchCase(
            tenant_id=user.tenant_id,
            case_ref=f"{prefix}{seq:04d}",
            student_id=student.id, title=body.title.strip(),
            research_area=(body.research_area or "").strip() or None,
            program_level=body.program_level,
            supervisor_id=body.supervisor_id,
            co_supervisor_id=body.co_supervisor_id,
            current_stage_order=1,
            stage_entered_at=datetime.now(timezone.utc),
            current_status="not_started", progress_percent=0)
        try:
            with db.begin_nested():
                db.add(candidate)
                db.flush()
            case = candidate
            break
        except IntegrityError as exc:
            if not _is_unique_violation(exc):
                raise
            seq += 1
    if case is None:  # pragma: no cover - 200 consecutive collisions
        raise HTTPException(
            503, "Could not allocate a case reference. Please retry.")
    db.add(models.CaseStageHistory(
        tenant_id=user.tenant_id, case_id=case.id, from_stage_order=None,
        to_stage_order=1, action="created", actor_id=user.id,
        actor_email=user.email, reason="Case created."))
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="case.created", resource_type="research_case",
        resource_id=case.id,
        details=(f"Case {case.case_ref} created: {case.title}"
                 + (" [duplicate-active override]"
                    if active is not None else ""))))
    notify_case_parties(
        db, case, event_type="case.created",
        title=f"Research case {case.case_ref} started",
        body=(f"Case {case.case_ref} ({case.title}) has been "
              "started at stage 1."),
        exclude_user_id=user.id)
    coordinator_ids = [r[0] for r in db.query(models.UserRole.user_id)
                       .join(models.Role, models.Role.id == models.UserRole.role_id)
                       .filter(models.UserRole.tenant_id == user.tenant_id,
                               models.Role.name == "coordinator").all()]
    notify_users(
        db, tenant_id=user.tenant_id, case_id=case.id,
        user_ids=coordinator_ids, event_type="case.created",
        title=f"New research case {case.case_ref} started",
        body=(f"Case {case.case_ref} ({case.title}) has been started "
              "at stage 1 and awaits coordinator action."),
        exclude_user_id=user.id)
    db.commit()
    db.refresh(case)
    return _case_out(db, case)


def _load_case(db: Session, user: CurrentUser, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == case_id,
        models.ResearchCase.deleted_at.is_(None)).first()
    if not case:
        raise HTTPException(404, "Case not found")
    assert_case_access(user, case, db)  # tenant + relationship, default-deny
    return case


ASSIGN_ROLES = {"coordinator", "hod", "dean",
                "university_admin", "super_admin"}


@router.post("/{case_id}/assign-supervisor", response_model=schemas.CaseOut)
def assign_supervisor(case_id: str, body: schemas.AssignSupervisorRequest,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(get_current_user)):
    """Assign/change supervisor and/or co-supervisor.

    Coordinator/HoD/Dean/admin only. HoD is scoped to their profile
    department and Dean to their profile faculty when known. Omitted
    field = unchanged; explicit null = clear. Audit-logged, stage
    history written, student + newly assigned supervisors notified
    in-app."""
    case = _load_case(db, user, case_id)
    if not (set(user.roles) & ASSIGN_ROLES):
        raise HTTPException(
            403, "Only the research coordinator, HoD, Dean or an admin "
                 "can assign supervisors.")
    student = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == case.student_id,
        models.ResearchStudent.tenant_id == user.tenant_id).first()
    case_dept_id = student.department_id if student else None

    profile = intake_svc._profile_of(db, user.tenant_id, user.id)
    if "hod" in user.roles and not (
            set(user.roles) & {"coordinator", "university_admin",
                               "super_admin"}):
        if profile is not None and profile.department_id \
                and case_dept_id != profile.department_id:
            raise HTTPException(
                403, "HoDs can only assign supervisors for cases in "
                     "their own department.")
    if "dean" in user.roles and not (
            set(user.roles) & {"coordinator", "hod", "university_admin",
                               "super_admin"}):
        if profile is not None and profile.faculty_id and case_dept_id:
            dept = db.query(models.Department).filter(
                models.Department.id == case_dept_id,
                models.Department.tenant_id == user.tenant_id).first()
            if dept is not None and dept.faculty_id != profile.faculty_id:
                raise HTTPException(
                    403, "Deans can only assign supervisors for cases "
                         "in their own faculty.")

    provided = body.model_fields_set
    if not provided:
        raise HTTPException(
            422, "Nothing to assign: send supervisor_id and/or "
                 "co_supervisor_id (null clears an assignment).")

    new_sup_id = body.supervisor_id if "supervisor_id" in provided \
        else case.supervisor_id
    new_co_id = body.co_supervisor_id if "co_supervisor_id" in provided \
        else case.co_supervisor_id
    sup = _validate_supervisor(db, user.tenant_id, new_sup_id)
    co = _validate_co_supervisor(db, user.tenant_id, new_co_id)
    if student is not None:
        if sup is not None and sup.user_id == student.user_id:
            raise HTTPException(
                422, "A student cannot be their own supervisor.")
        if co is not None and co.user_id == student.user_id:
            raise HTTPException(
                422, "A student cannot be their own co-supervisor.")
    if sup is not None and co is not None and sup.user_id == co.user_id:
        raise HTTPException(
            422, "Supervisor and co-supervisor must be different people.")

    def _name(record) -> str:
        if record is None:
            return "none"
        account = db.query(models.User).filter(
            models.User.id == record.user_id).first()
        return account.full_name if account else record.id

    old_sup = _validate_supervisor(db, user.tenant_id, case.supervisor_id) \
        if case.supervisor_id else None
    old_co = _validate_co_supervisor(
        db, user.tenant_id, case.co_supervisor_id) \
        if case.co_supervisor_id else None
    case.supervisor_id = new_sup_id
    case.co_supervisor_id = new_co_id
    db.add(case)
    order = stage_order_of(case)
    db.add(models.CaseStageHistory(
        tenant_id=user.tenant_id, case_id=case.id,
        from_stage_order=order, to_stage_order=order,
        action="supervisor_assigned", actor_id=user.id,
        actor_email=user.email,
        reason=(f"Supervisor: {_name(old_sup)} -> {_name(sup)}; "
                f"co-supervisor: {_name(old_co)} -> {_name(co)}.")))
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="case.supervisor_assigned", resource_type="research_case",
        resource_id=case.id,
        details=(f"{case.case_ref}: supervisor {_name(old_sup)} -> "
                 f"{_name(sup)}; co-supervisor {_name(old_co)} -> "
                 f"{_name(co)}.")))
    notify_case_parties(
        db, case, event_type="case.supervisor_assigned",
        title=f"Supervisor assignment updated for {case.case_ref}",
        body=(f"Supervisor: {_name(sup)}. "
              f"Co-supervisor: {_name(co)}."),
        exclude_user_id=user.id)
    if co is not None and co.user_id != user.id:
        notify_users(
            db, tenant_id=user.tenant_id, case_id=case.id,
            user_ids=[co.user_id], event_type="case.supervisor_assigned",
            title=f"You are co-supervisor for {case.case_ref}",
            body=f"Case {case.case_ref} ({case.title}).",
            exclude_user_id=user.id)
    db.commit()
    db.refresh(case)
    return _case_out(db, case)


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
    notify_case_parties(
        db, case, event_type="case.comment",
        title=f"New comment on {case.case_ref}",
        body=f"A new comment was added to case {case.case_ref}: {text[:300]}",
        exclude_user_id=user.id)
    db.commit(); db.refresh(row)
    return schemas.CaseCommentOut(
        id=row.id, case_id=row.case_id, author_id=row.author_id,
        author_name=row.author_name, author_role=row.author_role,
        body=row.body, created_at=row.created_at)
