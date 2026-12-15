"""Viva times in emails/notifications are Pakistan time with AM/PM.

Regression: owner picked 16 Dec 2026 12:16 AM PKT; the email showed
7:16 because the stored UTC clock was formatted with no timezone.
"""
from datetime import datetime, timezone

from backend.app.routers.viva import format_pkt


def test_midnight_pkt_not_utc():
    # 12:16 AM PKT 16 Dec = 19:16 UTC 15 Dec.
    dt = datetime(2026, 12, 15, 19, 16, tzinfo=timezone.utc)
    assert format_pkt(dt) == "16 Dec 2026, 12:16 AM PKT"


def test_midday_pkt():
    dt = datetime(2026, 12, 16, 7, 16, tzinfo=timezone.utc)
    assert format_pkt(dt) == "16 Dec 2026, 12:16 PM PKT"


def test_naive_db_value_treated_as_utc():
    dt = datetime(2026, 12, 15, 19, 16)
    assert format_pkt(dt) == "16 Dec 2026, 12:16 AM PKT"
