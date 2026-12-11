"""Tenant isolation: cross-tenant access denied; students only own cases;
examiners only assigned cases."""
import pytest
from types import SimpleNamespace
from fastapi import HTTPException
from app.auth import CurrentUser, assert_same_tenant, assert_case_access


def test_same_tenant_allowed():
    u = CurrentUser(id="u1", email="a@example.test", tenant_id="t-gu", roles=["university_admin"])
    assert_same_tenant(u, "t-gu")  # no raise


def test_cross_tenant_denied():
    u = CurrentUser(id="u1", email="a@example.test", tenant_id="t-gu", roles=["university_admin"])
    with pytest.raises(HTTPException) as ei:
        assert_same_tenant(u, "t-other-university")
    assert ei.value.status_code == 403


def test_student_cannot_read_another_students_case():
    student = CurrentUser(id="s1", email="s@example.test", tenant_id="t-gu",
                          roles=["student"], student_id="stu-1")
    case = SimpleNamespace(tenant_id="t-gu", student_id="stu-2", examiner_ids=[])
    with pytest.raises(HTTPException) as ei:
        assert_case_access(student, case)
    assert ei.value.status_code == 403


def test_student_can_read_own_case():
    student = CurrentUser(id="s1", email="s@example.test", tenant_id="t-gu",
                          roles=["student"], student_id="stu-1")
    case = SimpleNamespace(tenant_id="t-gu", student_id="stu-1", examiner_ids=[])
    assert_case_access(student, case)


def test_examiner_only_assigned_cases():
    examiner = CurrentUser(id="ex1", email="e@example.test", tenant_id="t-gu", roles=["external_examiner"])
    assigned = SimpleNamespace(tenant_id="t-gu", student_id="stu-9", examiner_ids=["ex1"])
    assert_case_access(examiner, assigned)
    unassigned = SimpleNamespace(tenant_id="t-gu", student_id="stu-9", examiner_ids=["ex2"])
    with pytest.raises(HTTPException):
        assert_case_access(examiner, unassigned)


def test_cross_tenant_case_denied_even_for_admin():
    admin = CurrentUser(id="a1", email="a@example.test", tenant_id="t-gu", roles=["university_admin"])
    case = SimpleNamespace(tenant_id="t-other", student_id="stu-1", examiner_ids=[])
    with pytest.raises(HTTPException):
        assert_case_access(admin, case)
