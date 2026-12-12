"""Examiner directory, assignment and evaluation (wired live 12 Dec 2026).

Rules (default-deny, audit-hardening preserved):
- An examiner is a user holding the external_examiner role. The
  directory shows profile completeness (designation + department);
  assignment requires a complete profile.
- Assignment/unassignment: coordinator, HoD, Dean, BASR Director or
  University/Super Admin, on a case at an examination stage (17-23).
  Every change is audit-logged and notified in-app.
- An examiner only ever sees cases explicitly assigned to them
  (assert_case_access + assignment-scoped lists). Another examiner's
  case is 403, never merely hidden.
- Evaluation: one active report per assignment. Drafts are editable;
  a final submission locks it. A coordinator/admin may reopen with a
  recorded reason (audited). The student sees the outcome only after
  a coordinator releases it, and never sees the examiner's identity
  (academic convention); staff and the examiner see it immediately.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import (
    CurrentUser, assert_case_access, assert_same_tenant, get_current_user,
    has_permission, require_roles,
)
from ..database import get_db
from .. import models, schemas
from ..services import workflow as wf
from ..services.transitions import (
    case_party_user_ids, is_own_student, notify_users, stage_order_of,
)

router = APIRouter(prefix="/examiners", tags=["examiners"])

ASSIGN_ROLES = ("coordinator", "hod", "dean", "basr_director",
                "university_admin", "super_admin")
STAFF_ROLES = {"coordinator", "hod", "dean", "basr_director", "coe_staff",
               "oric_admin", "university_admin", "super_admin"}
EXAM_STAGE_MIN, EXAM_STAGE_MAX = 17, 23


def _load_case(db: Session, user: CurrentUser, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == case_id,
        models.ResearchCase.tenant_id == user.tenant_id,
        models.ResearchCase.deleted_at.is_(None)).first()
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _examiner_users(db: Session, tenant_id: str) -> list[models.User]:
    role = db.query(models.Role).filter(models.Role.name == "external_examiner").first()
    if not role:
        return []
    user_ids = [r.user_id for r in db.query(models.UserRole).filter(
        models.UserRole.role_id == role.id,
        models.UserRole.tenant_id == tenant_id).all()]
    if not user_ids:
        return []
    return (db.query(models.User)
            .filter(models.User.id.in_(user_ids),
                    models.User.tenant_id == tenant_id,
                    models.User.is_active.is_(True),
                    models.User.deleted_at.is_(None))
            .order_by(models.User.full_name).all())


def _profile_of(db: Session, tenant_id: str, user_id: str):
    return db.query(models.UserProfile).filter(
        models.UserProfile.user_id == user_id,
        models.UserProfile.tenant_id == tenant_id).first()


def _dept_name(db: Session, tenant_id: str, department_id: str | None):
    if not department_id:
        return None
    dept = db.query(models.Department).filter(
        models.Department.id == department_id,
        models.Department.tenant_id == tenant_id).first()
    return dept.name if dept else None


def _directory_out(db: Session, tenant_id: str, account: models.User):
    profile = _profile_of(db, tenant_id, account.id)
    designation = profile.designation if profile else None
    department_id = profile.department_id if profile else None
    return schemas.ExaminerDirectoryOut(
        user_id=account.id, name=account.full_name, email=account.email,
        designation=designation, department_id=department_id,
        department_name=_dept_name(db, tenant_id, department_id),
        profile_complete=bool(designation and department_id))


@router.get("/directory", response_model=list[schemas.ExaminerDirectoryOut])
def examiner_directory(db: Session = Depends(get_db),
                       user: CurrentUser = Depends(require_roles(*ASSIGN_ROLES, "coe_staff"))):
    """Users who can be assigned as examiners (external_examiner role)."""
    return [_directory_out(db, user.tenant_id, a)
            for a in _examiner_users(db, user.tenant_id)]


def _assignment_out(db: Session, a: models.ExaminerAssignment):
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == a.case_id).first()
    student_name = registration_no = department_name = None
    if case:
        student = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.id == case.student_id).first()
        if student:
            registration_no = student.registration_no
            su = db.query(models.User).filter(
                models.User.id == student.user_id).first()
            student_name = su.full_name if su else None
            department_name = _dept_name(db, a.tenant_id, student.department_id)
    evaluation = db.query(models.EvaluationReport).filter(
        models.EvaluationReport.assignment_id == a.id,
        models.EvaluationReport.tenant_id == a.tenant_id).first()
    order = stage_order_of(case) if case else None
    return schemas.ExaminerAssignmentOut(
        id=a.id, case_id=a.case_id,
        case_ref=case.case_ref if case else None,
        case_title=case.title if case else None,
        student_name=student_name, registration_no=registration_no,
        department_name=department_name,
        current_stage_order=order,
        current_stage_name=wf.get_stage(order).name if order else None,
        examiner_user_id=a.examiner_user_id, examiner_name=a.examiner_name,
        examiner_type=a.examiner_type, status=a.status,
        assigned_at=a.assigned_at, evaluation_due_date=a.evaluation_due_date,
        evaluation_status=evaluation.status if evaluation else None)


@router.get("/assignments", response_model=list[schemas.ExaminerAssignmentOut])
def list_assignments(case_id: str | None = None, db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    """Scoped: examiners see only their own assignments; staff see the
    tenant's; a supervisor sees assignments on their case. Examiner
    identity is staff information, so the owning student gets []."""
    q = db.query(models.ExaminerAssignment).filter(
        models.ExaminerAssignment.tenant_id == user.tenant_id)
    if "external_examiner" in user.roles and not (STAFF_ROLES & set(user.roles)):
        q = q.filter(models.ExaminerAssignment.examiner_user_id == user.id)
    elif STAFF_ROLES & set(user.roles) or has_permission(user, "cases:read"):
        pass
    elif case_id:
        case = _load_case(db, user, case_id)
        assert_case_access(user, case, db)
        if is_own_student(db, user, case):
            return []
    else:
        raise HTTPException(403, "Your role cannot list examiner assignments.")
    if case_id:
        q = q.filter(models.ExaminerAssignment.case_id == case_id)
    rows = q.order_by(models.ExaminerAssignment.assigned_at.desc()).limit(200).all()
    return [_assignment_out(db, r) for r in rows]


@router.post("/assignments", response_model=schemas.ExaminerAssignmentOut,
             status_code=201)
def assign_examiner(case_id: str, body: schemas.ExaminerAssignRequest,
                    db: Session = Depends(get_db),
                    user: CurrentUser = Depends(require_roles(*ASSIGN_ROLES))):
    case = _load_case(db, user, case_id)
    order = stage_order_of(case)
    if case.current_status in ("rejected", "completed"):
        raise HTTPException(422, f"Case {case.case_ref} is {case.current_status}; "
                                 "an examiner cannot be assigned.")
    if not (EXAM_STAGE_MIN <= order <= EXAM_STAGE_MAX):
        raise HTTPException(422, (
            f"Case {case.case_ref} is at stage {order} "
            f"({wf.get_stage(order).name}); an examiner is assigned at the "
            f"examination stages ({EXAM_STAGE_MIN}-{EXAM_STAGE_MAX}), after "
            "the final thesis submission."))
    examiner = next((a for a in _examiner_users(db, user.tenant_id)
                     if a.id == body.examiner_user_id), None)
    if not examiner:
        raise HTTPException(422, "examiner_user_id is not an active user with "
                                 "the external_examiner role in this tenant.")
    entry = _directory_out(db, user.tenant_id, examiner)
    if not entry.profile_complete:
        raise HTTPException(422, (
            f"{examiner.full_name} has not completed their profile "
            "(designation + department are required before assignment)."))
    student = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == case.student_id).first()
    if student and student.user_id == examiner.id:
        raise HTTPException(422, "The student cannot examine their own thesis.")
    if case.supervisor_id:
        sup = db.query(models.Supervisor).filter(
            models.Supervisor.id == case.supervisor_id).first()
        if sup and sup.user_id == examiner.id:
            raise HTTPException(422, "The supervisor cannot be the external "
                                     "examiner for the same case.")
    existing = db.query(models.ExaminerAssignment).filter(
        models.ExaminerAssignment.case_id == case.id,
        models.ExaminerAssignment.examiner_user_id == examiner.id,
        models.ExaminerAssignment.tenant_id == user.tenant_id,
        models.ExaminerAssignment.status == "assigned").first()
    if existing:
        raise HTTPException(409, f"{examiner.full_name} is already assigned "
                                 f"to {case.case_ref}.")
    a = models.ExaminerAssignment(
        tenant_id=user.tenant_id, case_id=case.id,
        examiner_user_id=examiner.id, examiner_name=examiner.full_name,
        examiner_type=body.examiner_type, status="assigned",
        evaluation_due_date=body.evaluation_due_date)
    db.add(a)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="examiner.assigned", resource_type="research_case",
                resource_id=case.id,
                details=f"Examiner {examiner.full_name} assigned to {case.case_ref} by {user.email}")
    notify_users(db, tenant_id=user.tenant_id, case_id=case.id,
                 user_ids=[examiner.id] + case_party_user_ids(db, case),
                 event_type="examiner_assigned",
                 title=f"Examiner assigned for {case.case_ref}",
                 body=f"An external examiner has been assigned to case {case.case_ref}.",
                 exclude_user_id=user.id)
    db.commit()
    db.refresh(a)
    return _assignment_out(db, a)


@router.post("/assignments/{assignment_id}/unassign",
             response_model=schemas.ExaminerAssignmentOut)
def unassign_examiner(assignment_id: str, body: schemas.ExaminerUnassignRequest,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require_roles(*ASSIGN_ROLES))):
    a = db.query(models.ExaminerAssignment).filter(
        models.ExaminerAssignment.id == assignment_id,
        models.ExaminerAssignment.tenant_id == user.tenant_id).first()
    if not a:
        raise HTTPException(404, "Assignment not found")
    if a.status != "assigned":
        raise HTTPException(422, f"This assignment is already {a.status}.")
    case = _load_case(db, user, a.case_id)
    a.status = "unassigned"
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="examiner.unassigned", resource_type="research_case",
                resource_id=case.id,
                details=(f"Examiner {a.examiner_name} unassigned from "
                         f"{case.case_ref} by {user.email}. Reason: {body.reason}"))
    notify_users(db, tenant_id=user.tenant_id, case_id=case.id,
                 user_ids=[a.examiner_user_id] if a.examiner_user_id else [],
                 event_type="examiner_unassigned",
                 title=f"Examiner assignment ended for {case.case_ref}",
                 body=f"Your examiner assignment for {case.case_ref} has ended. Reason: {body.reason}",
                 exclude_user_id=user.id)
    db.commit()
    db.refresh(a)
    return _assignment_out(db, a)


# --- evaluations -------------------------------------------------------------
def _evaluation_out(db: Session, e: models.EvaluationReport, *,
                    hide_identity: bool) -> schemas.EvaluationOut:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == e.case_id).first()
    assignment = db.query(models.ExaminerAssignment).filter(
        models.ExaminerAssignment.id == e.assignment_id).first()
    return schemas.EvaluationOut(
        id=e.id, assignment_id=e.assignment_id, case_id=e.case_id,
        case_ref=case.case_ref if case else None,
        recommendation=e.recommendation, comments=e.comments,
        document_id=e.document_id, status=e.status,
        submitted_at=e.submitted_at,
        released=e.released_at is not None, released_at=e.released_at,
        examiner_name=None if hide_identity else (
            assignment.examiner_name if assignment else None),
        examiner_user_id=None if hide_identity else (
            assignment.examiner_user_id if assignment else None))


def _load_assignment(db: Session, user: CurrentUser, assignment_id: str):
    a = db.query(models.ExaminerAssignment).filter(
        models.ExaminerAssignment.id == assignment_id).first()
    if not a:
        raise HTTPException(404, "Assignment not found")
    assert_same_tenant(user, a.tenant_id)
    return a


@router.post("/assignments/{assignment_id}/evaluation",
             response_model=schemas.EvaluationOut)
def submit_evaluation(assignment_id: str, body: schemas.EvaluationSubmitRequest,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require_roles("external_examiner"))):
    a = _load_assignment(db, user, assignment_id)
    if a.examiner_user_id != user.id:
        raise HTTPException(403, "Only the examiner assigned to this case "
                                 "may submit its evaluation.")
    if a.status != "assigned":
        raise HTTPException(422, "This assignment is no longer active.")
    case = _load_case(db, user, a.case_id)
    if body.document_id:
        doc = db.query(models.ThesisDocument).filter(
            models.ThesisDocument.id == body.document_id,
            models.ThesisDocument.tenant_id == user.tenant_id,
            models.ThesisDocument.case_id == case.id,
            models.ThesisDocument.deleted_at.is_(None)).first()
        if not doc:
            raise HTTPException(422, "document_id does not exist on this case.")
    e = db.query(models.EvaluationReport).filter(
        models.EvaluationReport.assignment_id == a.id,
        models.EvaluationReport.tenant_id == user.tenant_id).first()
    if e and e.status == "submitted":
        raise HTTPException(409, "This evaluation has already been submitted "
                                 "and is locked. A coordinator may reopen it "
                                 "with a recorded reason.")
    if e is None:
        e = models.EvaluationReport(
            tenant_id=user.tenant_id, assignment_id=a.id, case_id=case.id)
        db.add(e)
    e.recommendation = body.recommendation
    e.comments = (body.comments or "").strip() or None
    e.document_id = body.document_id
    e.status = "submitted" if body.final else "draft"
    e.submitted_at = datetime.now(timezone.utc)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="examiner.evaluation_submitted" if body.final
                       else "examiner.evaluation_draft",
                resource_type="research_case", resource_id=case.id,
                details=(f"Examiner evaluation {'submitted' if body.final else 'draft saved'} "
                         f"for {case.case_ref}: {body.recommendation}"))
    if body.final:
        student = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.id == case.student_id).first()
        student_uid = student.user_id if student else None
        # Staff/supervisor/examiners are notified; the student is NOT —
        # they learn the outcome only when a coordinator releases it.
        notify_users(db, tenant_id=user.tenant_id, case_id=case.id,
                     user_ids=[uid for uid in case_party_user_ids(db, case)
                               if uid != student_uid],
                     event_type="evaluation_submitted",
                     title=f"Examiner evaluation received for {case.case_ref}",
                     body=(f"The external examiner's evaluation for {case.case_ref} "
                           "has been submitted and awaits coordinator release "
                           "to the student."),
                     exclude_user_id=user.id)
    db.commit()
    db.refresh(e)
    return _evaluation_out(db, e, hide_identity=False)


@router.get("/evaluations", response_model=list[schemas.EvaluationOut])
def list_evaluations(case_id: str | None = None, db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    """Scoped: staff see the tenant's (or one case's); an examiner sees
    only their own; the owning student sees only RELEASED outcomes on
    their case, with examiner identity withheld; the assigned
    supervisor sees evaluations on their case with identity."""
    q = db.query(models.EvaluationReport).filter(
        models.EvaluationReport.tenant_id == user.tenant_id)
    if case_id:
        q = q.filter(models.EvaluationReport.case_id == case_id)
    rows = q.order_by(models.EvaluationReport.submitted_at.desc()).limit(200).all()
    out: list[schemas.EvaluationOut] = []
    for e in rows:
        assignment = db.query(models.ExaminerAssignment).filter(
            models.ExaminerAssignment.id == e.assignment_id).first()
        if STAFF_ROLES & set(user.roles) or has_permission(user, "cases:read"):
            out.append(_evaluation_out(db, e, hide_identity=False))
        elif "external_examiner" in user.roles and assignment \
                and assignment.examiner_user_id == user.id:
            out.append(_evaluation_out(db, e, hide_identity=False))
        else:
            case = db.query(models.ResearchCase).filter(
                models.ResearchCase.id == e.case_id).first()
            if not case:
                continue
            try:
                assert_case_access(user, case, db)
            except HTTPException:
                continue
            if is_own_student(db, user, case):
                if e.status == "submitted" and e.released_at is not None:
                    out.append(_evaluation_out(db, e, hide_identity=True))
            else:  # assigned supervisor / co-supervisor
                out.append(_evaluation_out(db, e, hide_identity=False))
    return out


@router.post("/evaluations/{evaluation_id}/release",
             response_model=schemas.EvaluationOut)
def release_evaluation(evaluation_id: str, db: Session = Depends(get_db),
                       user: CurrentUser = Depends(require_roles(
                           "coordinator", "university_admin", "super_admin"))):
    e = db.query(models.EvaluationReport).filter(
        models.EvaluationReport.id == evaluation_id).first()
    if not e:
        raise HTTPException(404, "Evaluation not found")
    assert_same_tenant(user, e.tenant_id)
    if e.status != "submitted":
        raise HTTPException(422, "Only a submitted evaluation can be released.")
    if e.released_at is not None:
        raise HTTPException(409, "This evaluation has already been released.")
    case = _load_case(db, user, e.case_id)
    e.released_at = datetime.now(timezone.utc)
    e.released_by = user.id
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="examiner.evaluation_released",
                resource_type="research_case", resource_id=case.id,
                details=f"Examiner evaluation for {case.case_ref} released to the student by {user.email}")
    notify_users(db, tenant_id=user.tenant_id, case_id=case.id,
                 user_ids=case_party_user_ids(db, case),
                 event_type="evaluation_released",
                 title=f"Examiner outcome available for {case.case_ref}",
                 body=(f"The external examiner's outcome for {case.case_ref} "
                       f"has been released: {e.recommendation}."),
                 exclude_user_id=user.id)
    db.commit()
    db.refresh(e)
    return _evaluation_out(db, e, hide_identity=False)


@router.post("/evaluations/{evaluation_id}/reopen",
             response_model=schemas.EvaluationOut)
def reopen_evaluation(evaluation_id: str, body: schemas.EvaluationReopenRequest,
                      db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require_roles(
                          "coordinator", "university_admin", "super_admin"))):
    e = db.query(models.EvaluationReport).filter(
        models.EvaluationReport.id == evaluation_id).first()
    if not e:
        raise HTTPException(404, "Evaluation not found")
    assert_same_tenant(user, e.tenant_id)
    if e.status != "submitted":
        raise HTTPException(422, "Only a submitted evaluation can be reopened.")
    case = _load_case(db, user, e.case_id)
    e.status = "draft"
    e.released_at = None
    e.released_by = None
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="examiner.evaluation_reopened",
                resource_type="research_case", resource_id=case.id,
                details=(f"Examiner evaluation for {case.case_ref} reopened "
                         f"by {user.email}. Reason: {body.reason}"))
    assignment = db.query(models.ExaminerAssignment).filter(
        models.ExaminerAssignment.id == e.assignment_id).first()
    if assignment and assignment.examiner_user_id:
        notify_users(db, tenant_id=user.tenant_id, case_id=case.id,
                     user_ids=[assignment.examiner_user_id],
                     event_type="evaluation_reopened",
                     title=f"Evaluation reopened for {case.case_ref}",
                     body=f"Your evaluation for {case.case_ref} was reopened for revision. Reason: {body.reason}",
                     exclude_user_id=user.id)
    db.commit()
    db.refresh(e)
    return _evaluation_out(db, e, hide_identity=False)


# --- nominations (kept, now case-validated) ----------------------------------
@router.post("/nominations", status_code=201)
def nominate(body: schemas.ExaminerNominationCreate, db: Session = Depends(get_db),
             user: CurrentUser = Depends(require_roles(
                 "hod", "dean", "coordinator", "basr_director",
                 "university_admin", "super_admin"))):
    case = _load_case(db, user, body.case_id)
    n = models.ExaminerNomination(
        tenant_id=user.tenant_id, case_id=case.id,
        examiner_name=body.examiner_name, examiner_email=body.examiner_email,
        institution=body.institution, expertise=body.expertise,
        nominated_by=user.id)
    db.add(n)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="examiner.nominated", resource_type="research_case",
                resource_id=case.id,
                details=f"Examiner nominated for {case.case_ref}: {body.examiner_name}")
    db.commit()
    db.refresh(n)
    return {"id": n.id, "status": n.status, "case_id": n.case_id,
            "examiner_name": n.examiner_name, "institution": n.institution}


@router.get("/nominations")
def list_nominations(case_id: str | None = None, db: Session = Depends(get_db),
                     user: CurrentUser = Depends(require_roles(
                         "hod", "dean", "coordinator", "basr_director",
                         "university_admin", "super_admin", "coe_staff"))):
    q = db.query(models.ExaminerNomination).filter(
        models.ExaminerNomination.tenant_id == user.tenant_id)
    if case_id:
        q = q.filter(models.ExaminerNomination.case_id == case_id)
    return [{"id": r.id, "case_id": r.case_id,
             "examiner_name": r.examiner_name,
             "examiner_email": r.examiner_email,
             "institution": r.institution, "expertise": r.expertise,
             "status": r.status} for r in q.all()]
