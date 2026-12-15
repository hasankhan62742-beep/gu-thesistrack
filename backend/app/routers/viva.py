"""Viva scheduling, reschedule/cancel and result recording (wired live
12 Dec 2026).

Rules (default-deny, human-only decisions):
- Schedule/reschedule/cancel: coordinator, HoD, Dean, BASR Director,
  CoE staff or University/Super Admin, when the case is at the viva
  stages (20-22). Reschedule/cancel require a recorded reason.
- Panel members are real users (validated in-tenant) and/or named
  guests; both are stored and notified (users only).
- Result: coordinator/HoD/Dean/BASR Director/CoE/Admin records the
  human outcome once per schedule. Effects via the workflow engine:
  pass -> stage 25 (Final Thesis Approval, corrections stage skipped
  because none are required); pass_with_corrections -> stage 24;
  re_viva -> back to stage 21 (Viva Scheduling); fail -> closed
  (rejected) at stage 23. No mandatory gate is bypassed: a result can
  only be recorded for a case that reached the viva stages.
- The result is HMAC-sealed when SEAL_HMAC_KEY is configured
  (tamper-evidence, not a legal signature; see services/seal.py).
- Reads are scoped: staff see the tenant's vivas; student/supervisor/
  assigned examiner see vivas on cases they can access.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import (
    CurrentUser, assert_case_access, assert_same_tenant, get_current_user,
    has_permission, require_roles,
)
from ..database import get_db
from .. import models, schemas
from ..services import seal as seal_svc
from ..services.transitions import (
    apply_stage_move, case_party_user_ids, notify_users, stage_order_of,
)

router = APIRouter(prefix="/viva", tags=["viva"])

SCHEDULE_ROLES = ("coordinator", "hod", "dean", "basr_director",
                  "coe_staff", "university_admin", "super_admin")
RESULT_ROLES = SCHEDULE_ROLES
STAFF_ROLES = {"coordinator", "hod", "dean", "basr_director", "coe_staff",
               "oric_admin", "university_admin", "super_admin"}
VIVA_STAGE_MIN, VIVA_STAGE_MAX = 20, 22
PKT = ZoneInfo("Asia/Karachi")


def format_pkt(dt: datetime) -> str:
    """Human time for emails/notifications: always Pakistan time with
    AM/PM, never the stored UTC clock. Naive values are UTC (DB)."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(PKT).strftime("%d %b %Y, %I:%M %p PKT")
RESULT_EFFECTS = {  # outcome -> (to_order, new_status or None)
    "pass": (25, None),
    "pass_with_corrections": (24, None),
    "re_viva": (21, None),
    "fail": (23, "rejected"),
}


def _load_case(db: Session, user: CurrentUser, case_id: str) -> models.ResearchCase:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == case_id,
        models.ResearchCase.tenant_id == user.tenant_id,
        models.ResearchCase.deleted_at.is_(None)).first()
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def _load_viva(db: Session, user: CurrentUser, viva_id: str) -> models.VivaSchedule:
    v = db.query(models.VivaSchedule).filter(
        models.VivaSchedule.id == viva_id).first()
    if not v:
        raise HTTPException(404, "Viva schedule not found")
    assert_same_tenant(user, v.tenant_id)
    return v


def _ts(dt: datetime | None) -> str:
    """Stable timestamp string for sealing (naive = UTC, as stored)."""
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _panel(db: Session, tenant_id: str, v: models.VivaSchedule):
    try:
        raw = json.loads(v.committee or "[]")
    except (ValueError, TypeError):
        raw = []
    panel = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict):
            panel.append(schemas.VivaPanelMember(
                user_id=item.get("user_id"), name=item.get("name") or "Panel member",
                role=item.get("role")))
    return panel


def _result_out(db: Session, r: models.VivaResult) -> schemas.VivaResultOut:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == r.case_id).first()
    st = seal_svc.seal_status(db, r.tenant_id, "viva_result", r.id)
    return schemas.VivaResultOut(
        id=r.id, viva_id=r.viva_id, case_id=r.case_id,
        case_ref=case.case_ref if case else None,
        outcome=r.outcome, remarks=r.remarks,
        corrections_required=r.corrections_required,
        decided_at=r.decided_at, recorded_by=r.recorded_by,
        current_stage_order=stage_order_of(case) if case else None,
        current_status=case.current_status if case else None,
        seal_configured=st["configured"], sealed=st["sealed"],
        seal=st["seal"], sealed_at=st["sealed_at"])


def _viva_out(db: Session, v: models.VivaSchedule) -> schemas.VivaScheduleOut:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == v.case_id).first()
    student_name = registration_no = None
    if case:
        student = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.id == case.student_id).first()
        if student:
            registration_no = student.registration_no
            su = db.query(models.User).filter(
                models.User.id == student.user_id).first()
            student_name = su.full_name if su else None
    result = db.query(models.VivaResult).filter(
        models.VivaResult.viva_id == v.id,
        models.VivaResult.tenant_id == v.tenant_id).first()
    return schemas.VivaScheduleOut(
        id=v.id, case_id=v.case_id,
        case_ref=case.case_ref if case else None,
        case_title=case.title if case else None,
        student_name=student_name, registration_no=registration_no,
        scheduled_at=v.scheduled_at, venue=v.venue, mode=v.mode,
        panel=_panel(db, v.tenant_id, v), status=v.status,
        result=_result_out(db, result) if result else None)


def _notify_viva(db: Session, user: CurrentUser, case, v, *,
                 event_type: str, title: str, body: str) -> None:
    panel_ids = [p.user_id for p in _panel(db, case.tenant_id, v) if p.user_id]
    notify_users(db, tenant_id=case.tenant_id, case_id=case.id,
                 user_ids=case_party_user_ids(db, case) + panel_ids,
                 event_type=event_type, title=title, body=body,
                 exclude_user_id=user.id)


@router.get("/schedules", response_model=list[schemas.VivaScheduleOut])
def list_vivas(case_id: str | None = None, db: Session = Depends(get_db),
               user: CurrentUser = Depends(get_current_user)):
    q = db.query(models.VivaSchedule).filter(
        models.VivaSchedule.tenant_id == user.tenant_id)
    if case_id:
        q = q.filter(models.VivaSchedule.case_id == case_id)
    rows = q.order_by(models.VivaSchedule.scheduled_at.desc()).limit(200).all()
    out = []
    for v in rows:
        if STAFF_ROLES & set(user.roles) or has_permission(user, "cases:read"):
            out.append(_viva_out(db, v))
            continue
        case = db.query(models.ResearchCase).filter(
            models.ResearchCase.id == v.case_id).first()
        if not case:
            continue
        try:
            assert_case_access(user, case, db)
        except HTTPException:
            continue
        out.append(_viva_out(db, v))
    return out


@router.post("/schedules", response_model=schemas.VivaScheduleOut, status_code=201)
def schedule_viva(body: schemas.VivaScheduleCreate, db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_roles(*SCHEDULE_ROLES))):
    case = _load_case(db, user, body.case_id)
    order = stage_order_of(case)
    if case.current_status in ("rejected", "completed"):
        raise HTTPException(422, f"Case {case.case_ref} is {case.current_status}; "
                                 "a viva cannot be scheduled.")
    if not (VIVA_STAGE_MIN <= order <= VIVA_STAGE_MAX):
        raise HTTPException(422, (
            f"Case {case.case_ref} is at stage {order}; a viva is scheduled "
            f"at the viva stages ({VIVA_STAGE_MIN}-{VIVA_STAGE_MAX}), after "
            "external evaluation."))
    existing = db.query(models.VivaSchedule).filter(
        models.VivaSchedule.case_id == case.id,
        models.VivaSchedule.tenant_id == user.tenant_id,
        models.VivaSchedule.status == "scheduled").first()
    if existing:
        raise HTTPException(409, f"{case.case_ref} already has a scheduled "
                                 "viva. Reschedule or cancel it first.")
    panel = []
    for uid in body.panel_user_ids:
        member = db.query(models.User).filter(
            models.User.id == uid, models.User.tenant_id == user.tenant_id,
            models.User.is_active.is_(True),
            models.User.deleted_at.is_(None)).first()
        if not member:
            raise HTTPException(422, "panel_user_ids contains a user who is "
                                     "not an active member of this tenant.")
        panel.append({"user_id": member.id, "name": member.full_name,
                      "role": "panel"})
    for name in body.panel_names:
        name = name.strip()
        if name:
            panel.append({"user_id": None, "name": name[:255], "role": "panel"})
    v = models.VivaSchedule(
        tenant_id=user.tenant_id, case_id=case.id,
        scheduled_at=body.scheduled_at, venue=body.venue, mode=body.mode,
        committee=json.dumps(panel), status="scheduled")
    db.add(v)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="viva.scheduled", resource_type="research_case",
                resource_id=case.id,
                details=(f"Viva scheduled for {case.case_ref} at "
                         f"{body.scheduled_at.isoformat()} ({body.mode})"
                         + (f", {body.venue}" if body.venue else "")))
    _notify_viva(db, user, case, v, event_type="viva_scheduled",
                 title=f"Viva scheduled for {case.case_ref}",
                 body=(f"The viva voce for {case.case_ref} is scheduled for "
                       f"{format_pkt(body.scheduled_at)}"
                       + (f" at {body.venue}" if body.venue else "")
                       + f" ({body.mode})."))
    db.commit()
    db.refresh(v)
    return _viva_out(db, v)


@router.post("/schedules/{viva_id}/reschedule",
             response_model=schemas.VivaScheduleOut)
def reschedule_viva(viva_id: str, body: schemas.VivaRescheduleRequest,
                    db: Session = Depends(get_db),
                    user: CurrentUser = Depends(require_roles(*SCHEDULE_ROLES))):
    v = _load_viva(db, user, viva_id)
    if v.status != "scheduled":
        raise HTTPException(422, f"This viva is {v.status}; it cannot be rescheduled.")
    case = _load_case(db, user, v.case_id)
    old = v.scheduled_at
    v.scheduled_at = body.scheduled_at
    if body.venue is not None:
        v.venue = body.venue
    if body.mode is not None:
        v.mode = body.mode
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="viva.rescheduled", resource_type="research_case",
                resource_id=case.id,
                details=(f"Viva for {case.case_ref} moved from "
                         f"{_ts(old)} to {_ts(body.scheduled_at)}. "
                         f"Reason: {body.reason}"))
    _notify_viva(db, user, case, v, event_type="viva_rescheduled",
                 title=f"Viva rescheduled for {case.case_ref}",
                 body=(f"The viva for {case.case_ref} has moved to "
                       f"{format_pkt(body.scheduled_at)}. "
                       f"Reason: {body.reason}"))
    db.commit()
    db.refresh(v)
    return _viva_out(db, v)


@router.post("/schedules/{viva_id}/cancel",
             response_model=schemas.VivaScheduleOut)
def cancel_viva(viva_id: str, body: schemas.VivaCancelRequest,
                db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_roles(*SCHEDULE_ROLES))):
    v = _load_viva(db, user, viva_id)
    if v.status != "scheduled":
        raise HTTPException(422, f"This viva is {v.status}; it cannot be cancelled.")
    case = _load_case(db, user, v.case_id)
    v.status = "cancelled"
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="viva.cancelled", resource_type="research_case",
                resource_id=case.id,
                details=f"Viva for {case.case_ref} cancelled. Reason: {body.reason}")
    _notify_viva(db, user, case, v, event_type="viva_cancelled",
                 title=f"Viva cancelled for {case.case_ref}",
                 body=f"The viva for {case.case_ref} has been cancelled. Reason: {body.reason}")
    db.commit()
    db.refresh(v)
    return _viva_out(db, v)


@router.post("/schedules/{viva_id}/result", response_model=schemas.VivaResultOut,
             status_code=201)
def record_result(viva_id: str, body: schemas.VivaResultCreate,
                  db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_roles(*RESULT_ROLES))):
    v = _load_viva(db, user, viva_id)
    if v.status != "scheduled":
        raise HTTPException(422, f"This viva is {v.status}; a result can only "
                                 "be recorded for a scheduled viva.")
    existing = db.query(models.VivaResult).filter(
        models.VivaResult.viva_id == v.id,
        models.VivaResult.tenant_id == user.tenant_id).first()
    if existing:
        raise HTTPException(409, "A result has already been recorded for this viva.")
    case = _load_case(db, user, v.case_id)
    order = stage_order_of(case)
    if not (VIVA_STAGE_MIN <= order <= 23):
        raise HTTPException(422, (
            f"Case {case.case_ref} is at stage {order}; a viva result can "
            "only be recorded while the case is at the viva stages."))
    remarks = (body.remarks or "").strip() or None
    corrections = (body.corrections_required or "").strip() or None
    if body.outcome == "pass_with_corrections" and not corrections:
        raise HTTPException(422, "Pass with corrections requires the "
                                 "corrections to be recorded.")
    if body.outcome in ("re_viva", "fail") and not remarks:
        raise HTTPException(422, f"A {body.outcome.replace('_', ' ')} outcome "
                                 "requires remarks explaining why.")
    decided_at = datetime.now(timezone.utc)
    r = models.VivaResult(
        tenant_id=user.tenant_id, viva_id=v.id, case_id=case.id,
        outcome=body.outcome, remarks=remarks,
        corrections_required=corrections, decided_at=decided_at,
        recorded_by=user.id)
    db.add(r)
    db.flush()
    v.status = "held"
    seal_svc.seal_record(
        db, tenant_id=user.tenant_id, case=case, record_type="viva_result",
        record_id=r.id, outcome=r.outcome, maker=user.email,
        reference=case.case_ref, timestamp=_ts(decided_at),
        sealed_by=user.id)
    to_order, new_status = RESULT_EFFECTS[body.outcome]
    label = body.outcome.replace("_", " ")
    apply_stage_move(
        db, user, case, to_order=to_order, action="viva_result",
        reason=(f"Viva result: {label}."
                + (f" Corrections: {corrections}" if corrections else "")
                + (f" Remarks: {remarks}" if remarks else "")),
        new_status=new_status, email=False)
    write_audit(db, tenant_id=user.tenant_id, actor=user,
                action="viva.result", resource_type="research_case",
                resource_id=case.id,
                details=f"Viva result {body.outcome} for {case.case_ref} recorded by {user.email}")
    _notify_viva(db, user, case, v, event_type="viva_result_recorded",
                 title=f"Viva result for {case.case_ref}: {label}",
                 body=(f"The viva result for {case.case_ref} is: {label}."
                       + (f" Corrections: {corrections}" if corrections else "")
                       + (f" Remarks: {remarks}" if remarks else "")))
    db.commit()
    db.refresh(r)
    return _result_out(db, r)


@router.get("/results/{result_id}/verify-seal",
            response_model=schemas.SealVerifyOut)
def verify_result_seal(result_id: str, db: Session = Depends(get_db),
                       user: CurrentUser = Depends(require_roles(*STAFF_ROLES))):
    r = db.query(models.VivaResult).filter(
        models.VivaResult.id == result_id).first()
    if not r:
        raise HTTPException(404, "Viva result not found")
    assert_same_tenant(user, r.tenant_id)
    case = _load_case(db, user, r.case_id)
    recorder = db.query(models.User).filter(
        models.User.id == r.recorded_by).first()
    return seal_svc.verify_seal(
        db, tenant_id=user.tenant_id, case=case, record_type="viva_result",
        record_id=r.id, outcome=r.outcome,
        maker=recorder.email if recorder else r.recorded_by,
        reference=case.case_ref, timestamp=_ts(r.decided_at))
