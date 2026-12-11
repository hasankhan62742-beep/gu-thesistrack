"""Workflow engine: 28 stages, transition validation, deadlines, escalation."""
from datetime import date
from app.services import workflow as wf


def test_default_workflow_has_28_stages():
    assert len(wf.DEFAULT_STAGES) == 28
    assert wf.DEFAULT_STAGES[0].name == "Student Registration"
    assert wf.DEFAULT_STAGES[-1].name == "Completed"
    orders = [s.order for s in wf.DEFAULT_STAGES]
    assert orders == list(range(1, 29))


def test_advance_one_stage_allowed_for_owner():
    ok, _ = wf.validate_transition(4, 5, "advance", actor_role="student")
    assert ok


def test_cannot_skip_stages():
    ok, reason = wf.validate_transition(4, 7, "advance", actor_role="student")
    assert not ok and "jump" in reason.lower()


def test_cannot_advance_without_required_documents():
    ok, reason = wf.validate_transition(4, 5, "advance", actor_role="student",
                                        has_required_docs=False)
    assert not ok and "synopsis" in reason.lower()


def test_wrong_role_cannot_advance():
    ok, _ = wf.validate_transition(5, 6, "advance", actor_role="student")
    assert not ok  # stage 5 owner is supervisor


def test_authorized_override_allows_skip_but_must_be_audited_by_caller():
    ok, _ = wf.validate_transition(4, 5, "advance", actor_role="student",
                                   has_required_docs=False, authorized_override=True)
    assert ok


def test_return_moves_backwards_only():
    ok, _ = wf.validate_transition(10, 8, "return", actor_role="basr_director")
    assert ok
    ok, _ = wf.validate_transition(10, 11, "return", actor_role="basr_director")
    assert not ok


def test_deadline_and_overdue():
    start = date(2026, 11, 1)
    assert wf.compute_deadline(start, 14) == date(2026, 11, 15)
    assert not wf.is_overdue(start, 14, today=date(2026, 11, 10))
    assert wf.is_overdue(start, 14, today=date(2026, 11, 20))
    assert wf.overdue_days(start, 14, today=date(2026, 11, 20)) == 5


def test_escalation_levels():
    start = date(2026, 11, 1)
    assert wf.escalation_level(start, 14, today=date(2026, 11, 10)) == 0
    assert wf.escalation_level(start, 14, today=date(2026, 11, 17)) == 1
    assert wf.escalation_level(start, 14, today=date(2026, 11, 21)) == 2
    assert wf.escalation_level(start, 14, today=date(2026, 11, 30)) == 3


def test_progress_percent():
    assert wf.progress_percent(1) == 0
    assert wf.progress_percent(28) == 96  # (27/28)*100 rounded
    assert wf.progress_percent(15) == 50


def test_unknown_stage_rejected():
    ok, _ = wf.validate_transition(99, 100, "advance", actor_role="student")
    assert not ok
