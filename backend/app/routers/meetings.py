"""Supervision meetings: list (tenant-scoped, role-scoped), create, get, update.

Meetings are recorded by the supervising supervisor (or a coordinator /
admin). Students see meetings for their own cases; other staff see
their tenant's meetings.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import (
    CurrentUser, get_current_user, has_permission, resolve_student_id,
    resolve_supervisor_id,
)
from ..database import get_db

router = APIRouter(prefix="/supervision-meetings", tags=["supervision-meetings"])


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


def _out(m: models.SupervisionMeeting) -> schemas.SupervisionMeetingOut:
    return schemas.SupervisionMeetingOut(
        id=m.id, case_id=m.case_id, supervisor_id=m.supervisor_id,
        meeting_date=m.meeting_date, mode=m.mode, notes=m.notes,
        next_action=m.next_action)


def _get_case(db: Session, user: CurrentUser, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(models.ResearchCase.id == case_id).first()
    if not case:
        raise HTTPException(404, "Case not found")
    if case.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    visible = _visible_case_ids(db, user)
    if visible is not None and case.id not in visible:
        raise HTTPException(403, "You may not access meetings for this case")
    return case


@router.get("", response_model=list[schemas.SupervisionMeetingOut])
def list_meetings(case_id: str | None = Query(None), page: int = Query(1, ge=1),
                  page_size: int = Query(20, ge=1, le=100),
                  db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    q = db.query(models.SupervisionMeeting).filter(models.SupervisionMeeting.tenant_id == user.tenant_id)
    if case_id:
        _get_case(db, user, case_id)
        q = q.filter(models.SupervisionMeeting.case_id == case_id)
    else:
        visible = _visible_case_ids(db, user)
        if visible is not None:
            q = q.filter(models.SupervisionMeeting.case_id.in_(visible)) if visible else q.filter(False)
    rows = q.order_by(models.SupervisionMeeting.meeting_date.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return [_out(m) for m in rows]


@router.get("/{meeting_id}", response_model=schemas.SupervisionMeetingOut)
def get_meeting(meeting_id: str, db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user)):
    m = db.query(models.SupervisionMeeting).filter(models.SupervisionMeeting.id == meeting_id).first()
    if not m:
        raise HTTPException(404, "Supervision meeting not found")
    _get_case(db, user, m.case_id)
    return _out(m)


@router.post("", response_model=schemas.SupervisionMeetingOut, status_code=201)
def create_meeting(body: schemas.SupervisionMeetingCreate, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(get_current_user)):
    if not (has_permission(user, "meetings:record") or has_permission(user, "cases:manage")
            or "university_admin" in user.roles or "super_admin" in user.roles):
        raise HTTPException(403, "Only a supervisor, coordinator or admin may record a meeting")
    case = _get_case(db, user, body.case_id)
    if "supervisor" in user.roles and "coordinator" not in user.roles and "university_admin" not in user.roles:
        sup_id = resolve_supervisor_id(db, user)
        if case.supervisor_id != sup_id:
            raise HTTPException(403, "Supervisors may record meetings only for their own cases")
        supervisor_id = sup_id
    else:
        supervisor_id = case.supervisor_id or resolve_supervisor_id(db, user) or ""
        if not supervisor_id:
            raise HTTPException(400, "Case has no supervisor assigned")
    m = models.SupervisionMeeting(tenant_id=user.tenant_id, case_id=case.id,
                                  supervisor_id=supervisor_id, meeting_date=body.meeting_date,
                                  mode=body.mode, notes=body.notes, next_action=body.next_action)
    db.add(m); db.commit(); db.refresh(m)
    return _out(m)


@router.patch("/{meeting_id}", response_model=schemas.SupervisionMeetingOut)
def update_meeting(meeting_id: str, body: schemas.SupervisionMeetingUpdate,
                   db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    m = db.query(models.SupervisionMeeting).filter(models.SupervisionMeeting.id == meeting_id).first()
    if not m:
        raise HTTPException(404, "Supervision meeting not found")
    if m.tenant_id != user.tenant_id:
        raise HTTPException(403, "Cross-tenant access denied")
    if not (has_permission(user, "meetings:record") or has_permission(user, "cases:manage")
            or "university_admin" in user.roles or "super_admin" in user.roles):
        raise HTTPException(403, "Only a supervisor, coordinator or admin may update a meeting")
    if "supervisor" in user.roles and "coordinator" not in user.roles \
            and "university_admin" not in user.roles and "super_admin" not in user.roles:
        case = db.query(models.ResearchCase).filter(
            models.ResearchCase.id == m.case_id).first()
        if not case or case.supervisor_id != resolve_supervisor_id(db, user):
            raise HTTPException(403, "Supervisors may update meetings only for their own cases")
    if body.notes is not None:
        m.notes = body.notes
    if body.next_action is not None:
        m.next_action = body.next_action
    if body.mode is not None:
        m.mode = body.mode
    db.commit(); db.refresh(m)
    return _out(m)
