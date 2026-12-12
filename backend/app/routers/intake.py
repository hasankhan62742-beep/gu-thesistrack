"""Intake endpoints: own intake status, live Students list, and the
supervisor directory used by assignment dropdowns.

Scoping is default-deny and tenant-bound:
* Students: admin/coordinator tenant-wide; HoD own department, Dean own
  faculty (from their profile; undeterminable scope = empty list, never
  tenant-wide); supervisor/co-supervisor own supervisees; student only
  self; everyone else 403.
* Supervisors directory: any authenticated role, own tenant only.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import intake as intake_svc
from .. import models, schemas
from ..auth import CurrentUser, get_current_user
from ..database import get_db
from ..services import workflow as wf
from ..services.transitions import stage_order_of

router = APIRouter(tags=["intake"])

_TENANT_WIDE_ROLES = {"super_admin", "university_admin", "coordinator"}


@router.get("/intake/me", response_model=schemas.IntakeStatusOut)
def my_intake(db: Session = Depends(get_db),
              user: CurrentUser = Depends(get_current_user)):
    """Where your intake stands: profile completeness (missing fields
    named), research record, active case. Idempotently syncs records
    from a complete profile first."""
    return intake_svc.intake_status(db, user)


def _student_out(db: Session, tenant_id: str,
                 record: models.ResearchStudent) -> schemas.StudentRecordOut:
    account = (db.query(models.User)
               .filter(models.User.id == record.user_id).first())
    dept = (db.query(models.Department)
            .filter(models.Department.id == record.department_id,
                    models.Department.tenant_id == tenant_id).first())
    faculty = None
    if dept is not None:
        faculty = (db.query(models.Faculty)
                   .filter(models.Faculty.id == dept.faculty_id,
                           models.Faculty.tenant_id == tenant_id).first())
    case = (db.query(models.ResearchCase)
            .filter(models.ResearchCase.tenant_id == tenant_id,
                    models.ResearchCase.student_id == record.id,
                    models.ResearchCase.deleted_at.is_(None))
            .order_by(models.ResearchCase.created_at.desc()).first())
    supervisor_name = None
    if case is not None and case.supervisor_id:
        sup = (db.query(models.Supervisor)
               .filter(models.Supervisor.id == case.supervisor_id,
                       models.Supervisor.tenant_id == tenant_id).first())
        if sup is not None:
            sup_user = (db.query(models.User)
                        .filter(models.User.id == sup.user_id).first())
            supervisor_name = sup_user.full_name if sup_user else None
    order = stage_order_of(case) if case is not None else None
    return schemas.StudentRecordOut(
        id=record.id, user_id=record.user_id,
        name=account.full_name if account else None,
        email=account.email if account else None,
        registration_no=record.registration_no,
        department_id=record.department_id,
        department_name=dept.name if dept else None,
        faculty_id=dept.faculty_id if dept else None,
        faculty_name=faculty.name if faculty else None,
        semester=record.semester,
        program_level=case.program_level if case is not None else None,
        status=record.status,
        case_id=case.id if case is not None else None,
        case_ref=case.case_ref if case is not None else None,
        case_stage_order=order,
        case_stage_name=wf.get_stage(order).name if order else None,
        case_status=case.current_status if case is not None else None,
        supervisor_name=supervisor_name)


@router.get("/students", response_model=list[schemas.StudentRecordOut])
def list_students(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    # Records for already-complete profiles are backfilled first so the
    # list is real even for profiles filled before intake existed.
    intake_svc.backfill_tenant_records(db, user.tenant_id)
    db.commit()

    roles = set(user.roles)
    q = (db.query(models.ResearchStudent)
         .filter(models.ResearchStudent.tenant_id == user.tenant_id,
                 models.ResearchStudent.deleted_at.is_(None)))

    if roles & _TENANT_WIDE_ROLES:
        pass  # tenant-wide
    elif "hod" in roles or "dean" in roles:
        profile = intake_svc._profile_of(db, user.tenant_id, user.id)
        if "hod" in roles and profile is not None and profile.department_id:
            q = q.filter(
                models.ResearchStudent.department_id == profile.department_id)
        elif "dean" in roles and profile is not None and profile.faculty_id:
            dept_ids = [d.id for d in db.query(models.Department).filter(
                models.Department.tenant_id == user.tenant_id,
                models.Department.faculty_id == profile.faculty_id).all()]
            if not dept_ids:
                return []
            q = q.filter(models.ResearchStudent.department_id.in_(dept_ids))
        else:
            # Scope cannot be determined from the profile: empty, never
            # tenant-wide. Completing My Profile (faculty/department)
            # fixes it.
            return []
    elif roles & {"supervisor", "co_supervisor"}:
        student_ids: set[str] = set()
        if "supervisor" in roles:
            sup = (db.query(models.Supervisor)
                   .filter(models.Supervisor.tenant_id == user.tenant_id,
                           models.Supervisor.user_id == user.id).first())
            if sup is not None:
                student_ids |= {c.student_id for c in db.query(
                    models.ResearchCase).filter(
                    models.ResearchCase.tenant_id == user.tenant_id,
                    models.ResearchCase.supervisor_id == sup.id,
                    models.ResearchCase.deleted_at.is_(None)).all()}
        if "co_supervisor" in roles:
            co = (db.query(models.CoSupervisor)
                  .filter(models.CoSupervisor.tenant_id == user.tenant_id,
                          models.CoSupervisor.user_id == user.id).first())
            if co is not None:
                student_ids |= {c.student_id for c in db.query(
                    models.ResearchCase).filter(
                    models.ResearchCase.tenant_id == user.tenant_id,
                    models.ResearchCase.co_supervisor_id == co.id,
                    models.ResearchCase.deleted_at.is_(None)).all()}
        if not student_ids:
            return []
        q = q.filter(models.ResearchStudent.id.in_(student_ids))
    elif "student" in roles:
        q = q.filter(models.ResearchStudent.user_id == user.id)
    else:
        raise HTTPException(
            403, "Your role cannot list student records.")

    rows = q.order_by(models.ResearchStudent.registration_no).limit(500).all()
    return [_student_out(db, user.tenant_id, r) for r in rows]


@router.get("/supervisors",
            response_model=list[schemas.SupervisorDirectoryOut])
def list_supervisors(db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    """Supervisor + co-supervisor directory for assignment dropdowns.
    Authenticated roles only, own tenant only."""
    intake_svc.backfill_tenant_records(db, user.tenant_id)
    db.commit()

    out: list[schemas.SupervisorDirectoryOut] = []
    for kind, model in (("supervisor", models.Supervisor),
                        ("co_supervisor", models.CoSupervisor)):
        rows = (db.query(model)
                .filter(model.tenant_id == user.tenant_id,
                        model.deleted_at.is_(None)).all())
        for record in rows:
            account = (db.query(models.User)
                       .filter(models.User.id == record.user_id).first())
            out.append(schemas.SupervisorDirectoryOut(
                id=record.id, user_id=record.user_id,
                name=account.full_name if account else None,
                kind=kind, designation=record.designation,
                department_id=record.department_id,
                department_name=intake_svc._dept_name(
                    db, user.tenant_id, record.department_id)))
    out.sort(key=lambda r: (r.name or "").lower())
    return out
