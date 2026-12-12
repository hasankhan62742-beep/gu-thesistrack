"""Stage-transition enforcement + BASR decision effects.

Single place for the rules the transition endpoint, the BASR decision
endpoint and the capabilities computation all share, so the UI's
allowed/blocked reasons can never drift from what the API enforces.

Rules (default-deny, audit-hardening preserved):
- Advance moves exactly one stage forward; skips are rejected.
- Only the current stage's owner role may advance it, with relationship
  scoping (student = own case, supervisor/co-supervisor = assigned,
  examiner = assigned). A Dean may act on HoD-owned stages
  (escalation role). University/Super Admin may only act via an
  explicit override with a recorded reason (audited).
- The BASR gate (stage 10 -> 11) can NEVER be crossed by a generic
  advance: only a recorded human BASR decision moves a case past it.
- Required documents for the current stage must exist (where the
  document system has a category to verify against) unless an
  authorised override with reason is used.
- Returns move to an earlier stage and always need a reason; crossing
  back over the BASR gate needs BASR Director / admin override.
- Every transition writes case_stage_history + audit_logs and notifies
  the student and supervisor in-app (real rows).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from .. import models
from ..auth import CurrentUser, resolve_student_id, resolve_supervisor_id
from . import workflow as wf

BASR_STAGE_ORDERS = {8, 9, 10}
BASR_GATE_ORDER = 10  # advancing FROM here requires a BASR decision
DECIDABLE_STATUSES = {"submitted", "under_review"}
CLOSED_STATUSES = {"rejected", "completed"}
ADMIN_ROLES = {"university_admin", "super_admin"}

# Workflow required-document keys -> verifiable evidence. Keys with no
# document category in the upload system (topic_proposal,
# recommendation_letter) cannot be verified yet and do not hard-block;
# the rest must exist on the case. Accepted submissions count as
# evidence for their kind; a submitted examiner evaluation satisfies
# evaluation_report and a recorded viva result satisfies viva_result.
_DOC_CATEGORY = {
    "synopsis": "synopsis",
    "thesis_draft": "thesis",
    "thesis_final": "thesis",
    "corrected_thesis": "thesis",
    "similarity_report": "similarity_report",
}


def stage_order_of(case: models.ResearchCase) -> int:
    order = getattr(case, "current_stage_order", None) or 1
    return min(28, max(1, int(order)))


def status_for_stage(order: int) -> str:
    if order >= 28:
        return "completed"
    if order == 8:
        return "submitted"
    if order in (9, 10):
        return "under_review"
    return "in_progress"


def is_own_student(db: Session, user: CurrentUser, case) -> bool:
    if "student" not in user.roles:
        return False
    sid = user.student_id or resolve_student_id(db, user)
    return bool(sid and case.student_id == sid)


def is_assigned_supervisor(db: Session, user: CurrentUser, case) -> bool:
    if "supervisor" in user.roles:
        sup_id = resolve_supervisor_id(db, user)
        if sup_id and case.supervisor_id == sup_id:
            return True
    if "co_supervisor" in user.roles and case.co_supervisor_id:
        row = db.query(models.CoSupervisor).filter(
            models.CoSupervisor.user_id == user.id,
            models.CoSupervisor.tenant_id == user.tenant_id).first()
        if row and row.id == case.co_supervisor_id:
            return True
    return False


def is_assigned_examiner(db: Session, user: CurrentUser, case) -> bool:
    if "external_examiner" not in user.roles:
        return False
    return db.query(models.ExaminerAssignment).filter(
        models.ExaminerAssignment.case_id == case.id,
        models.ExaminerAssignment.examiner_user_id == user.id,
        models.ExaminerAssignment.status == "assigned").first() is not None


def actor_can_act_on_stage(db: Session, user: CurrentUser, case,
                           stage: wf.StageDef) -> tuple[bool, str | None]:
    """Owner-role + relationship check for acting on `stage`."""
    owner = stage.owner_role
    roles = set(user.roles)
    # Dean acts on HoD-owned stages (documented escalation).
    effective = roles | ({"hod"} if "dean" in roles else set())
    if owner not in effective:
        return False, (f"Stage {stage.order} ({stage.name}) is owned by "
                       f"{owner}; only that role may move this case.")
    if owner == "student" and not is_own_student(db, user, case):
        return False, "Only the owning student may move this case at this stage."
    if owner == "supervisor" and not is_assigned_supervisor(db, user, case):
        return False, "Only the assigned supervisor (or co-supervisor) may move this case at this stage."
    if owner == "external_examiner" and not is_assigned_examiner(db, user, case):
        return False, "Only an examiner assigned to this case may move it at this stage."
    return True, None


def missing_required_docs(db: Session, case, stage: wf.StageDef) -> list[str]:
    missing: list[str] = []
    for key in stage.required_documents:
        if key == "progress_report":
            exists = db.query(models.ProgressReport).filter(
                models.ProgressReport.case_id == case.id,
                models.ProgressReport.tenant_id == case.tenant_id).first()
            if not exists:
                missing.append(key)
        elif key == "basr_decision":
            exists = db.query(models.BasrDecision).filter(
                models.BasrDecision.case_id == case.id,
                models.BasrDecision.tenant_id == case.tenant_id,
                models.BasrDecision.decision_type.in_(
                    ["approved", "approved_with_conditions"])).first()
            if not exists:
                missing.append(key)
        elif key == "evaluation_report":
            exists = db.query(models.EvaluationReport).filter(
                models.EvaluationReport.case_id == case.id,
                models.EvaluationReport.tenant_id == case.tenant_id,
                models.EvaluationReport.status == "submitted").first()
            if not exists:
                missing.append(key)
        elif key == "viva_result":
            exists = db.query(models.VivaResult).filter(
                models.VivaResult.case_id == case.id,
                models.VivaResult.tenant_id == case.tenant_id).first()
            if not exists:
                missing.append(key)
        elif key in _DOC_CATEGORY:
            exists = db.query(models.ThesisDocument).filter(
                models.ThesisDocument.case_id == case.id,
                models.ThesisDocument.tenant_id == case.tenant_id,
                models.ThesisDocument.category == _DOC_CATEGORY[key],
                models.ThesisDocument.deleted_at.is_(None)).first()
            if not exists:
                # An ACCEPTED submission of the matching kind is
                # evidence too (submissions wiring, 12 Dec 2026).
                if key == "synopsis":
                    exists = db.query(models.SynopsisSubmission).filter(
                        models.SynopsisSubmission.case_id == case.id,
                        models.SynopsisSubmission.tenant_id == case.tenant_id,
                        models.SynopsisSubmission.status == "accepted").first()
                else:
                    kinds = {"thesis_draft": "draft",
                             "thesis_final": "final",
                             "corrected_thesis": "corrected"}
                    exists = db.query(models.ThesisSubmission).filter(
                        models.ThesisSubmission.case_id == case.id,
                        models.ThesisSubmission.tenant_id == case.tenant_id,
                        models.ThesisSubmission.submission_type == kinds.get(key, key),
                        models.ThesisSubmission.status == "accepted").first()
            if not exists:
                missing.append(key)
        # Unverifiable keys (no upload category yet) never hard-block.
    return missing


def check_transition(db: Session, user: CurrentUser, case, action: str,
                     target_order: int | None, reason: str | None,
                     override: bool) -> tuple[bool, str, int]:
    """(allowed, message, http_status_if_denied)."""
    current = stage_order_of(case)
    stage = wf.get_stage(current)
    is_admin = bool(ADMIN_ROLES & set(user.roles))
    if override and not is_admin:
        return False, "Only a University Admin may use an override.", 403
    if override and not (reason and reason.strip()):
        return False, "An override requires a recorded reason.", 422
    if case.current_status in CLOSED_STATUSES:
        return False, f"This case is {case.current_status}; no further transitions are possible.", 422
    if case.current_status == "on_hold" and action == "advance":
        return False, "This case is on hold; resume it before advancing.", 422

    if action == "advance":
        target = target_order if target_order is not None else current + 1
        if current >= 28:
            return False, "This case is at the final stage.", 422
        if target != current + 1:
            return False, (f"Cannot jump from stage {current} to {target}; "
                           "advance one stage at a time."), 422
        if current == BASR_GATE_ORDER:
            return False, ("The BASR gate cannot be crossed by advancing: "
                           "a human BASR decision must be recorded in the "
                           "BASR workspace."), 422
        if not override:
            ok, why = actor_can_act_on_stage(db, user, case, stage)
            if not ok:
                return False, why, 403
            missing = missing_required_docs(db, case, stage)
            if missing:
                return False, (f"Stage '{stage.name}' requires documents "
                               f"first: {', '.join(missing)}. Upload them, "
                               "or a University Admin may override with a "
                               "recorded reason."), 422
        return True, "Transition allowed.", 200

    if action == "return":
        if target_order is None:
            return False, "Choose the stage to return this case to.", 422
        if not (reason and reason.strip()):
            return False, "A return requires a reason, recorded in the case history.", 422
        if target_order >= current or target_order < 1:
            return False, "A return must move to an earlier stage.", 422
        crosses_basr_gate = current > BASR_GATE_ORDER >= target_order
        if crosses_basr_gate and not (override or "basr_director" in user.roles):
            return False, ("Returning a case back over the BASR gate "
                           "requires the BASR Director or an admin "
                           "override with a recorded reason."), 403
        if not override:
            ok, _ = actor_can_act_on_stage(db, user, case, stage)
            reviewer = bool({"hod", "dean", "coordinator", "basr_director",
                             "coe_staff"} & set(user.roles))
            if not (ok or reviewer):
                return False, ("Only the stage owner or a reviewing "
                               "officer may return this case."), 403
            if "student" in user.roles and not (
                    set(user.roles) - {"student"}):
                return False, "Students cannot return their own case.", 403
        return True, "Return allowed.", 200

    return False, f"Unknown action '{action}'. Use 'advance' or 'return'.", 422


def notify_case_parties(db: Session, case, *, event_type: str, title: str,
                        body: str, exclude_user_id: str | None = None) -> int:
    """Real in-app notification rows for the student + supervisor."""
    user_ids: list[str] = []
    student = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == case.student_id,
        models.ResearchStudent.tenant_id == case.tenant_id).first()
    if student and student.user_id:
        user_ids.append(student.user_id)
    if case.supervisor_id:
        sup = db.query(models.Supervisor).filter(
            models.Supervisor.id == case.supervisor_id,
            models.Supervisor.tenant_id == case.tenant_id).first()
        if sup and sup.user_id:
            user_ids.append(sup.user_id)
    created = 0
    for uid in dict.fromkeys(user_ids):
        if uid == exclude_user_id:
            continue
        db.add(models.Notification(
            tenant_id=case.tenant_id, user_id=uid, case_id=case.id,
            event_type=event_type, channel="in_app", title=title,
            body=body, status="sent"))
        created += 1
    return created


def apply_stage_move(db: Session, user: CurrentUser, case, *,
                     to_order: int, action: str, reason: str | None,
                     override: bool = False,
                     new_status: str | None = None) -> models.CaseStageHistory:
    """Mutate the case to `to_order` + history + audit + notifications.

    Caller commits. Progress is derived from the stored stage.
    """
    from_order = stage_order_of(case)
    case.current_stage_order = to_order
    case.stage_entered_at = datetime.now(timezone.utc)
    case.current_status = new_status or status_for_stage(to_order)
    case.progress_percent = 100 if to_order >= 28 else wf.progress_percent(to_order)
    history = models.CaseStageHistory(
        tenant_id=case.tenant_id, case_id=case.id,
        from_stage_order=from_order, to_stage_order=to_order,
        action=action, actor_id=user.id, actor_email=user.email,
        reason=(reason or "").strip() or None, is_override=override)
    db.add(history)
    from_name = wf.get_stage(from_order).name
    to_name = wf.get_stage(to_order).name
    db.add(models.AuditLog(
        tenant_id=case.tenant_id, actor_id=user.id, actor_email=user.email,
        action=f"case.{action}", resource_type="research_case",
        resource_id=case.id,
        details=(f"Case {case.case_ref}: stage {from_order} ({from_name}) "
                 f"-> {to_order} ({to_name}) via {action}"
                 + (" [ADMIN OVERRIDE]" if override else "")
                 + (f". Reason: {reason.strip()}" if reason and reason.strip() else ""))))
    notify_case_parties(
        db, case, event_type="case_stage_changed",
        title=f"{case.case_ref}: now at stage {to_order} — {to_name}",
        body=(f"Your case {case.case_ref} moved from stage {from_order} "
              f"({from_name}) to stage {to_order} ({to_name})."
              + (f" Reason: {reason.strip()}" if reason and reason.strip() else "")),
        exclude_user_id=user.id)
    db.flush()
    return history


def case_party_user_ids(db: Session, case) -> list[str]:
    """Student + supervisor + co-supervisor + assigned examiners."""
    user_ids: list[str] = []
    student = db.query(models.ResearchStudent).filter(
        models.ResearchStudent.id == case.student_id,
        models.ResearchStudent.tenant_id == case.tenant_id).first()
    if student and student.user_id:
        user_ids.append(student.user_id)
    if case.supervisor_id:
        sup = db.query(models.Supervisor).filter(
            models.Supervisor.id == case.supervisor_id,
            models.Supervisor.tenant_id == case.tenant_id).first()
        if sup and sup.user_id:
            user_ids.append(sup.user_id)
    if case.co_supervisor_id:
        co = db.query(models.CoSupervisor).filter(
            models.CoSupervisor.id == case.co_supervisor_id,
            models.CoSupervisor.tenant_id == case.tenant_id).first()
        if co and co.user_id:
            user_ids.append(co.user_id)
    for a in db.query(models.ExaminerAssignment).filter(
            models.ExaminerAssignment.case_id == case.id,
            models.ExaminerAssignment.tenant_id == case.tenant_id,
            models.ExaminerAssignment.status == "assigned").all():
        if a.examiner_user_id:
            user_ids.append(a.examiner_user_id)
    return list(dict.fromkeys(user_ids))


def notify_users(db: Session, *, tenant_id: str, case_id: str | None,
                 user_ids: list[str], event_type: str, title: str,
                 body: str, exclude_user_id: str | None = None) -> int:
    """Real in-app notification rows for specific users (deduped)."""
    created = 0
    for uid in dict.fromkeys(user_ids):
        if not uid or uid == exclude_user_id:
            continue
        db.add(models.Notification(
            tenant_id=tenant_id, user_id=uid, case_id=case_id,
            event_type=event_type, channel="in_app", title=title,
            body=body, status="sent"))
        created += 1
    return created
