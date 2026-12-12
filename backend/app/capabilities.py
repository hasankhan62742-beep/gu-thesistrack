"""Per-record capability computation (Borrow #4).

Pattern: DocManS ``apps/api/src/permissions/proposal-capability-v1.ts``
+ ``packages/permissions`` (MIT, "DocManS contributors") — pattern
adapted, not copied. DocManS computes, for a given record + actor,
``allowedActions`` + ``blockedActions`` with reasons, and the frontend
renders controls from that response instead of guessing from the role.
We do the same, computed from our existing permission map
(``auth.ROLE_PERMISSIONS``) + case assignment + workflow state.

Dimensions checked per action (DocManS's 7-dimension thinking, as a
checklist, not their engine): role permission -> tenant scope ->
relationship (student owns / supervisor assigned / examiner assigned)
-> workflow state -> conflict (e.g. a supervisor cannot examine their
own student's thesis). Fail closed: anything unresolved is blocked
with a reason, never silently allowed.

Explicit conflict rule (from the comparison report §5/§6): a supervisor
may NOT submit an evaluation for a case they supervise — that is an
examiner action, and self-examination is a conflict. Likewise a
student may never evaluate or decide on any case.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from . import models
from .auth import (
    CurrentUser, has_permission, resolve_student_id, resolve_supervisor_id,
)
from .services import workflow as wf
from .services.transitions import (
    BASR_STAGE_ORDERS, check_transition, stage_order_of,
)

# Workflow states in which a student may still submit material.
SUBMITTABLE_STATUSES = {"not_started", "in_progress", "revision_requested"}
# Workflow states in which a BASR decision may be recorded.
DECIDABLE_STATUSES = {"submitted", "under_review"}


def _action(action: str, allowed: bool, reason: str | None = None) -> dict:
    return {"action": action, "allowed": allowed, "reason": reason}


def _is_examiner_assigned(db: Session, user: CurrentUser, case: models.ResearchCase) -> bool:
    return (
        db.query(models.ExaminerAssignment)
        .filter(models.ExaminerAssignment.case_id == case.id,
                models.ExaminerAssignment.examiner_user_id == user.id,
                models.ExaminerAssignment.status == "assigned")
        .first()
        is not None
    )


def _is_case_supervisor(db: Session, user: CurrentUser, case: models.ResearchCase) -> bool:
    sid = resolve_supervisor_id(db, user)
    return bool(sid and case.supervisor_id and sid == case.supervisor_id)


def compute_case_capabilities(db: Session, user: CurrentUser,
                              case: models.ResearchCase) -> dict:
    """Allowed/blocked actions for ``user`` on ``case``.

    Assumes the caller already checked tenant scoping (assert_same_tenant
    or the router's case lookup); this function decides *what* the user
    may do, not *whether* they may see the case at all.
    """
    is_student = "student" in user.roles
    is_examiner = "external_examiner" in user.roles
    own_case = False
    if is_student:
        sid = user.student_id or resolve_student_id(db, user)
        own_case = bool(sid and case.student_id == sid)
    assigned_supervisor = _is_case_supervisor(db, user, case)
    assigned_examiner = _is_examiner_assigned(db, user, case) if is_examiner else False
    # view_case mirrors the enforcement in assert_case_access (auth.py):
    # students see only their own cases, examiners only assigned cases;
    # everyone else who reaches this endpoint may view the case. (Note:
    # "cases:read_own" / "cases:read_assigned" are NOT tenant-wide read
    # permissions — treating them as such would let any student view any
    # case. The relationship check above is what scopes them.)
    can_view = True
    view_reason = None
    if is_student and not own_case:
        can_view = False
        view_reason = "Students may access only their own cases."
    elif is_examiner and not assigned_examiner:
        can_view = False
        view_reason = "Examiner not assigned to this case."

    actions: list[dict] = []

    # view_case — any relationship that grants visibility.
    actions.append(_action("view_case", can_view, view_reason))

    # submit_synopsis — the owning student, while the case is still open.
    if is_student and not own_case:
        actions.append(_action("submit_synopsis", False, "This is not your case."))
    elif is_student:
        ok = case.current_status in SUBMITTABLE_STATUSES
        actions.append(_action(
            "submit_synopsis", ok,
            None if ok else f"Case is '{case.current_status}'; submissions are closed in this state.",
        ))
    else:
        actions.append(_action("submit_synopsis", False, "Only the owning student submits a synopsis."))

    # upload_document — owning student, assigned supervisor, or staff with
    # a document permission.
    if is_student:
        actions.append(_action(
            "upload_document", own_case and has_permission(user, "documents:upload_own"),
            None if (own_case and has_permission(user, "documents:upload_own"))
            else "Only the owning student may upload documents for this case.",
        ))
    elif assigned_supervisor or has_permission(user, "documents:read") or has_permission(user, "cases:manage"):
        actions.append(_action("upload_document", True))
    else:
        actions.append(_action("upload_document", False, "You are not assigned to this case."))

    # review_case — assigned supervisor, HOD, coordinator, admin.
    if assigned_supervisor or has_permission(user, "cases:review") or has_permission(user, "cases:manage"):
        actions.append(_action("review_case", True))
    else:
        actions.append(_action("review_case", False, "Only the assigned supervisor or a reviewing officer may review this case."))

    # record_meeting — assigned supervisor only (plus staff with progress:manage).
    if assigned_supervisor or has_permission(user, "progress:manage"):
        actions.append(_action("record_meeting", True))
    else:
        actions.append(_action("record_meeting", False, "Only the assigned supervisor records supervision meetings."))

    # submit_evaluation — assigned examiner ONLY, with the conflict check:
    # a supervisor of this case (or its student) can never examine it.
    if is_student and own_case:
        actions.append(_action("submit_evaluation", False, "Conflict of interest: you are the student on this case."))
    elif _is_case_supervisor(db, user, case):
        actions.append(_action("submit_evaluation", False, "Conflict of interest: you supervise this case and cannot examine it."))
    elif is_examiner and assigned_examiner:
        actions.append(_action("submit_evaluation", True))
    elif is_examiner:
        actions.append(_action("submit_evaluation", False, "You are not assigned as an examiner for this case."))
    else:
        actions.append(_action("submit_evaluation", False, "Only an assigned external examiner submits an evaluation."))

    # record_basr_decision — BASR Director (basr:decide) or University
    # Admin (already permitted before this wiring; kept), only while
    # the case sits in a BASR stage (8-10) submitted or under review.
    stage_order = stage_order_of(case)
    can_decide = has_permission(user, "basr:decide") or bool(
        {"university_admin", "super_admin"} & set(user.roles))
    if not can_decide:
        actions.append(_action("record_basr_decision", False, "Only the BASR Director records BASR decisions."))
    elif stage_order not in BASR_STAGE_ORDERS or case.current_status not in DECIDABLE_STATUSES:
        actions.append(_action(
            "record_basr_decision", False,
            f"Case is at stage {stage_order} ('{case.current_status}'); BASR decisions are recorded only while a case is submitted or under review in BASR stages 8-10.",
        ))
    else:
        actions.append(_action("record_basr_decision", True))

    # advance_stage / return_stage — computed with the SAME enforcement
    # function the transition endpoint uses (owner role + relationship
    # + required documents + BASR gate), so reasons always match.
    ok_adv, why_adv, _ = check_transition(
        db, user, case, "advance", stage_order + 1, None, False)
    actions.append(_action("advance_stage", ok_adv, None if ok_adv else why_adv))
    if stage_order > 1:
        ok_ret, why_ret, _ = check_transition(
            db, user, case, "return", stage_order - 1,
            "capability probe", False)
    else:
        ok_ret, why_ret = False, "This case is at the first stage; there is nowhere to return to."
    actions.append(_action("return_stage", ok_ret, None if ok_ret else why_ret))

    # add_comment — anyone who may view the case may comment on it.
    actions.append(_action(
        "add_comment", can_view,
        None if can_view else "You do not have access to this case."))

    allowed = [a["action"] for a in actions if a["allowed"]]
    blocked = [{"action": a["action"], "reason": a["reason"]}
               for a in actions if not a["allowed"]]
    return {
        "case_id": case.id,
        "case_ref": case.case_ref,
        "current_status": case.current_status,
        "current_stage_order": stage_order_of(case),
        "current_stage_name": wf.get_stage(stage_order_of(case)).name,
        "allowedActions": allowed,
        "blockedActions": blocked,
        "actions": actions,
    }


def compute_basr_decision_capabilities(db: Session, user: CurrentUser,
                                       decision: models.BasrDecision) -> dict:
    """Capabilities on one BASR decision record.

    A decision is itself immutable (audit trigger, borrow #3): there is
    no edit/delete action. What varies per actor is whether they may
    record a *further* decision on the same case, and whether they may
    view the decision at all. The case-level computation is reused so
    the workflow-state rule stays in exactly one place.
    """
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == decision.case_id).first()
    actions: list[dict] = []
    if case is None:
        actions.append(_action("view_decision", False, "The decision's case no longer exists."))
        actions.append(_action("record_basr_decision", False, "The decision's case no longer exists."))
    else:
        case_caps = compute_case_capabilities(db, user, case)
        by_action = {a["action"]: a for a in case_caps["actions"]}
        view = by_action["view_case"]
        actions.append(_action("view_decision", view["allowed"], view["reason"]))
        decide = by_action["record_basr_decision"]
        actions.append(_action("record_basr_decision", decide["allowed"], decide["reason"]))
    allowed = [a["action"] for a in actions if a["allowed"]]
    blocked = [{"action": a["action"], "reason": a["reason"]}
               for a in actions if not a["allowed"]]
    return {
        "decision_id": decision.id,
        "case_id": decision.case_id,
        "decision_type": decision.decision_type,
        "allowedActions": allowed,
        "blockedActions": blocked,
        "actions": actions,
    }
