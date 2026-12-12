"""Password reset by email code (migration 0011).

Forgot-password is enumeration-safe (same success-shaped response for
unknown / unverified / disabled / eligible accounts; a code is only
emailed to an active, verified account). Reset enforces the code
(15-min expiry, 5-try cap), the strong-password policy, revokes all
refresh tokens and clears lockout counters.
"""
from datetime import datetime, timedelta, timezone

import pytest

from _api_helpers import build_client
import app.models as models
import app.routers.auth as auth_router
from app.routers.auth import limiter

EMAIL = "stu1@gu-thesistrack.edu.pk"  # seeded, verified, active
OLD_PASSWORD = "StuPass123"
NEW_PASSWORD = "NewStrongPass!2026"


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter._storage.reset()
    yield
    limiter._storage.reset()


@pytest.fixture()
def env(monkeypatch):
    client, db, ids = build_client()
    sent = []
    monkeypatch.setattr(
        auth_router, "_send_reset_email",
        lambda email, code: sent.append((email, code)))
    return client, db, ids, sent


def _user(db, email=EMAIL):
    db.expire_all()
    return db.query(models.User).filter(models.User.email == email).first()


def _forgot(client, email=EMAIL):
    return client.post("/api/v1/auth/forgot-password", json={"email": email})


def _reset(client, code, email=EMAIL, password=NEW_PASSWORD):
    return client.post("/api/v1/auth/reset-password", json={
        "email": email, "code": code, "new_password": password})


def test_forgot_reset_login_happy_path(env):
    client, db, ids, sent = env
    # Existing session that must die on reset.
    r = client.post("/api/v1/auth/login",
                    json={"email": EMAIL, "password": OLD_PASSWORD})
    assert r.status_code == 200, r.text
    refresh = r.json()["refresh_token"]

    r = _forgot(client)
    assert r.status_code == 200, r.text
    assert len(sent) == 1 and sent[0][0] == EMAIL
    code = sent[0][1]
    assert len(code) == 6 and code.isdigit()
    user = _user(db)
    assert user.reset_code_hash and code not in user.reset_code_hash
    # Purpose separation: signup verification columns untouched.
    assert user.verification_code_hash is None

    r = _reset(client, code)
    assert r.status_code == 200, r.text
    user = _user(db)
    assert user.reset_code_hash is None
    assert user.reset_attempts == 0

    # Old password dead, new password works.
    r = client.post("/api/v1/auth/login",
                    json={"email": EMAIL, "password": OLD_PASSWORD})
    assert r.status_code == 401
    r = client.post("/api/v1/auth/login",
                    json={"email": EMAIL, "password": NEW_PASSWORD})
    assert r.status_code == 200, r.text

    # Pre-reset refresh token revoked.
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 401

    actions = [a.action for a in db.query(models.AuditLog).all()]
    assert "auth.password_reset_requested" in actions
    assert "auth.password_reset_completed" in actions
    # The code never lands in the audit trail.
    for a in db.query(models.AuditLog).all():
        assert code not in (a.details or "")


def test_forgot_password_enumeration_safe(env):
    client, db, ids, sent = env
    responses = []
    # Unknown account.
    responses.append(_forgot(client, "nobody@example.com"))
    # Unverified account.
    user = _user(db)
    user.is_verified = False
    db.commit()
    responses.append(_forgot(client))
    # Disabled account.
    user = _user(db)
    user.is_verified = True
    user.is_active = False
    db.commit()
    responses.append(_forgot(client))

    for r in responses:
        assert r.status_code == 200, r.text
    messages = {r.json()["message"] for r in responses}
    assert len(messages) == 1  # identical wording either way
    assert sent == []  # no code emailed to any of them

    # Reset attempts against those accounts fail generically too.
    r = _reset(client, "123456", email="nobody@example.com")
    assert r.status_code == 400
    r = _reset(client, "123456")
    assert r.status_code == 400


def test_wrong_code_attempt_cap_and_cooldown(env):
    client, db, ids, sent = env
    assert _forgot(client).status_code == 200
    code = sent[0][1]

    # Immediate second request: cooldown, no second email, same shape.
    r = _forgot(client)
    assert r.status_code == 200
    assert len(sent) == 1

    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        r = _reset(client, wrong)
        assert r.status_code == 400
    # Code invalidated after 5 wrong tries — right code now fails too.
    assert _user(db).reset_code_hash is None
    assert _reset(client, code).status_code == 400

    actions = [a.action for a in db.query(models.AuditLog).all()]
    assert "auth.password_reset_failed" in actions


def test_expired_code_rejected(env):
    client, db, ids, sent = env
    assert _forgot(client).status_code == 200
    code = sent[0][1]
    user = _user(db)
    user.reset_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    assert _reset(client, code).status_code == 400
    # Password unchanged.
    r = client.post("/api/v1/auth/login",
                    json={"email": EMAIL, "password": OLD_PASSWORD})
    assert r.status_code == 200


def test_weak_new_password_rejected(env):
    client, db, ids, sent = env
    assert _forgot(client).status_code == 200
    code = sent[0][1]
    r = _reset(client, code, password="weak")
    assert r.status_code == 422
    # Code not consumed by a policy rejection.
    assert _reset(client, code).status_code == 200


def test_reset_clears_lockout(env):
    client, db, ids, sent = env
    user = _user(db)
    user.failed_login_attempts = 5
    user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
    db.commit()
    assert _forgot(client).status_code == 200
    assert _reset(client, sent[0][1]).status_code == 200
    user = _user(db)
    assert user.failed_login_attempts == 0
    assert user.locked_until is None
    r = client.post("/api/v1/auth/login",
                    json={"email": EMAIL, "password": NEW_PASSWORD})
    assert r.status_code == 200, r.text
