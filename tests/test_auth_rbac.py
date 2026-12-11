"""Auth: bcrypt hashing, JWT round-trip, RBAC permission checks."""
import pytest
from app.auth import (
    CurrentUser, create_access_token, decode_token, hash_password,
    has_permission, require_permission, verify_password, ALL_ROLES,
)


def test_password_is_bcrypt_hashed_not_plaintext():
    h = hash_password("CorrectHorse123")
    assert h != "CorrectHorse123"
    assert h.startswith("$2b$") or h.startswith("$2a$")
    assert verify_password("CorrectHorse123", h)
    assert not verify_password("wrong-password", h)


def test_password_too_long_rejected():
    with pytest.raises(ValueError):
        hash_password("x" * 73)


def test_jwt_round_trip_and_expiry_field():
    token = create_access_token({"sub": "u1", "email": "a@example.test",
                                 "tenant_id": "t-gu", "roles": ["student"]})
    payload = decode_token(token)
    assert payload["sub"] == "u1" and payload["tenant_id"] == "t-gu"
    assert "exp" in payload


def test_jwt_tampered_rejected():
    token = create_access_token({"sub": "u1", "email": "a@example.test",
                                 "tenant_id": "t-gu", "roles": ["student"]})
    with pytest.raises(Exception):
        decode_token(token + "tamper")


def test_rbac_student_cannot_manage_cases():
    student = CurrentUser(id="s1", email="s@example.test", tenant_id="t-gu", roles=["student"])
    assert has_permission(student, "cases:read_own")
    assert not has_permission(student, "cases:manage")
    assert not has_permission(student, "basr:decide")


def test_rbac_basr_director_can_decide_not_manage_users():
    director = CurrentUser(id="d1", email="d@example.test", tenant_id="t-gu", roles=["basr_director"])
    assert has_permission(director, "basr:decide")
    assert not has_permission(director, "users:manage")


def test_rbac_super_admin_wildcard():
    admin = CurrentUser(id="a1", email="a@example.test", tenant_id="t-gu", roles=["super_admin"])
    assert has_permission(admin, "anything:at_all")


def test_all_twelve_roles_defined():
    expected = {"super_admin", "university_admin", "basr_director", "oric_admin", "dean",
                "hod", "coordinator", "supervisor", "co_supervisor", "external_examiner",
                "student", "coe_staff"}
    assert expected == set(ALL_ROLES)
