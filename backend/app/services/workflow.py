"""Configurable 28-stage thesis workflow engine.

Default stages follow the master spec (registration -> completed).
They are a *configurable default*, not a declaration of any university's
officially approved sequence: admins may reorder/rename/disable stages
via the workflow configuration (WorkflowStage rows). Transition rules
are validated here, never only in the frontend.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

STAGE_STATUSES = [
    "not_started", "in_progress", "submitted", "under_review",
    "changes_requested", "resubmitted", "approved", "rejected",
    "on_hold", "overdue", "completed",
]


@dataclass(frozen=True)
class StageDef:
    order: int
    name: str
    sla_days: int
    owner_role: str
    escalation_role: str
    required_documents: tuple[str, ...] = ()
    description: str = ""


DEFAULT_STAGES: list[StageDef] = [
    StageDef(1, "Student Registration", 7, "coordinator", "hod", ()),
    StageDef(2, "Research Topic Submission", 14, "student", "supervisor", ("topic_proposal",)),
    StageDef(3, "Supervisor Assignment", 10, "hod", "dean", ()),
    StageDef(4, "Synopsis Preparation", 30, "student", "supervisor", ("synopsis",)),
    StageDef(5, "Supervisor Review", 14, "supervisor", "hod", ()),
    StageDef(6, "Departmental Committee Review", 14, "hod", "dean", ()),
    StageDef(7, "Departmental Recommendation", 7, "hod", "dean", ("recommendation_letter",)),
    StageDef(8, "BASR Submission", 7, "coordinator", "basr_director", ("synopsis",)),
    StageDef(9, "BASR Review", 21, "basr_director", "basr_director", ()),
    StageDef(10, "BASR Approval / Revision / Rejection", 30, "basr_director", "university_admin", ("basr_decision",)),
    StageDef(11, "Research Progress Monitoring", 90, "student", "supervisor", ("progress_report",)),
    StageDef(12, "Progress Review", 14, "supervisor", "hod", ()),
    StageDef(13, "Thesis Draft Submission", 30, "student", "supervisor", ("thesis_draft",)),
    StageDef(14, "Supervisor Review (Thesis)", 21, "supervisor", "hod", ()),
    StageDef(15, "Thesis Compliance Verification", 14, "coordinator", "hod", ("thesis_draft",)),
    StageDef(16, "Research Integrity Review", 14, "coordinator", "basr_director", ("similarity_report",)),
    StageDef(17, "Final Thesis Submission", 7, "student", "supervisor", ("thesis_final",)),
    StageDef(18, "Examiner Nomination", 14, "hod", "basr_director", ()),
    StageDef(19, "Examiner Assignment", 15, "basr_director", "university_admin", ()),
    StageDef(20, "External Evaluation", 45, "external_examiner", "basr_director", ("evaluation_report",)),
    StageDef(21, "Viva Voce Scheduling", 21, "coordinator", "hod", ()),
    StageDef(22, "Viva Examination", 7, "coe_staff", "basr_director", ()),
    StageDef(23, "Viva Decision", 7, "basr_director", "university_admin", ("viva_result",)),
    StageDef(24, "Corrections and Revisions", 30, "student", "supervisor", ("corrected_thesis",)),
    StageDef(25, "Final Thesis Approval", 14, "supervisor", "hod", ()),
    StageDef(26, "Repository Submission", 7, "coordinator", "university_admin", ("thesis_final",)),
    StageDef(27, "Degree Processing", 14, "coe_staff", "university_admin", ()),
    StageDef(28, "Completed", 0, "coe_staff", "university_admin", ()),
]

# Demo 9-stage condensed view (matches the earlier demo artifact) maps
# onto the 28-stage engine: 1,4-5,8-10,17,19-20,21-23,27-28.
DEMO_STAGE_MAP = {1: 1, 2: 5, 3: 8, 4: 10, 5: 17, 6: 19, 7: 20, 8: 21, 9: 27}


def get_stage(order: int, stages: list[StageDef] | None = None) -> StageDef:
    stages = stages or DEFAULT_STAGES
    for s in stages:
        if s.order == order:
            return s
    raise ValueError(f"No workflow stage with order {order}")


def allowed_next_orders(current_order: int, stages: list[StageDef] | None = None) -> list[int]:
    """Forward-only by one stage, plus staying put. Returns/rejections are
    handled by validate_transition with an explicit action."""
    stages = stages or DEFAULT_STAGES
    max_order = max(s.order for s in stages)
    if current_order >= max_order:
        return []
    return [current_order + 1]


def validate_transition(current_order: int, target_order: int, action: str,
                        actor_role: str, stages: list[StageDef] | None = None,
                        has_required_docs: bool = True,
                        authorized_override: bool = False) -> tuple[bool, str]:
    """Return (ok, reason). Never allow skipping a mandatory approval
    stage without an explicit authorized override (which must be audited
    by the caller)."""
    stages = stages or DEFAULT_STAGES
    try:
        current = get_stage(current_order, stages)
        target = get_stage(target_order, stages)
    except ValueError as exc:
        return False, str(exc)
    if action == "advance":
        if target_order != current_order + 1:
            return False, f"Cannot jump from stage {current_order} to {target_order}; advance one stage at a time."
        if current.required_documents and not has_required_docs and not authorized_override:
            return False, f"Stage '{current.name}' requires documents: {', '.join(current.required_documents)}."
        if actor_role not in (current.owner_role, "university_admin", "super_admin") and not authorized_override:
            return False, f"Only the stage owner ({current.owner_role}) may advance this stage."
        return True, "Transition allowed."
    if action == "return":
        if target_order >= current_order:
            return False, "A return must move to an earlier stage."
        return True, "Return allowed."
    if action in ("reject", "hold", "resume"):
        return True, f"{action} allowed (audited)."
    return False, f"Unknown action '{action}'."


def compute_deadline(start: date, sla_days: int) -> date:
    return start + timedelta(days=sla_days)


def days_in_stage(start: date, today: date | None = None) -> int:
    today = today or date.today()
    return max(0, (today - start).days)


def is_overdue(start: date, sla_days: int, today: date | None = None) -> bool:
    return days_in_stage(start, today) > sla_days


def overdue_days(start: date, sla_days: int, today: date | None = None) -> int:
    return max(0, days_in_stage(start, today) - sla_days)


def escalation_level(start: date, sla_days: int, today: date | None = None) -> int:
    """0 = on track, 1 = owner notified, 2 = escalation officer, 3 = senior office."""
    od = overdue_days(start, sla_days, today)
    if od == 0:
        return 0
    if od <= 3:
        return 1
    if od <= 7:
        return 2
    return 3


def escalation_recipient(stage: StageDef, level: int) -> str:
    if level <= 1:
        return stage.owner_role
    if level == 2:
        return stage.escalation_role
    return "university_admin"


def progress_percent(current_order: int, stages: list[StageDef] | None = None) -> int:
    stages = stages or DEFAULT_STAGES
    total = len(stages)
    return round(((current_order - 1) / total) * 100)


def stage_status(start: date, sla_days: int, completed: bool = False,
                 on_hold: bool = False, today: date | None = None) -> str:
    if completed:
        return "completed"
    if on_hold:
        return "on_hold"
    if is_overdue(start, sla_days, today):
        return "overdue"
    return "in_progress"
