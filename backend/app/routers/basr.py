"""BASR workspace: queue, meetings, decisions. Decisions are recorded
by humans only — the system never auto-approves or auto-rejects a case.

Recording a decision (wired live 12 Dec 2026):
- Roles: basr_director (basr:decide) and university_admin/super_admin
  (admin was already permitted before this wiring and is kept).
- The case must sit in a BASR stage (8-10) submitted or under review.
- The reference number is generated server-side (GU-BASR/<year>/<seq>);
  decision_maker comes from the JWT, never the request body.
- Effects: approved / approved_with_conditions -> stage 11;
  revision_required -> stage 4 (Synopsis Preparation) with
  revision_requested status; deferred -> stays queued under review;
  rejected -> closed (rejected status). Every outcome writes stage
  history + audit and notifies student + supervisor in-app.

Capabilities (borrow #4): GET /decisions/{id} returns the decision
with its capability response, and GET /decisions/{id}/capabilities
returns the capabilities alone. A decision record itself is immutable,
so the capability set is view + record-a-further-decision.
"""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import (
    CurrentUser, assert_case_access, assert_same_tenant, get_current_user,
    has_permission, require_roles,
)
from ..capabilities import compute_basr_decision_capabilities
from ..database import get_db
from .. import models, schemas
from ..services import seal as seal_svc
from ..services import workflow as wf
from ..services.transitions import (
    BASR_STAGE_ORDERS, DECIDABLE_STATUSES, apply_stage_move,
    notify_case_parties, stage_order_of,
)

router = APIRouter(prefix="/basr", tags=["basr"])

DECISION_TYPES = ("approved", "approved_with_conditions",
                  "revision_required", "deferred", "rejected")
_QUEUE_ROLES = ("basr_director", "university_admin", "super_admin",
                "coordinator")
_DECIDE_ROLES = ("basr_director", "university_admin", "super_admin")


def _assert_decision_read(db: Session, user: CurrentUser, d: models.BasrDecision) -> None:
    """BASR decisions: basr:read holders, or users with access to the
    underlying case (audit H2). Students/examiners of other cases: 403."""
    if has_permission(user, "basr:read") or (
            {"university_admin", "super_admin", "coordinator"} & set(user.roles)):
        return
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == d.case_id).first()
    if not case:
        raise HTTPException(403, "You do not have access to this decision")
    assert_case_access(user, case, db)


def _seal_fields(db: Session, d: models.BasrDecision) -> dict:
    st = seal_svc.seal_status(db, d.tenant_id, "basr_decision", d.id)
    return {"seal_configured": st["configured"], "sealed": st["sealed"],
            "seal": st["seal"], "sealed_at": st["sealed_at"]}


def _decision_out(db: Session, d: models.BasrDecision) -> schemas.BasrDecisionOut:
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == d.case_id).first()
    meeting_ref = None
    if d.meeting_id:
        meeting = db.query(models.BasrMeeting).filter(
            models.BasrMeeting.id == d.meeting_id).first()
        meeting_ref = meeting.meeting_ref if meeting else None
    return schemas.BasrDecisionOut(
        id=d.id, case_id=d.case_id,
        case_ref=case.case_ref if case else None,
        meeting_id=d.meeting_id, meeting_ref=meeting_ref,
        agenda_item_id=d.agenda_item_id, decision_type=d.decision_type,
        decision_date=d.decision_date, approval_ref=d.approval_ref,
        decision_maker=d.decision_maker, remarks=d.remarks,
        conditions=getattr(d, "conditions", None),
        current_stage_order=stage_order_of(case) if case else None,
        current_status=case.current_status if case else None,
        **_seal_fields(db, d))


@router.get("/queue", response_model=list[schemas.BasrQueueItemOut])
def basr_queue(db: Session = Depends(get_db),
               user: CurrentUser = Depends(require_roles(*_QUEUE_ROLES))):
    """Real pending cases: BASR stages 8-10, submitted or under review."""
    rows = db.query(models.ResearchCase).filter(
        models.ResearchCase.tenant_id == user.tenant_id,
        models.ResearchCase.deleted_at.is_(None),
        models.ResearchCase.current_stage_order.in_(sorted(BASR_STAGE_ORDERS)),
        models.ResearchCase.current_status.in_(sorted(DECIDABLE_STATUSES)),
    ).order_by(models.ResearchCase.stage_entered_at.asc()).all()
    now = datetime.now(timezone.utc)
    out = []
    for r in rows:
        student = db.query(models.ResearchStudent).filter(
            models.ResearchStudent.id == r.student_id).first()
        student_name = registration_no = department_name = None
        if student:
            registration_no = student.registration_no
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
        entered = r.stage_entered_at or r.created_at
        days = 0
        if entered:
            if entered.tzinfo is None:
                entered = entered.replace(tzinfo=timezone.utc)
            days = max(0, (now - entered).days)
        order = stage_order_of(r)
        out.append(schemas.BasrQueueItemOut(
            id=r.id, case_ref=r.case_ref, title=r.title,
            status=r.current_status, current_stage_order=order,
            current_stage_name=wf.get_stage(order).name,
            student_name=student_name, registration_no=registration_no,
            supervisor_name=supervisor_name,
            department_name=department_name,
            stage_entered_at=r.stage_entered_at, days_pending=days,
            previous_decisions=db.query(models.BasrDecision).filter(
                models.BasrDecision.case_id == r.id,
                models.BasrDecision.tenant_id == user.tenant_id).count()))
    return out


@router.get("/decisions", response_model=list[schemas.BasrDecisionOut])
def list_decisions(db: Session = Depends(get_db),
                   user: CurrentUser = Depends(get_current_user)):
    """Decisions on record, scoped: BASR/admin/coordinator see the
    tenant's; everyone else only decisions on cases they can access."""
    q = db.query(models.BasrDecision).filter(
        models.BasrDecision.tenant_id == user.tenant_id)
    staff = has_permission(user, "basr:read") or bool(
        {"university_admin", "super_admin", "coordinator"} & set(user.roles))
    rows = q.order_by(models.BasrDecision.created_at.desc()).limit(200).all()
    if not staff:
        visible = []
        for d in rows:
            case = db.query(models.ResearchCase).filter(
                models.ResearchCase.id == d.case_id).first()
            if not case:
                continue
            try:
                assert_case_access(user, case, db)
            except HTTPException:
                continue
            visible.append(d)
        rows = visible
    return [_decision_out(db, d) for d in rows]


def _next_approval_ref(db: Session, tenant_id: str, year: int) -> str:
    prefix = f"GU-BASR/{year}/"
    count = db.query(models.BasrDecision).filter(
        models.BasrDecision.tenant_id == tenant_id,
        models.BasrDecision.approval_ref.like(prefix + "%")).count()
    seq = count + 1
    while db.query(models.BasrDecision).filter(
            models.BasrDecision.tenant_id == tenant_id,
            models.BasrDecision.approval_ref == f"{prefix}{seq:03d}").first():
        seq += 1
    return f"{prefix}{seq:03d}"


@router.post("/decisions", response_model=schemas.BasrDecisionOut,
             status_code=201)
def record_decision(body: schemas.BasrDecisionCreate,
                    db: Session = Depends(get_db),
                    user: CurrentUser = Depends(require_roles(*_DECIDE_ROLES))):
    if body.decision_type not in DECISION_TYPES:
        raise HTTPException(422, "Invalid decision type")
    # Referenced rows must exist in the caller's tenant (audit M3), and
    # attribution comes from the token, never caller-supplied text.
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == body.case_id,
        models.ResearchCase.tenant_id == user.tenant_id,
        models.ResearchCase.deleted_at.is_(None)).first()
    if not case:
        raise HTTPException(422, "case_id does not exist in this tenant")
    order = stage_order_of(case)
    if order not in BASR_STAGE_ORDERS or case.current_status not in DECIDABLE_STATUSES:
        raise HTTPException(422, (
            f"Case {case.case_ref} is at stage {order} "
            f"('{case.current_status}'); a BASR decision can only be "
            "recorded while a case is submitted or under review in "
            "BASR stages 8-10."))
    remarks = (body.remarks or "").strip() or None
    conditions = (body.conditions or "").strip() or None
    if body.decision_type == "approved_with_conditions" and not conditions:
        raise HTTPException(422, "Approved with conditions requires the "
                                 "conditions to be recorded.")
    if body.decision_type in ("revision_required", "deferred", "rejected") \
            and not remarks:
        raise HTTPException(422, f"A {body.decision_type.replace('_', ' ')} "
                                 "decision requires remarks explaining why.")
    if body.agenda_item_id:
        agenda = db.query(models.BasrAgendaItem).filter(
            models.BasrAgendaItem.id == body.agenda_item_id,
            models.BasrAgendaItem.tenant_id == user.tenant_id,
            models.BasrAgendaItem.case_id == body.case_id).first()
        if not agenda:
            raise HTTPException(422, "agenda_item_id does not exist for this case in this tenant")
    if body.meeting_id:
        meeting = db.query(models.BasrMeeting).filter(
            models.BasrMeeting.id == body.meeting_id,
            models.BasrMeeting.tenant_id == user.tenant_id).first()
        if not meeting:
            raise HTTPException(422, "meeting_id does not exist in this tenant")
    decision_date = body.decision_date or date.today()
    approval_ref = _next_approval_ref(db, user.tenant_id, decision_date.year)
    d = models.BasrDecision(
        tenant_id=user.tenant_id, agenda_item_id=body.agenda_item_id,
        case_id=body.case_id, meeting_id=body.meeting_id,
        decision_type=body.decision_type, decision_date=decision_date,
        approval_ref=approval_ref, decision_maker=user.email,
        remarks=remarks, conditions=conditions)
    db.add(d)
    db.flush()
    # HMAC tamper-evidence seal (only when SEAL_HMAC_KEY is set;
    # otherwise no seal row and the UI says so honestly).
    seal_svc.seal_record(
        db, tenant_id=user.tenant_id, case=case,
        record_type="basr_decision", record_id=d.id,
        outcome=d.decision_type, maker=user.email,
        reference=approval_ref, timestamp=decision_date.isoformat(),
        sealed_by=user.id)
    case.basr_ref = approval_ref
    label = body.decision_type.replace("_", " ")
    # Workflow effects (human decision only — never auto).
    if body.decision_type in ("approved", "approved_with_conditions"):
        apply_stage_move(
            db, user, case, to_order=11, action="basr_decision",
            reason=(f"BASR decision {label} ({approval_ref})."
                    + (f" Conditions: {conditions}" if conditions else "")
                    + (f" Remarks: {remarks}" if remarks else "")), email=False)
    elif body.decision_type == "revision_required":
        apply_stage_move(
            db, user, case, to_order=4, action="basr_decision",
            reason=f"BASR decision revision required ({approval_ref}). {remarks}",
            new_status="revision_requested", email=False)
    elif body.decision_type == "deferred":
        # Stays in the queue, under review, with the reason on record.
        apply_stage_move(
            db, user, case, to_order=max(order, 9), action="basr_decision",
            reason=f"BASR decision deferred ({approval_ref}). {remarks}",
            new_status="under_review", email=False)
    else:  # rejected — closed
        apply_stage_move(
            db, user, case, to_order=10, action="basr_decision",
            reason=f"BASR decision rejected ({approval_ref}). {remarks}",
            new_status="rejected", email=False)
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="basr.decision", resource_type="research_case",
        resource_id=body.case_id,
        details=(f"BASR decision {body.decision_type} ({approval_ref}) "
                 f"by {user.email} on {case.case_ref}"
                 + (f". Conditions: {conditions}" if conditions else "")
                 + (f". Remarks: {remarks}" if remarks else ""))))
    notify_case_parties(
        db, case, event_type="basr_decision_recorded",
        title=f"BASR decision for {case.case_ref}: {label}",
        body=(f"The Board of Advanced Studies & Research recorded a "
              f"decision on {case.case_ref}: {label} ({approval_ref})."
              + (f" Conditions: {conditions}" if conditions else "")
              + (f" Remarks: {remarks}" if remarks else "")),
        exclude_user_id=user.id)
    db.commit()
    db.refresh(d)
    db.refresh(case)
    return _decision_out(db, d)


@router.get("/decisions/{decision_id}")
def get_decision(decision_id: str, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    d = db.query(models.BasrDecision).filter(models.BasrDecision.id == decision_id).first()
    if not d:
        raise HTTPException(404, "Decision not found")
    assert_same_tenant(user, d.tenant_id)
    _assert_decision_read(db, user, d)
    caps = compute_basr_decision_capabilities(db, user, d)
    out = _decision_out(db, d).model_dump(mode="json")
    out["capabilities"] = caps
    return out


@router.get("/decisions/{decision_id}/capabilities",
            response_model=schemas.BasrDecisionCapabilitiesOut)
def get_decision_capabilities(decision_id: str, db: Session = Depends(get_db),
                              user: CurrentUser = Depends(get_current_user)):
    d = db.query(models.BasrDecision).filter(models.BasrDecision.id == decision_id).first()
    if not d:
        raise HTTPException(404, "Decision not found")
    assert_same_tenant(user, d.tenant_id)
    _assert_decision_read(db, user, d)
    return compute_basr_decision_capabilities(db, user, d)


@router.get("/meetings")
def list_meetings(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_roles(*_QUEUE_ROLES))):
    rows = db.query(models.BasrMeeting).filter(models.BasrMeeting.tenant_id == user.tenant_id).all()
    return [{"id": r.id, "meeting_ref": r.meeting_ref, "meeting_date": str(r.meeting_date), "status": r.status} for r in rows]


@router.get("/decisions/{decision_id}/verify-seal",
            response_model=schemas.SealVerifyOut)
def verify_decision_seal(decision_id: str, db: Session = Depends(get_db),
                         user: CurrentUser = Depends(require_roles(
                             "basr_director", "coordinator", "hod", "dean",
                             "coe_staff", "university_admin", "super_admin"))):
    """Recompute the decision's HMAC seal (staff only). Tamper-evidence,
    not a legal signature."""
    d = db.query(models.BasrDecision).filter(
        models.BasrDecision.id == decision_id).first()
    if not d:
        raise HTTPException(404, "Decision not found")
    assert_same_tenant(user, d.tenant_id)
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == d.case_id).first()
    return seal_svc.verify_seal(
        db, tenant_id=user.tenant_id, case=case,
        record_type="basr_decision", record_id=d.id,
        outcome=d.decision_type, maker=d.decision_maker,
        reference=d.approval_ref, timestamp=d.decision_date.isoformat())


# --- meetings + agenda (real records) ----------------------------------------
def _meeting_out(db: Session, m: models.BasrMeeting) -> schemas.BasrMeetingOut:
    agenda = []
    for item in db.query(models.BasrAgendaItem).filter(
            models.BasrAgendaItem.meeting_id == m.id,
            models.BasrAgendaItem.tenant_id == m.tenant_id).order_by(
            models.BasrAgendaItem.agenda_no).all():
        case = db.query(models.ResearchCase).filter(
            models.ResearchCase.id == item.case_id).first()
        agenda.append({
            "id": item.id, "case_id": item.case_id,
            "case_ref": case.case_ref if case else None,
            "case_title": case.title if case else None,
            "agenda_no": item.agenda_no, "item_type": item.item_type,
            "status": item.status})
    return schemas.BasrMeetingOut(
        id=m.id, meeting_ref=m.meeting_ref, meeting_date=m.meeting_date,
        venue=m.venue, chairperson=m.chairperson, status=m.status,
        agenda=agenda)


@router.get("/meetings/full", response_model=list[schemas.BasrMeetingOut])
def list_meetings_full(db: Session = Depends(get_db),
                       user: CurrentUser = Depends(require_roles(*_QUEUE_ROLES))):
    rows = (db.query(models.BasrMeeting)
            .filter(models.BasrMeeting.tenant_id == user.tenant_id)
            .order_by(models.BasrMeeting.meeting_date.desc()).all())
    return [_meeting_out(db, m) for m in rows]


@router.post("/meetings", response_model=schemas.BasrMeetingOut, status_code=201)
def create_meeting(body: schemas.BasrMeetingCreate, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(require_roles(*_DECIDE_ROLES))):
    count = db.query(models.BasrMeeting).filter(
        models.BasrMeeting.tenant_id == user.tenant_id).count()
    ref = f"GU-BASR-MTG/{body.meeting_date.year}/{count + 1:03d}"
    while db.query(models.BasrMeeting).filter(
            models.BasrMeeting.tenant_id == user.tenant_id,
            models.BasrMeeting.meeting_ref == ref).first():
        count += 1
        ref = f"GU-BASR-MTG/{body.meeting_date.year}/{count + 1:03d}"
    m = models.BasrMeeting(
        tenant_id=user.tenant_id, meeting_ref=ref,
        meeting_date=body.meeting_date, venue=body.venue,
        chairperson=body.chairperson, status="scheduled")
    db.add(m)
    db.flush()
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="basr.meeting_created", resource_type="basr_meeting",
        resource_id=m.id,
        details=f"BASR meeting {ref} scheduled for {body.meeting_date} by {user.email}"))
    db.commit()
    db.refresh(m)
    return _meeting_out(db, m)


@router.post("/meetings/{meeting_id}/agenda",
             response_model=schemas.BasrMeetingOut, status_code=201)
def add_agenda_item(meeting_id: str, body: schemas.BasrAgendaCreate,
                    db: Session = Depends(get_db),
                    user: CurrentUser = Depends(require_roles(*_DECIDE_ROLES))):
    m = db.query(models.BasrMeeting).filter(
        models.BasrMeeting.id == meeting_id).first()
    if not m:
        raise HTTPException(404, "Meeting not found")
    assert_same_tenant(user, m.tenant_id)
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == body.case_id,
        models.ResearchCase.tenant_id == user.tenant_id,
        models.ResearchCase.deleted_at.is_(None)).first()
    if not case:
        raise HTTPException(422, "case_id does not exist in this tenant")
    existing = db.query(models.BasrAgendaItem).filter(
        models.BasrAgendaItem.meeting_id == m.id,
        models.BasrAgendaItem.case_id == case.id).first()
    if existing:
        raise HTTPException(409, f"{case.case_ref} is already on this agenda.")
    agenda_no = db.query(models.BasrAgendaItem).filter(
        models.BasrAgendaItem.meeting_id == m.id).count() + 1
    item = models.BasrAgendaItem(
        tenant_id=user.tenant_id, meeting_id=m.id, case_id=case.id,
        agenda_no=agenda_no, item_type=body.item_type, status="pending")
    db.add(item)
    db.flush()
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="basr.agenda_added", resource_type="basr_meeting",
        resource_id=m.id,
        details=f"{case.case_ref} added to {m.meeting_ref} agenda as item {agenda_no}"))
    db.commit()
    db.refresh(m)
    return _meeting_out(db, m)


@router.patch("/meetings/{meeting_id}", response_model=schemas.BasrMeetingOut)
def update_meeting(meeting_id: str, status: str, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(require_roles(*_DECIDE_ROLES))):
    if status not in ("scheduled", "held", "cancelled"):
        raise HTTPException(422, "Status must be scheduled, held or cancelled.")
    m = db.query(models.BasrMeeting).filter(
        models.BasrMeeting.id == meeting_id).first()
    if not m:
        raise HTTPException(404, "Meeting not found")
    assert_same_tenant(user, m.tenant_id)
    m.status = status
    db.add(models.AuditLog(
        tenant_id=user.tenant_id, actor_id=user.id, actor_email=user.email,
        action="basr.meeting_status", resource_type="basr_meeting",
        resource_id=m.id,
        details=f"BASR meeting {m.meeting_ref} marked {status} by {user.email}"))
    db.commit()
    db.refresh(m)
    return _meeting_out(db, m)
