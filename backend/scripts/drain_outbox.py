"""Drain the transactional outbox (borrow #5) — worker command.

Usage (from the repo root, with the production DATABASE_URL and the
Resend env vars set — same env the API service uses):

    python backend/scripts/drain_outbox.py [--limit 20]

Claims due messages and delivers them via the Resend adapter, with
retry + dead-lettering handled by services/outbox.py. Safe to run
from a cron: claiming is atomic, so concurrent drains cannot
double-deliver. Exits 0 even when nothing is due. Refuses to send
while email is not live (NOTIFICATION_MODE != live or
EMAIL_PROVIDER != resend) — messages simply stay queued.

No secrets are read from files; everything comes from the environment.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal  # noqa: E402
from app.services import outbox as outbox_svc  # noqa: E402
from app.services.notifications import EMAIL_PROVIDER, NotificationService  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Drain the ThesisTrack outbox.")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    service = NotificationService()
    if not service.is_live or EMAIL_PROVIDER != "resend":
        print("Email delivery is not live (NOTIFICATION_MODE != live or "
              "EMAIL_PROVIDER != resend); nothing delivered, messages stay queued.")
        return 0

    def _sender(row) -> outbox_svc.SendResult:
        rec = service._send_email_resend(row.recipient, row.event_type, row.title, row.body)
        if rec.status == "sent":
            return outbox_svc.SendResult(sent=True, provider_message_id=rec.external_id)
        return outbox_svc.SendResult(sent=False, error=rec.detail)

    db = SessionLocal()
    try:
        summary = outbox_svc.drain(db, _sender, limit=args.limit)
    finally:
        db.close()
    print(f"Outbox drain: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
