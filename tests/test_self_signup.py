"""Self-signup with email verification code.

Register (student role only) -> code emailed (mocked sender) -> verify ->
login. Covers wrong/expired code, attempt limit, duplicate verified
email, unverified login block, resend cooldown, and that the
transactional email path really sends even in demo notification mode.
"""
from datetime import datetime, timedelta, timezone

import pytest

from _api_helpers import build_client
import app.models as models
import app.routers.auth as auth_router
from app.routers.auth import limiter
from app.services.notifications import NotificationService

EMAIL = "new.scholar@example.com"
PASSWORD = "ScholarPass123!"


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter._storage.reset()
    yield
    limiter._storage.reset()


@pytest.fixture()
def env(monkeypatch):
    client, db, ids = build_client()
    sent = []
    monkeypatch.setattr(auth_router, "SIGNUP_TENANT_ID", "t-gu")
    monkeypatch.setattr(
        auth_router, "_send_verification_email",
        lambda email, code: sent.append((email, code)))
    return client, db, sent


def _register(client, email=EMAIL, password=PASSWORD, name="New Scholar"):
    return client.post("/api/v1/auth/register", json={
        "full_name": name, "email": email, "password": password})


def _user(db, email=EMAIL):
    db.expire_all()
    return db.query(models.User).filter(models.User.email == email).first()


def test_register_verify_login_happy_path(env):
    client, db, sent = env
    r = _register(client)
    assert r.status_code == 200, r.text
    assert len(sent) == 1 and sent[0][0] == EMAIL
    code = sent[0][1]
    assert len(code) == 6 and code.isdigit()

    user = _user(db)
    assert user is not None and user.is_verified is False
    assert user.verification_code_hash and code not in user.verification_code_hash

    # Cannot log in before verification.
    r = client.post("/api/v1/auth/login",
                    json={"email": EMAIL, "password": PASSWORD})
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "email_not_verified"

    r = client.post("/api/v1/auth/verify-email",
                    json={"email": EMAIL, "code": code})
    assert r.status_code == 200, r.text
    user = _user(db)
    assert user.is_verified is True
    assert user.verification_code_hash is None

    r = client.post("/api/v1/auth/login",
                    json={"email": EMAIL, "password": PASSWORD})
    assert r.status_code == 200, r.text
    assert r.json()["roles"] == ["student"]  # student role ONLY


def test_wrong_code_then_attempt_limit(env):
    client, db, sent = env
    assert _register(client).status_code == 200
    code = sent[0][1]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        r = client.post("/api/v1/auth/verify-email",
                        json={"email": EMAIL, "code": wrong})
        assert r.status_code == 400
    # Code invalidated after 5 wrong tries — even the right code now fails.
    assert _user(db).verification_code_hash is None
    r = client.post("/api/v1/auth/verify-email",
                    json={"email": EMAIL, "code": code})
    assert r.status_code == 400
    assert _user(db).is_verified is False


def test_expired_code_rejected(env):
    client, db, sent = env
    assert _register(client).status_code == 200
    code = sent[0][1]
    user = _user(db)
    user.verification_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    r = client.post("/api/v1/auth/verify-email",
                    json={"email": EMAIL, "code": code})
    assert r.status_code == 400
    assert _user(db).is_verified is False


def test_duplicate_verified_email_generic_error(env):
    client, db, sent = env
    assert _register(client).status_code == 200
    client.post("/api/v1/auth/verify-email",
                json={"email": EMAIL, "code": sent[0][1]})
    r = _register(client)
    assert r.status_code == 409
    assert "may already exist" in r.json()["detail"]["message"]


def test_unverified_reregister_resends_code(env):
    client, db, sent = env
    assert _register(client).status_code == 200
    # Immediate re-register is inside the 60s cooldown (audit H7):
    # same success shape, but no second email is sent.
    assert _register(client).status_code == 200
    assert len(sent) == 1
    # After the cooldown a fresh code is issued.
    user = _user(db)
    user.verification_last_sent_at = (
        datetime.now(timezone.utc) - timedelta(seconds=61))
    db.commit()
    assert _register(client).status_code == 200
    assert len(sent) == 2  # fresh code issued
    # Only one account exists.
    assert db.query(models.User).filter(models.User.email == EMAIL).count() == 1


def test_resend_cooldown_and_no_enumeration(env):
    client, db, sent = env
    assert _register(client).status_code == 200
    assert len(sent) == 1
    # Immediate resend: same success shape, but no second email (cooldown).
    r = client.post("/api/v1/auth/resend-verification", json={"email": EMAIL})
    assert r.status_code == 200
    assert len(sent) == 1
    # Unknown email: identical success shape, nothing sent.
    r = client.post("/api/v1/auth/resend-verification",
                    json={"email": "nobody@example.com"})
    assert r.status_code == 200
    assert len(sent) == 1
    # After the cooldown window a fresh code is sent.
    user = _user(db)
    user.verification_last_sent_at = (
        datetime.now(timezone.utc) - timedelta(seconds=61))
    db.commit()
    r = client.post("/api/v1/auth/resend-verification", json={"email": EMAIL})
    assert r.status_code == 200
    assert len(sent) == 2


def test_weak_password_rejected(env):
    client, db, sent = env
    r = _register(client, password="weak")
    assert r.status_code == 422
    assert sent == []
    assert _user(db) is None


def test_transactional_email_bypasses_demo_mode(monkeypatch):
    """Verification email must really send even when NOTIFICATION_MODE=demo."""
    import app.services.notifications as notif

    monkeypatch.setattr(notif, "EMAIL_PROVIDER", "resend")
    service = NotificationService(mode="demo")
    calls = []

    def fake_resend(email, event_type, title, body):
        calls.append((email, title, body))
        return notif.NotificationRecord(
            event_type=event_type, channel="email", recipient=email,
            title=title, body=body, status="sent", external_id="test-id")

    monkeypatch.setattr(service, "_send_email_resend", fake_resend)
    record = service.send_transactional_email(
        EMAIL, "Your GU ThesisTrack verification code", "code body")
    assert record.status == "sent"
    assert calls and calls[0][0] == EMAIL
