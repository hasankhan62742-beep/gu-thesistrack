"""Security smoke tests — Triple Security Layers (workstream (c)).

Run against the local app with TestClient + in-memory SQLite (no
Postgres on this VM for the API layer; the live-Postgres RLS tests
live in test_rls.py and run when pgserver is installed).

IMPORTANT — shared rate limiter: slowapi's in-memory limiter is
per-process per client IP ("testclient"), so the 5/minute login
budget is shared with test_rate_limit.py. The fixture below resets
the limiter storage before and after every test in this file so each
test starts with a fresh budget and leaves a fresh budget behind.
"""
import json
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
import pyotp
import pytest

from _api_helpers import (
    admin_h, build_client, coord_h, other_h, stu1_h, stu2_h,
)
import app.models as models
from app.auth import create_access_token, hash_password
from app.mfa import encrypt_secret
from app.routers.auth import limiter
from app.security import generic_exception_handler, resolve_cors_origins


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter._storage.reset()
    yield
    limiter._storage.reset()


def _basr_user(db, *, mfa: bool = False, secret: str | None = None):
    """A basr_director user in tenant t-gu (role seeded by build_client)."""
    u = models.User(id="u-basr", email="basr@gu-thesistrack.edu.pk",
                    password_hash=hash_password("BasrPass123!"),
                    full_name="BASR Director", tenant_id="t-gu",
                    is_active=True, is_verified=True)
    db.add(u)
    db.flush()
    db.add(models.UserRole(user_id=u.id, role_id="role-basr_director", tenant_id="t-gu"))
    if mfa and secret:
        u.mfa_enabled = True
        u.mfa_secret_enc = encrypt_secret(secret)
        u.mfa_recovery_hashes = json.dumps([])
    db.commit()
    return u


def _login(client, email, password, **extra):
    return client.post("/api/v1/auth/login",
                       json={"email": email, "password": password, **extra})


# ---------------------------------------------------------------- Layer 1
def test_security_headers_on_every_response():
    client, db, ids = build_client()
    r = client.get("/health")
    assert r.status_code == 200
    assert r.headers["strict-transport-security"].startswith("max-age=63072000")
    assert "includeSubDomains" in r.headers["strict-transport-security"]
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in r.headers["permissions-policy"]
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_unauthenticated_401():
    client, db, ids = build_client()
    assert client.get("/api/v1/research-cases").status_code == 401
    assert client.get("/api/v1/documents/doc-1/download").status_code == 401


def test_rate_limit_429_after_rapid_failed_logins():
    client, db, ids = build_client()
    statuses = [_login(client, "stu1@gu-thesistrack.edu.pk", "wrong-password").status_code
                for _ in range(6)]
    assert 429 in statuses, statuses
    assert statuses[-1] == 429


def test_lockout_after_5_failed_logins():
    client, db, ids = build_client()
    email = "stu1@gu-thesistrack.edu.pk"
    statuses = [_login(client, email, "wrong-password").status_code for _ in range(5)]
    assert statuses[:4] == [401, 401, 401, 401], statuses
    assert statuses[4] == 423, statuses  # 5th failure locks the account
    # Rate limiter budget is spent; reset it to isolate the lockout.
    limiter._storage.reset()
    assert _login(client, email, "StuPass123").status_code == 423  # still locked, right password
    # Unlock by hand (simulates the 15-minute lock expiring).
    db.expire_all()
    u = db.query(models.User).filter(models.User.email == email).first()
    u.locked_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    u.failed_login_attempts = 0
    db.commit()
    limiter._storage.reset()
    assert _login(client, email, "StuPass123").status_code == 200


def test_json_body_too_large_413():
    client, db, ids = build_client()
    big = b'{"email": "x@y.z", "password": "' + b"A" * (1024 * 1024 + 100) + b'"}'
    r = client.post("/api/v1/auth/login", content=big,
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413, r.status_code


def test_generic_error_response_leaks_nothing():
    import asyncio
    from starlette.requests import Request
    req = Request({"type": "http", "method": "GET", "path": "/x",
                   "headers": [], "query_string": b""})
    resp = asyncio.run(generic_exception_handler(
        req, RuntimeError("SECRET sql: SELECT password_hash FROM users WHERE id='/etc/passwd'")))
    assert resp.status_code == 500
    body = json.loads(resp.body)
    assert body["detail"] == "Internal server error"
    assert "error_id" in body
    assert "SECRET" not in resp.body.decode() and "password_hash" not in resp.body.decode()


def test_cors_production_drops_wildcard_and_localhost(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*,http://localhost:3000,https://gu-thesistrack.vercel.app")
    assert resolve_cors_origins() == ["https://gu-thesistrack.vercel.app"]
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*")
    assert resolve_cors_origins() == ["https://gu-thesistrack.vercel.app"]


# ---------------------------------------------------------------- Layer 2
def test_cross_tenant_read_403_and_wrong_role_403():
    client, db, ids = build_client()
    # Other tenant's student reading a GU case -> 403.
    assert client.get("/api/v1/research-cases/case-1", headers=other_h()).status_code == 403
    # GU student reading another GU student's case -> 403 (row scoping).
    assert client.get("/api/v1/research-cases/case-2", headers=stu1_h()).status_code == 403
    # Student calling an admin-only endpoint -> 403.
    r = client.post("/api/v1/admin/users", headers=stu1_h(), json={
        "email": "new@gu-thesistrack.edu.pk", "password": "Str0ng!Passw0rd-2026",
        "full_name": "New", "tenant_id": "t-gu", "roles": ["student"]})
    assert r.status_code == 403, r.text


def test_expired_and_forged_tokens_401():
    client, db, ids = build_client()
    expired = create_access_token(
        {"sub": "u-stu1", "email": "stu1@gu-thesistrack.edu.pk",
         "tenant_id": "t-gu", "roles": ["student"]}, expires_minutes=-1)
    assert client.get("/api/v1/auth/me",
                      headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    forged = pyjwt.encode(
        {"sub": "u-stu1", "email": "stu1@gu-thesistrack.edu.pk",
         "tenant_id": "t-gu", "roles": ["student"],
         "exp": datetime.now(timezone.utc) + timedelta(minutes=15)},
        "wrong-secret", algorithm="HS256")
    assert client.get("/api/v1/auth/me",
                      headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_access_token_lives_15_minutes_and_refresh_rotates():
    client, db, ids = build_client()
    r = _login(client, "stu1@gu-thesistrack.edu.pk", "StuPass123")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["refresh_token"], "login must issue a refresh token"
    claims = pyjwt.decode(body["access_token"], options={"verify_signature": False})
    assert claims["exp"] - claims["iat"] == 900, "access token must live 15 minutes"
    # Rotate: old refresh token is single-use.
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert r2.status_code == 200, r2.text
    assert r2.json()["refresh_token"] != body["refresh_token"]
    # Re-presenting the rotated token -> 401 AND the family is revoked.
    assert client.post("/api/v1/auth/refresh",
                       json={"refresh_token": body["refresh_token"]}).status_code == 401
    assert client.post("/api/v1/auth/refresh",
                       json={"refresh_token": r2.json()["refresh_token"]}).status_code == 401


def test_logout_revokes_refresh_token():
    client, db, ids = build_client()
    body = _login(client, "stu1@gu-thesistrack.edu.pk", "StuPass123").json()
    assert client.post("/api/v1/auth/logout",
                       json={"refresh_token": body["refresh_token"]}).status_code == 200
    assert client.post("/api/v1/auth/refresh",
                       json={"refresh_token": body["refresh_token"]}).status_code == 401


def test_change_password_revokes_all_sessions_and_enforces_strength():
    client, db, ids = build_client()
    body = _login(client, "stu1@gu-thesistrack.edu.pk", "StuPass123").json()
    h = {"Authorization": f"Bearer {body['access_token']}"}
    # Weak new password -> 422, old password still works.
    r = client.post("/api/v1/auth/change-password", headers=h, json={
        "current_password": "StuPass123", "new_password": "short"})
    assert r.status_code == 422, r.text
    r = client.post("/api/v1/auth/change-password", headers=h, json={
        "current_password": "StuPass123", "new_password": "NewStr0ng!Pass-2026"})
    assert r.status_code == 200, r.text
    # The pre-change refresh token is dead; old password is dead.
    assert client.post("/api/v1/auth/refresh",
                       json={"refresh_token": body["refresh_token"]}).status_code == 401
    assert _login(client, "stu1@gu-thesistrack.edu.pk", "StuPass123").status_code == 401
    assert _login(client, "stu1@gu-thesistrack.edu.pk",
                  "NewStr0ng!Pass-2026").status_code == 200


def test_password_policy_at_admin_registration():
    client, db, ids = build_client()
    base = {"email": "new1@gu-thesistrack.edu.pk", "full_name": "New One",
            "tenant_id": "t-gu", "roles": ["student"]}
    # Too short / common / missing character class -> 422.
    for bad in ("short", "demo123", "alllowercase123!", "ALLUPPERCASE123!", "NoDigitsHere!"):
        r = client.post("/api/v1/admin/users", headers=admin_h(),
                        json={**base, "password": bad})
        assert r.status_code == 422, (bad, r.text)
    # Strong password -> 201.
    r = client.post("/api/v1/admin/users", headers=admin_h(),
                    json={**base, "password": "Str0ng!Passw0rd-2026"})
    assert r.status_code == 201, r.text
    # Admin of t-gu creating a user in t-other -> 403 (cross-tenant).
    r = client.post("/api/v1/admin/users", headers=admin_h(),
                    json={**base, "email": "new2@demo-university.edu.pk",
                          "tenant_id": "t-other", "password": "Str0ng!Passw0rd-2026"})
    assert r.status_code == 403, r.text


def test_admin_create_user_writes_role_grant_audit():
    client, db, ids = build_client()
    r = client.post("/api/v1/admin/users", headers=admin_h(), json={
        "email": "aud@gu-thesistrack.edu.pk", "password": "Str0ng!Passw0rd-2026",
        "full_name": "Aud", "tenant_id": "t-gu", "roles": ["student"]})
    assert r.status_code == 201, r.text
    db.expire_all()
    actions = {a.action for a in db.query(models.AuditLog).filter(
        models.AuditLog.tenant_id == "t-gu").all()}
    assert "user.created" in actions and "role.granted" in actions


def test_login_success_and_failure_are_audited():
    client, db, ids = build_client()
    _login(client, "stu1@gu-thesistrack.edu.pk", "wrong-password")
    _login(client, "stu1@gu-thesistrack.edu.pk", "StuPass123")
    db.expire_all()
    actions = [a.action for a in db.query(models.AuditLog).filter(
        models.AuditLog.tenant_id == "t-gu").all()]
    assert "auth.login_failure" in actions
    assert "auth.login_success" in actions


def test_private_download_denied_without_auth_or_wrong_tenant():
    client, db, ids = build_client()
    db.add(models.ThesisDocument(
        id="doc-1", tenant_id="t-gu", case_id="case-1", category="thesis",
        file_name="thesis.pdf", mime_type="application/pdf", file_size_bytes=10,
        storage_key="tenants/t-gu/cases/case-1/doc-1/v1/thesis.pdf",
        uploaded_by="u-stu1"))
    db.commit()
    # No token -> 401 (never reveals whether the document exists).
    assert client.get("/api/v1/documents/doc-1/download").status_code == 401
    # Other tenant -> 403; other student same tenant -> 403.
    assert client.get("/api/v1/documents/doc-1/download", headers=other_h()).status_code == 403
    assert client.get("/api/v1/documents/doc-1/download", headers=stu2_h()).status_code == 403
    # Owner passes auth + authz; only missing storage config stops it (503).
    assert client.get("/api/v1/documents/doc-1/download", headers=stu1_h()).status_code == 503
    # Missing document -> 404 for any caller (no existence leak via 403).
    assert client.get("/api/v1/documents/doc-missing/download", headers=stu1_h()).status_code == 404


def test_notifications_send_requires_staff_role():
    client, db, ids = build_client()
    payload = {"user_id": "u-stu1", "event_type": "case_submitted",
               "title": "Hi", "body": "Your case was submitted."}
    # Student may not send notifications to anyone.
    assert client.post("/api/v1/notifications/send-in-app", headers=stu1_h(),
                       json=payload).status_code == 403
    # Admin can (demo mode: recorded, never claimed as delivered).
    r = client.post("/api/v1/notifications/send-in-app", headers=admin_h(), json=payload)
    assert r.status_code == 200, r.text
    # WhatsApp send: same role rule, validated body.
    assert client.post("/api/v1/notifications/send-whatsapp", headers=stu1_h(), json={
        "phone": "+923001234567", "event_type": "case_submitted",
        "title": "Hi", "body": "Hello"}).status_code == 403


def test_similarity_report_validated_and_persisted():
    client, db, ids = build_client()
    payload = {"case_id": "case-1", "provider": "Turnitin",
               "similarity_percent": 12.5, "report_date": "2026-12-01"}
    assert client.post("/api/v1/integrity/similarity-reports", headers=stu1_h(),
                       json=payload).status_code == 403
    r = client.post("/api/v1/integrity/similarity-reports", headers=coord_h(),
                    json={**payload, "similarity_percent": 150})
    assert r.status_code == 422, r.text
    r = client.post("/api/v1/integrity/similarity-reports", headers=coord_h(), json=payload)
    assert r.status_code == 201, r.text
    db.expire_all()
    assert db.query(models.IntegrityReport).filter(
        models.IntegrityReport.case_id == "case-1").count() == 1


def test_workflow_actor_role_must_be_own_role():
    client, db, ids = build_client()
    url = "/api/v1/workflows/validate-transition?current_stage_order=1&actor_role=basr_director"
    body = {"target_stage_order": 2, "action": "advance"}
    # A student may not validate transitions as basr_director.
    assert client.post(url, headers=stu1_h(), json=body).status_code == 403
    # As their own role the check runs (advance 1->2 is allowed).
    r = client.post(url.replace("basr_director", "student"), headers=stu1_h(), json=body)
    assert r.status_code in (200, 422), r.text


# ---------------------------------------------------------------- Layer 3
def test_mfa_login_flow_for_enforced_role():
    client, db, ids = build_client()
    secret = pyotp.random_base32()
    _basr_user(db, mfa=True, secret=secret)
    email = "basr@gu-thesistrack.edu.pk"
    # No second factor -> 401 mfa_required, no tokens.
    r = _login(client, email, "BasrPass123!")
    assert r.status_code == 401, r.text
    detail = r.json()["detail"]
    assert detail["code"] == "mfa_required" and detail["mfa_token"]
    assert "access_token" not in r.json()
    # Wrong TOTP -> 401.
    assert _login(client, email, "BasrPass123!", totp_code="000000").status_code == 401
    # Valid TOTP in the login body -> 200.
    code = pyotp.TOTP(secret).now()
    r = _login(client, email, "BasrPass123!", totp_code=code)
    assert r.status_code == 200, r.text
    assert r.json()["refresh_token"]
    # Same via the challenge endpoint: fresh challenge, then verify.
    r = _login(client, email, "BasrPass123!")
    mfa_token = r.json()["detail"]["mfa_token"]
    r2 = client.post("/api/v1/auth/mfa/verify",
                     json={"mfa_token": mfa_token, "totp_code": pyotp.TOTP(secret).now()})
    assert r2.status_code == 200, r2.text


def test_mfa_enrolment_flow_for_admin():
    client, db, ids = build_client()
    # Admin (MFA-required role) logs in without MFA: allowed, flagged.
    r = _login(client, "admin@gu-thesistrack.edu.pk", "AdminPass123")
    assert r.status_code == 200, r.text
    assert r.json()["mfa_setup_required"] is True
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    # Setup returns secret + otpauth URL + recovery codes exactly once.
    r = client.post("/api/v1/auth/mfa/setup", headers=h, json={"password": "AdminPass123"})
    assert r.status_code == 200, r.text
    setup = r.json()
    assert setup["otpauth_url"].startswith("otpauth://totp/")
    assert len(setup["recovery_codes"]) == 8
    # Wrong code does not enable MFA.
    assert client.post("/api/v1/auth/mfa/verify-setup", headers=h,
                       json={"totp_code": "000000"}).status_code == 401
    # Right code enables it.
    code = pyotp.TOTP(setup["secret"]).now()
    assert client.post("/api/v1/auth/mfa/verify-setup", headers=h,
                       json={"totp_code": code}).status_code == 200
    # Next login now challenges for MFA.
    limiter._storage.reset()
    r = _login(client, "admin@gu-thesistrack.edu.pk", "AdminPass123")
    assert r.status_code == 401 and r.json()["detail"]["code"] == "mfa_required"
    # A recovery code works once, then is spent.
    recovery = setup["recovery_codes"][0]
    r = _login(client, "admin@gu-thesistrack.edu.pk", "AdminPass123",
               recovery_code=recovery)
    assert r.status_code == 200, r.text
    limiter._storage.reset()
    r = _login(client, "admin@gu-thesistrack.edu.pk", "AdminPass123",
               recovery_code=recovery)
    assert r.status_code == 401, r.text


def test_mfa_not_required_for_student_role():
    client, db, ids = build_client()
    r = _login(client, "stu1@gu-thesistrack.edu.pk", "StuPass123")
    assert r.status_code == 200, r.text
    assert r.json()["mfa_setup_required"] is False
