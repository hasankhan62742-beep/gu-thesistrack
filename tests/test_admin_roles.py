"""Admin user & role management: everyone self-signs-up as a student;
BASR and every other role is granted by the admin from inside the app."""
import pytest

from _api_helpers import admin_h, build_client, stu1_h
from app.routers import auth as auth_router


@pytest.fixture()
def ctx(monkeypatch):
    client, db, ids = build_client()
    monkeypatch.setattr(auth_router, "SIGNUP_TENANT_ID", "t-gu")
    sent = []
    monkeypatch.setattr(auth_router, "_send_verification_email",
                        lambda email, code: sent.append((email, code)))
    return client, db, ids, sent


def test_admin_lists_tenant_users_only(ctx):
    client, db, ids, _ = ctx
    r = client.get("/api/v1/admin/users", headers=admin_h())
    assert r.status_code == 200, r.text
    emails = {u["email"] for u in r.json()}
    assert "admin@gu-thesistrack.edu.pk" in emails
    assert "stu1@gu-thesistrack.edu.pk" in emails
    assert "other@demo-university.edu.pk" not in emails  # other tenant hidden
    admin_row = next(u for u in r.json() if u["email"].startswith("admin@"))
    assert admin_row["roles"] == ["university_admin"]
    assert admin_row["is_verified"] is True and admin_row["is_active"] is True


def test_admin_grants_basr_to_self_signed_up_student(ctx):
    client, db, ids, sent = ctx
    email = "new.scholar@example.com"
    r = client.post("/api/v1/auth/register", json={
        "full_name": "New Scholar", "email": email,
        "password": "Str0ng!Passw0rd"})
    assert r.status_code == 200, r.text
    code = sent[-1][1]
    r = client.post("/api/v1/auth/verify-email",
                    json={"email": email, "code": code})
    assert r.status_code == 200, r.text

    users = client.get("/api/v1/admin/users", headers=admin_h()).json()
    new_user = next(u for u in users if u["email"] == email)
    assert new_user["roles"] == ["student"]

    r = client.patch(f"/api/v1/admin/users/{new_user['id']}/roles",
                     json={"roles": ["basr_director", "student"]},
                     headers=admin_h())
    assert r.status_code == 200, r.text
    assert r.json()["roles"] == ["basr_director", "student"]

    # The grant is real: fresh login carries the BASR role.
    r = client.post("/api/v1/auth/login",
                    json={"email": email, "password": "Str0ng!Passw0rd"})
    assert r.status_code == 200, r.text
    assert sorted(r.json()["roles"]) == ["basr_director", "student"]


def test_non_admin_forbidden(ctx):
    client, db, ids, _ = ctx
    assert client.get("/api/v1/admin/users",
                      headers=stu1_h()).status_code == 403
    r = client.patch(f"/api/v1/admin/users/{ids['stu1']}/roles",
                     json={"roles": ["basr_director"]}, headers=stu1_h())
    assert r.status_code == 403
    r = client.patch(f"/api/v1/admin/users/{ids['stu2']}",
                     json={"is_active": False}, headers=stu1_h())
    assert r.status_code == 403


def test_admin_cannot_demote_or_disable_self(ctx):
    client, db, ids, _ = ctx
    r = client.patch(f"/api/v1/admin/users/{ids['admin']}/roles",
                     json={"roles": ["student"]}, headers=admin_h())
    assert r.status_code == 400
    r = client.patch(f"/api/v1/admin/users/{ids['admin']}",
                     json={"is_active": False}, headers=admin_h())
    assert r.status_code == 400


def test_unknown_role_rejected(ctx):
    client, db, ids, _ = ctx
    r = client.patch(f"/api/v1/admin/users/{ids['stu1']}/roles",
                     json={"roles": ["superuser"]}, headers=admin_h())
    assert r.status_code == 422


def test_cross_tenant_target_blocked(ctx):
    client, db, ids, _ = ctx
    r = client.patch(f"/api/v1/admin/users/{ids['other']}/roles",
                     json={"roles": ["student"]}, headers=admin_h())
    assert r.status_code == 404


def test_disable_and_reenable_user(ctx):
    client, db, ids, _ = ctx
    r = client.patch(f"/api/v1/admin/users/{ids['stu1']}",
                     json={"is_active": False}, headers=admin_h())
    assert r.status_code == 200 and r.json()["is_active"] is False
    # Disabled account cannot log in.
    r = client.post("/api/v1/auth/login", json={
        "email": "stu1@gu-thesistrack.edu.pk", "password": "StuPass123"})
    assert r.status_code in (401, 403)
    r = client.patch(f"/api/v1/admin/users/{ids['stu1']}",
                     json={"is_active": True}, headers=admin_h())
    assert r.status_code == 200 and r.json()["is_active"] is True
