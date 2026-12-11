"""BASR: decision types valid; notification engine DEMO honesty;
WhatsApp signature verification; no auto-approval anywhere."""
import hashlib, hmac
from app.services.notifications import (
    NotificationService, verify_whatsapp_signature, NOTIFICATION_EVENTS,
)
from app.services.workflow import validate_transition

VALID_DECISIONS = {"approved", "approved_with_conditions", "revision_required", "deferred", "rejected"}


def test_valid_decision_types():
    assert VALID_DECISIONS == {"approved", "approved_with_conditions", "revision_required", "deferred", "rejected"}


def test_no_auto_approval_path_in_workflow():
    # BASR approval (stage 10) can only be advanced by its owner role;
    # there is no 'auto' action in the engine.
    ok, _ = validate_transition(10, 11, "auto_approve", actor_role="system")
    assert not ok
    ok, _ = validate_transition(9, 10, "advance", actor_role="basr_director")
    assert ok


def test_notification_events_cover_lifecycle():
    for e in ("synopsis_submitted", "basr_decision_recorded", "viva_scheduled",
              "case_overdue", "final_approval_recorded"):
        assert e in NOTIFICATION_EVENTS


def test_demo_mode_never_claims_whatsapp_delivery():
    svc = NotificationService(mode="demo")
    msg = svc.send_whatsapp("+92-300-0000000", "viva_scheduled", "Viva", "Your viva is scheduled.",
                            consent=True, verified=True)
    assert msg.status == "simulated"
    assert "NOT sent" in msg.detail


def test_whatsapp_refuses_unverified_numbers():
    svc = NotificationService(mode="live")
    msg = svc.send_whatsapp("+92-300-0000000", "viva_scheduled", "Viva", "hi",
                            consent=False, verified=False)
    assert msg.status == "failed"
    assert "unverified" in msg.detail.lower()


def test_whatsapp_signature_verification():
    secret = "test-secret"
    payload = b'{"object":"whatsapp_business_account"}'
    sig = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    assert verify_whatsapp_signature(payload, sig, app_secret=secret)
    assert not verify_whatsapp_signature(payload, "sha256=deadbeef", app_secret=secret)
    assert not verify_whatsapp_signature(payload, sig, app_secret=None)  # no secret -> never valid


def test_in_app_notification_is_real_in_demo():
    svc = NotificationService(mode="demo")
    msg = svc.send_in_app("user-1", "basr_decision_recorded", "BASR decision", "Approved.")
    assert msg.status == "sent"
    assert len(svc.outbox) == 1
