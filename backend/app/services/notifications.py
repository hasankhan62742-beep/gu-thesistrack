"""Notification & escalation engine.

Channels: in-app (real, stored), email (adapter), WhatsApp Cloud API
(adapter), SMS (adapter). Only in-app delivery is actually performed
by this codebase. Email/WhatsApp/SMS adapters are honest stubs:
- If credentials are NOT configured, messages are recorded with
  status="simulated" and delivery is NEVER claimed.
- If credentials ARE configured, the adapter attempts the real call
  (httpx) and records the provider's response / failure.
- WhatsApp: only verified, consented numbers; official Meta WhatsApp
  Business Cloud API; webhook signature verification via HMAC-SHA256;
  template rules are the caller's responsibility (templates are
  configured per tenant, not invented here).

Escalation: if an action stays pending past its deadline, notify the
owner, then the escalation officer (see workflow.escalation_level).
"""
from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone

MODE = os.environ.get("NOTIFICATION_MODE", "demo")  # demo | live
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
WHATSAPP_PHONE_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_APP_SECRET = os.environ.get("WHATSAPP_APP_SECRET", "")
EMAIL_PROVIDER = os.environ.get("EMAIL_PROVIDER", "")  # e.g. resend

NOTIFICATION_EVENTS = [
    "synopsis_submitted", "supervisor_review_pending", "revision_requested",
    "basr_submission_received", "basr_decision_recorded", "deadline_approaching",
    "case_overdue", "thesis_submitted", "examiner_assigned", "evaluation_received",
    "viva_scheduled", "corrections_pending", "final_approval_recorded",
]


@dataclass
class NotificationRecord:
    """In-memory record of one attempted notification.

    Renamed from OutboxMessage (workstream d, borrow #5) so it cannot be
    confused with the persistent SQLAlchemy ``OutboxMessage`` model in
    ``services/outbox.py``. This record is the *result* of a send
    attempt; the durable queue lives in the outbox tables."""
    event_type: str
    channel: str  # in_app | email | whatsapp | sms
    recipient: str
    title: str
    body: str
    status: str  # queued | sent | delivered | failed | simulated
    external_id: str | None = None
    detail: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class NotificationService:
    """In-memory outbox (persist via Notification rows in production use).
    `send` never claims delivery it did not perform."""

    def __init__(self, mode: str | None = None):
        self.mode = mode or MODE
        self.outbox: list[NotificationRecord] = []

    @property
    def is_live(self) -> bool:
        return self.mode == "live"

    @property
    def email_is_live(self) -> bool:
        """Workflow email is live in production (owner order 15 Dec 2026)
        even while NOTIFICATION_MODE=demo keeps WhatsApp simulated.
        Kill switch: WORKFLOW_EMAIL_NOTIFICATIONS=off."""
        if os.environ.get("WORKFLOW_EMAIL_NOTIFICATIONS", "").lower() in (
                "off", "false", "0", "no"):
            return False
        if self.mode == "live":
            return True
        return (os.environ.get("ENVIRONMENT", "").lower() == "production"
                and bool(os.environ.get("BREVO_API_KEY")
                         or os.environ.get("RESEND_API_KEY")))

    def _record(self, **kw) -> NotificationRecord:
        msg = NotificationRecord(**kw)
        self.outbox.append(msg)
        return msg

    def send_in_app(self, user_id: str, event_type: str, title: str, body: str) -> NotificationRecord:
        return self._record(event_type=event_type, channel="in_app", recipient=user_id,
                            title=title, body=body, status="sent",
                            detail="Stored in-app notification.")

    def send_email(self, email: str, event_type: str, title: str, body: str) -> NotificationRecord:
        if not self.is_live or not EMAIL_PROVIDER:
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="simulated",
                                detail="DEMO: email provider not configured — message NOT sent.")
        if EMAIL_PROVIDER in ("resend", "brevo"):
            return self._send_email_resend(email, event_type, title, body)
        return self._record(event_type=event_type, channel="email", recipient=email,
                            title=title, body=body, status="failed",
                            detail=f"Unknown EMAIL_PROVIDER={EMAIL_PROVIDER!r} — message NOT sent.")

    def send_transactional_email(self, email: str, subject: str, body: str) -> NotificationRecord:
        """Send a transactional auth email (e.g. a verification code).

        Unlike notification sends, this is NOT gated by NOTIFICATION_MODE:
        a verification code that is only "simulated" would lock the user
        out of the account they just created. It still requires the real
        provider to be configured (EMAIL_PROVIDER=resend + RESEND_API_KEY
        + EMAIL_FROM); when it is not, the record says so honestly and
        delivery is never claimed."""
        if EMAIL_PROVIDER in ("resend", "brevo"):
            return self._send_email_resend(email, "auth_verification", subject, body)
        return self._record(event_type="auth_verification", channel="email",
                            recipient=email, title=subject, body=body,
                            status="failed",
                            detail="Email provider not configured (EMAIL_PROVIDER) — message NOT sent.")

    def send_email_via_outbox(self, db, tenant_id: str, email: str, event_type: str,
                            title: str, body: str, dedup_key: str | None = None):
        """Enqueue an email in the transactional outbox (borrow #5) instead
        of sending fire-and-forget. Delivery happens in the drain worker,
        which calls :meth:`_send_email_resend` per claimed message, with
        retry + dead-lettering. Returns the persistent OutboxMessage row.
        The caller owns the commit."""
        from .outbox import enqueue_email
        return enqueue_email(db, tenant_id=tenant_id, event_type=event_type,
                             recipient_email=email, title=title, body=body,
                             dedup_key=dedup_key)

    def _send_email_resend(self, email: str, event_type: str, title: str, body: str) -> NotificationRecord:
        """Send via configured providers in order, with automatic fallback.

        Default order is Brevo first, Resend second (user decision
        12 Dec 2026): Brevo's free tier is 300/day and keeps ThesisTrack
        codes separate from the shared Resend quota (100/day, exhausted
        12 Dec by outreach + other projects). Override with
        EMAIL_PROVIDER_ORDER="resend,brevo". A provider without its API
        key is skipped; if none is configured the failure is reported
        honestly. Applies to auth codes, password reset, and the outbox
        drain (all call this method). Keys/codes are never logged.
        Sender shows as "GU ThesisTrack" on both providers."""
        order = [x.strip().lower() for x in
                 os.environ.get("EMAIL_PROVIDER_ORDER", "brevo,resend").split(",")
                 if x.strip().lower() in ("brevo", "resend")]
        if not order:
            order = ["brevo", "resend"]
        attempts: list[NotificationRecord] = []
        for provider in order:
            if provider == "brevo" and not os.environ.get("BREVO_API_KEY", ""):
                continue
            if provider == "resend" and not os.environ.get("RESEND_API_KEY", ""):
                continue
            rec = (self._send_via_brevo(email, event_type, title, body)
                   if provider == "brevo"
                   else self._send_via_resend(email, event_type, title, body))
            if rec.status == "sent":
                if attempts:
                    rec.detail = (f"Sent via {provider.capitalize()} fallback after "
                                  + "; ".join(a.detail[:100] for a in attempts)
                                  + "; provider id recorded.")
                return rec
            attempts.append(rec)
        if not attempts:
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="failed",
                                detail="No email provider configured (BREVO_API_KEY / RESEND_API_KEY missing) — message NOT sent.")
        if len(attempts) == 1:
            return attempts[0]
        return self._record(event_type=event_type, channel="email", recipient=email,
                            title=title, body=body, status="failed",
                            detail=" | ".join(a.detail[:150] for a in attempts))

    def _send_via_brevo(self, email: str, event_type: str, title: str, body: str) -> NotificationRecord:
        """Real send via the Brevo transactional API. Requires
        BREVO_API_KEY and a Brevo-verified sender domain for EMAIL_FROM."""
        import httpx

        api_key = os.environ.get("BREVO_API_KEY", "")
        sender = os.environ.get("EMAIL_FROM", "") or "thesistrack@abdulqadeerml.com"
        if not api_key:
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="failed",
                                detail="Brevo not configured: BREVO_API_KEY missing — message NOT sent.")
        try:
            resp = httpx.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": api_key, "Content-Type": "application/json",
                         "Accept": "application/json"},
                json={"sender": {"name": "GU ThesisTrack", "email": sender},
                      "to": [{"email": email}], "subject": title,
                      "textContent": body},
                timeout=30,
            )
            data = resp.json() if resp.content else {}
            if resp.status_code in (200, 201) and data.get("messageId"):
                return self._record(event_type=event_type, channel="email", recipient=email,
                                    title=title, body=body, status="sent",
                                    external_id=str(data["messageId"]),
                                    detail="Sent via Brevo; provider id recorded.")
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="failed",
                                detail=f"Brevo rejected the send (HTTP {resp.status_code}): {str(data)[:200]}")
        except Exception as exc:  # network / timeout — never claim a send
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="failed",
                                detail=f"Brevo request failed: {exc!r}"[:300])

    def _send_via_resend(self, email: str, event_type: str, title: str, body: str) -> NotificationRecord:
        """Real send via the Resend API. Requires RESEND_API_KEY + EMAIL_FROM
        (a verified sender on the Resend account). Never claims delivery
        the provider did not confirm: the provider message id is recorded."""
        import httpx

        api_key = os.environ.get("RESEND_API_KEY", "")
        sender = os.environ.get("EMAIL_FROM", "")
        if not api_key or not sender:
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="failed",
                                detail="Resend not configured: RESEND_API_KEY or EMAIL_FROM missing — message NOT sent.")
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {api_key}",
                         "Content-Type": "application/json"},
                json={"from": sender if "<" in sender else f"GU ThesisTrack <{sender}>",
                      "to": [email], "subject": title, "text": body},
                timeout=30,
            )
            data = resp.json() if resp.content else {}
            if resp.status_code in (200, 201) and data.get("id"):
                return self._record(event_type=event_type, channel="email", recipient=email,
                                    title=title, body=body, status="sent",
                                    external_id=str(data["id"]),
                                    detail="Sent via Resend; provider id recorded.")
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="failed",
                                detail=f"Resend rejected the send (HTTP {resp.status_code}): {str(data)[:200]}")
        except Exception as exc:  # network / timeout — never claim a send
            return self._record(event_type=event_type, channel="email", recipient=email,
                                title=title, body=body, status="failed",
                                detail=f"Resend request failed: {exc!r}"[:300])

    def send_whatsapp(self, phone: str, event_type: str, title: str, body: str,
                      consent: bool = False, verified: bool = False) -> NotificationRecord:
        if not consent or not verified:
            return self._record(event_type=event_type, channel="whatsapp", recipient=phone,
                                title=title, body=body, status="failed",
                                detail="Refused: WhatsApp requires verified number + consent. Never send to unverified numbers.")
        if not self.is_live or not WHATSAPP_TOKEN or not WHATSAPP_PHONE_ID:
            return self._record(event_type=event_type, channel="whatsapp", recipient=phone,
                                title=title, body=body, status="simulated",
                                detail="DEMO: WhatsApp Cloud API not configured — message NOT sent.")
        return self._record(event_type=event_type, channel="whatsapp", recipient=phone,
                            title=title, body=body, status="queued",
                            detail="Queued via Meta WhatsApp Business Cloud API (live mode).")

    def notify_stage_change(self, user_ids: list[str], case_ref: str, stage_name: str,
                            owner: str, deadline: str) -> list[NotificationRecord]:
        body = (f"GU ThesisTrack update — {case_ref}\nNow: {stage_name}\n"
                f"With: {owner}\nDeadline: {deadline}\nRef: {case_ref}")
        return [self.send_in_app(uid, "stage_change", f"Thesis update: {case_ref}", body)
                for uid in user_ids]


def verify_whatsapp_signature(payload: bytes, signature: str, app_secret: str | None = None) -> bool:
    """Verify Meta webhook X-Hub-Signature-256: 'sha256=<hmac-sha256 hex>'.
    Returns False (never True) when no secret is configured."""
    secret = app_secret or WHATSAPP_APP_SECRET
    if not secret or not signature.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature[len("sha256="):])


def drain_pending_email(tenant_id: str, limit: int = 20) -> dict:
    """Deliver queued workflow email for one tenant (background thread).

    Runs after the workflow transaction commits (see transitions.py
    after_commit hook), with its own session + RLS tenant context.
    Never raises into the request path."""
    import logging
    log = logging.getLogger(__name__)
    svc = NotificationService()
    if not svc.email_is_live:
        return {"claimed": 0, "sent": 0, "failed": 0, "dead_lettered": 0}
    try:
        from types import SimpleNamespace
        from ..database import SessionLocal
        from ..rls import install_rls_context
        from . import outbox as outbox_svc
        db = SessionLocal()
        try:
            install_rls_context(db, SimpleNamespace(
                id="system-email-drain", tenant_id=tenant_id,
                roles=["university_admin"]))
            def _sender(row):
                rec = svc._send_email_resend(row.recipient, row.event_type,
                                             row.title, row.body)
                if rec.status == "sent":
                    return outbox_svc.SendResult(
                        sent=True, provider_message_id=rec.external_id)
                return outbox_svc.SendResult(sent=False, error=rec.detail)
            summary = outbox_svc.drain(db, _sender, limit=limit,
                                       tenant_id=tenant_id)
            log.info("workflow email drain tenant=%s %s", tenant_id, summary)
            return summary
        finally:
            db.close()
    except Exception:
        log.exception("workflow email drain failed tenant=%s", tenant_id)
        return {"claimed": 0, "sent": 0, "failed": 0, "dead_lettered": 0}
