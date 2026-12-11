"""Notifications: in-app (real), email/WhatsApp (adapter — DEMO mode
simulates and never claims delivery)."""
from fastapi import APIRouter, Depends
from ..auth import CurrentUser, get_current_user
from ..services.notifications import NotificationService, NOTIFICATION_EVENTS, verify_whatsapp_signature

router = APIRouter(prefix="/notifications", tags=["notifications"])
_service = NotificationService()

@router.get("/events")
def events(user: CurrentUser = Depends(get_current_user)):
    return {"events": NOTIFICATION_EVENTS, "mode": _service.mode,
            "note": "DEMO mode: email/WhatsApp are simulated, never claimed as delivered."}

@router.post("/send-in-app")
def send_in_app(user_id: str, event_type: str, title: str, body: str,
                user: CurrentUser = Depends(get_current_user)):
    msg = _service.send_in_app(user_id, event_type, title, body)
    return {"status": msg.status, "channel": msg.channel, "detail": msg.detail}

@router.post("/send-whatsapp")
def send_whatsapp(phone: str, event_type: str, title: str, body: str, consent: bool = False,
                  verified: bool = False, user: CurrentUser = Depends(get_current_user)):
    msg = _service.send_whatsapp(phone, event_type, title, body, consent=consent, verified=verified)
    return {"status": msg.status, "channel": msg.channel, "detail": msg.detail}

@router.post("/whatsapp/webhook-verify")
def webhook_verify(payload: bytes, signature: str):
    # Signature verification helper; returns False when no secret configured.
    return {"valid": verify_whatsapp_signature(payload, signature)}
