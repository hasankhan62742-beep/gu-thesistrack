"""Brevo-primary / Resend-fallback email (order via EMAIL_PROVIDER_ORDER).

Mocks httpx.post for both providers; no network, no real keys.
Sender must show as "GU ThesisTrack" <thesistrack@abdulqadeerml.com>
on both providers.
"""
import httpx
import pytest

from app.services import notifications as notif
from app.services.notifications import NotificationService

FROM = "thesistrack@abdulqadeerml.com"


class FakeResp:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data
        self.content = b"{}"

    def json(self):
        return self._data


@pytest.fixture()
def env(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "test-resend-key")
    monkeypatch.setenv("BREVO_API_KEY", "test-brevo-key")
    monkeypatch.setenv("EMAIL_FROM", FROM)
    monkeypatch.delenv("EMAIL_PROVIDER_ORDER", raising=False)
    monkeypatch.setattr(notif, "EMAIL_PROVIDER", "resend")


def _mock_post(monkeypatch, resend_resp, brevo_resp=None):
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append({"url": url, "headers": headers, "json": json})
        resp = resend_resp if "resend.com" in url else brevo_resp
        if isinstance(resp, Exception):
            raise resp
        return resp

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


def _send():
    return NotificationService().send_transactional_email(
        "student@example.com", "GU ThesisTrack — your verification code",
        "Code: 123456")


def test_default_order_brevo_primary(env, monkeypatch):
    calls = _mock_post(monkeypatch, FakeResp(200, {"id": "re_1"}),
                       FakeResp(201, {"messageId": "<b1@relay>"}))
    rec = _send()
    assert rec.status == "sent" and rec.external_id == "<b1@relay>"
    assert len(calls) == 1 and "brevo.com" in calls[0]["url"]
    assert calls[0]["headers"]["api-key"] == "test-brevo-key"
    assert calls[0]["json"]["sender"] == {"name": "GU ThesisTrack", "email": FROM}
    assert calls[0]["json"]["to"] == [{"email": "student@example.com"}]
    assert calls[0]["json"]["textContent"] == "Code: 123456"


def test_brevo_failure_falls_back_to_resend(env, monkeypatch):
    calls = _mock_post(monkeypatch, FakeResp(200, {"id": "re_2"}),
                       FakeResp(400, {"message": "sender not verified"}))
    rec = _send()
    assert rec.status == "sent" and rec.external_id == "re_2"
    assert "Resend fallback" in rec.detail
    assert len(calls) == 2
    assert calls[1]["json"]["from"] == f"GU ThesisTrack <{FROM}>"


def test_resend_primary_order_via_env(env, monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER_ORDER", "resend,brevo")
    calls = _mock_post(monkeypatch, FakeResp(429, {"message": "quota"}),
                       FakeResp(201, {"messageId": "<b3@relay>"}))
    rec = _send()
    assert rec.status == "sent" and rec.external_id == "<b3@relay>"
    assert "Brevo fallback" in rec.detail
    assert "resend.com" in calls[0]["url"] and "brevo.com" in calls[1]["url"]


def test_brevo_key_unset_resend_only(env, monkeypatch):
    monkeypatch.delenv("BREVO_API_KEY")
    calls = _mock_post(monkeypatch, FakeResp(200, {"id": "re_4"}))
    rec = _send()
    assert rec.status == "sent" and rec.external_id == "re_4"
    assert len(calls) == 1 and "resend.com" in calls[0]["url"]


def test_both_fail_reported_honestly_no_keys_leaked(env, monkeypatch):
    _mock_post(monkeypatch, FakeResp(429, {"message": "quota exceeded"}),
               FakeResp(400, {"message": "sender not verified"}))
    rec = _send()
    assert rec.status == "failed"
    assert "Brevo rejected" in rec.detail and "Resend rejected" in rec.detail
    assert "test-brevo-key" not in rec.detail
    assert "test-resend-key" not in rec.detail


def test_network_error_falls_back(env, monkeypatch):
    calls = _mock_post(monkeypatch, FakeResp(200, {"id": "re_6"}),
                       httpx.ConnectError("boom"))
    rec = _send()
    assert rec.status == "sent" and rec.external_id == "re_6"
    assert len(calls) == 2
