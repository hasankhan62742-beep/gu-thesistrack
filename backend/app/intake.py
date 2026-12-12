"""Intake: research records created from self-built profiles.

A self-signed-up account is only a user + profile. The workflow engine
works on ResearchStudent / Supervisor / CoSupervisor records, so this
module bridges the two:

* student role + complete profile (registration number, faculty,
  department, semester) -> ResearchStudent record linked by user_id,
  kept in sync on every profile save;
* supervisor / co_supervisor role + designation + department ->
  Supervisor / CoSupervisor record linked by user_id.

Sync is idempotent and runs on profile save, on GET /intake/me, before
a student creates a case, and as a backfill before the Students list
(so profiles completed before intake existed still produce records).
The caller owns the commit, except where noted. Registration-number
conflicts raise 422 on the owner's own sync and are skipped (logged)
during tenant backfill — one bad profile never breaks the list.
"""
from __future__ import annotations

import logging

from fastapi import HTTPException
from sqlalchemy.orm import Session

from . import models, schemas
from .audit import write_audit
from .auth import CurrentUser
from .services.transitions import CLOSED_STATUSES

logger = logging.getLogger(__name__)

# (profile attribute, human label) — labels are shown verbatim in the UI.
STUDENT_REQUIRED = (
    ("registration_number", "registration number"),
    ("faculty_id", "faculty"),
    ("department_id", "department"),
    ("semester", "semester"),
)
SUPERVISOR_REQUIRED = (
    ("designation", "designation"),
    ("department_id", "department"),
)


def _missing(profile: models.UserProfile | None,
             required: tuple[tuple[str, str], ...]) -> list[str]:
    if profile is None:
        return [label for _, label in required]
    return [label for attr, label in required
            if not getattr(profile, attr, None)]


def _profile_of(db: Session, tenant_id: str,
                user_id: str) -> models.UserProfile | None:
    return (db.query(models.UserProfile)
            .filter(models.UserProfile.tenant_id == tenant_id,
                    models.UserProfile.user_id == user_id,
                    models.UserProfile.deleted_at.is_(None))
            .first())


def _dept_name(db: Session, tenant_id: str,
               department_id: str | None) -> str | None:
    if not department_id:
        return None
    dept = (db.query(models.Department)
            .filter(models.Department.id == department_id,
                    models.Department.tenant_id == tenant_id)
            .first())
    return dept.name if dept else None


def active_case_for(db: Session, tenant_id: str,
                    student_record_id: str) -> models.ResearchCase | None:
    """The student's ACTIVE case (not rejected/completed), if any."""
    return (db.query(models.ResearchCase)
            .filter(models.ResearchCase.tenant_id == tenant_id,
                    models.ResearchCase.student_id == student_record_id,
                    models.ResearchCase.deleted_at.is_(None),
                    models.ResearchCase.current_status.notin_(
                        list(CLOSED_STATUSES)))
            .order_by(models.ResearchCase.created_at.desc())
            .first())


def sync_student_record(db: Session, *, tenant_id: str, user_id: str,
                        email: str | None,
                        profile: models.UserProfile | None,
                        raise_on_conflict: bool = True,
                        ) -> models.ResearchStudent | None:
    """Create-or-update the ResearchStudent record from a complete
    profile. Returns None (creating nothing) when the profile is
    incomplete. Caller commits."""
    if _missing(profile, STUDENT_REQUIRED):
        return None
    assert profile is not None
    reg = (profile.registration_number or "").strip()
    clash = (db.query(models.ResearchStudent)
             .filter(models.ResearchStudent.tenant_id == tenant_id,
                     models.ResearchStudent.registration_no == reg,
                     models.ResearchStudent.user_id != user_id,
                     models.ResearchStudent.deleted_at.is_(None))
             .first())
    if clash is not None:
        msg = (f"Registration number {reg} is already registered to "
               "another student record in this university. Check the "
               "number in My Profile, or ask the admin to correct it.")
        if raise_on_conflict:
            raise HTTPException(422, msg)
        logger.warning("Intake backfill skipped user %s: %s", user_id, msg)
        return None
    record = (db.query(models.ResearchStudent)
              .filter(models.ResearchStudent.tenant_id == tenant_id,
                      models.ResearchStudent.user_id == user_id,
                      models.ResearchStudent.deleted_at.is_(None))
              .first())
    created = record is None
    if created:
        record = models.ResearchStudent(
            tenant_id=tenant_id, user_id=user_id, registration_no=reg,
            department_id=profile.department_id, semester=profile.semester,
            status="active")
        db.add(record)
        db.flush()
        write_audit(db, tenant_id=tenant_id, action="student_record.created",
                    resource_type="research_student", resource_id=record.id,
                    actor_email=email,
                    details=f"Student record created from profile ({reg}).")
    else:
        record.registration_no = reg
        record.department_id = profile.department_id
        record.semester = profile.semester
        db.add(record)
    return record


def sync_supervisor_records(db: Session, *, tenant_id: str, user_id: str,
                            email: str | None, roles: list[str],
                            profile: models.UserProfile | None,
                            ) -> dict[str, object]:
    """Create-or-update Supervisor / CoSupervisor records for the roles
    held, from a profile with designation + department. Caller commits.
    Returns {kind: record} for the kinds that now exist."""
    out: dict[str, object] = {}
    if _missing(profile, SUPERVISOR_REQUIRED):
        return out
    assert profile is not None
    designation = (profile.designation or "").strip() or None
    if "supervisor" in roles:
        record = (db.query(models.Supervisor)
                  .filter(models.Supervisor.tenant_id == tenant_id,
                          models.Supervisor.user_id == user_id,
                          models.Supervisor.deleted_at.is_(None))
                  .first())
        if record is None:
            record = models.Supervisor(
                tenant_id=tenant_id, user_id=user_id,
                department_id=profile.department_id,
                designation=designation)
            db.add(record)
            db.flush()
            write_audit(db, tenant_id=tenant_id,
                        action="supervisor_record.created",
                        resource_type="supervisor", resource_id=record.id,
                        actor_email=email,
                        details="Supervisor record created from profile.")
        else:
            record.department_id = profile.department_id
            record.designation = designation
            db.add(record)
        out["supervisor"] = record
    if "co_supervisor" in roles:
        record = (db.query(models.CoSupervisor)
                  .filter(models.CoSupervisor.tenant_id == tenant_id,
                          models.CoSupervisor.user_id == user_id,
                          models.CoSupervisor.deleted_at.is_(None))
                  .first())
        if record is None:
            record = models.CoSupervisor(
                tenant_id=tenant_id, user_id=user_id,
                department_id=profile.department_id,
                designation=designation)
            db.add(record)
            db.flush()
            write_audit(db, tenant_id=tenant_id,
                        action="supervisor_record.created",
                        resource_type="co_supervisor", resource_id=record.id,
                        actor_email=email,
                        details="Co-supervisor record created from profile.")
        else:
            record.department_id = profile.department_id
            record.designation = designation
            db.add(record)
        out["co_supervisor"] = record
    return out


def sync_records(db: Session, user: CurrentUser,
                 profile: models.UserProfile | None = None,
                 ) -> None:
    """Sync every record the caller's roles entitle them to. Caller
    commits. Used on profile save / intake status / case creation."""
    if profile is None:
        profile = _profile_of(db, user.tenant_id, user.id)
    if "student" in user.roles:
        sync_student_record(db, tenant_id=user.tenant_id, user_id=user.id,
                            email=user.email, profile=profile)
    if {"supervisor", "co_supervisor"} & set(user.roles):
        sync_supervisor_records(db, tenant_id=user.tenant_id,
                                user_id=user.id, email=user.email,
                                roles=user.roles, profile=profile)


def backfill_tenant_records(db: Session, tenant_id: str) -> None:
    """Create records for every tenant user whose profile is already
    complete (e.g. filled in before intake existed). Caller commits.
    Role membership comes from user_roles — never from the client."""
    rows = (db.query(models.User, models.Role.name)
            .join(models.UserRole,
                  models.UserRole.user_id == models.User.id)
            .join(models.Role, models.Role.id == models.UserRole.role_id)
            .filter(models.User.tenant_id == tenant_id,
                    models.User.is_active.is_(True),
                    models.Role.name.in_(
                        ["student", "supervisor", "co_supervisor"]))
            .all())
    roles_by_user: dict[str, tuple[models.User, list[str]]] = {}
    for user_row, role_name in rows:
        entry = roles_by_user.setdefault(user_row.id, (user_row, []))
        entry[1].append(role_name)
    for user_row, role_names in roles_by_user.values():
        profile = _profile_of(db, tenant_id, user_row.id)
        if profile is None:
            continue
        if "student" in role_names:
            sync_student_record(db, tenant_id=tenant_id,
                                user_id=user_row.id, email=user_row.email,
                                profile=profile, raise_on_conflict=False)
        if {"supervisor", "co_supervisor"} & set(role_names):
            sync_supervisor_records(db, tenant_id=tenant_id,
                                    user_id=user_row.id,
                                    email=user_row.email, roles=role_names,
                                    profile=profile)


def intake_status(db: Session, user: CurrentUser) -> schemas.IntakeStatusOut:
    """Sync (idempotent) then report exactly where intake stands."""
    profile = _profile_of(db, user.tenant_id, user.id)
    sync_records(db, user, profile)
    db.commit()

    student_out = None
    if "student" in user.roles:
        missing = _missing(profile, STUDENT_REQUIRED)
        record = (db.query(models.ResearchStudent)
                  .filter(models.ResearchStudent.tenant_id == user.tenant_id,
                          models.ResearchStudent.user_id == user.id,
                          models.ResearchStudent.deleted_at.is_(None))
                  .first())
        active = (active_case_for(db, user.tenant_id, record.id)
                  if record else None)
        student_out = schemas.StudentIntakeOut(
            profile_complete=not missing,
            missing_fields=missing,
            record_id=record.id if record else None,
            registration_no=record.registration_no if record else None,
            department_id=(record.department_id if record
                           else (profile.department_id if profile else None)),
            department_name=_dept_name(
                db, user.tenant_id,
                record.department_id if record
                else (profile.department_id if profile else None)),
            semester=(record.semester if record
                      else (profile.semester if profile else None)),
            active_case_id=active.id if active else None,
            active_case_ref=active.case_ref if active else None)

    supervisor_out = None
    if {"supervisor", "co_supervisor"} & set(user.roles):
        missing = _missing(profile, SUPERVISOR_REQUIRED)
        record = None
        kind = None
        if "supervisor" in user.roles:
            record = (db.query(models.Supervisor)
                      .filter(models.Supervisor.tenant_id == user.tenant_id,
                              models.Supervisor.user_id == user.id,
                              models.Supervisor.deleted_at.is_(None))
                      .first())
            kind = "supervisor" if record else None
        if record is None and "co_supervisor" in user.roles:
            record = (db.query(models.CoSupervisor)
                      .filter(models.CoSupervisor.tenant_id == user.tenant_id,
                              models.CoSupervisor.user_id == user.id,
                              models.CoSupervisor.deleted_at.is_(None))
                      .first())
            kind = "co_supervisor" if record else None
        supervisor_out = schemas.SupervisorIntakeOut(
            profile_complete=not missing,
            missing_fields=missing,
            record_id=record.id if record else None,
            kind=kind,
            designation=(record.designation if record
                         else (profile.designation if profile else None)),
            department_id=(record.department_id if record
                           else (profile.department_id if profile else None)),
            department_name=_dept_name(
                db, user.tenant_id,
                record.department_id if record
                else (profile.department_id if profile else None)))

    return schemas.IntakeStatusOut(roles=user.roles, student=student_out,
                                   supervisor=supervisor_out)
