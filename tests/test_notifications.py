"""Notifications list endpoint: tenant-scoped, students see only their own."""
import pytest

from _api_helpers import build_client, admin_h, stu1_h, stu2_h, other_h
import app.models as models


@pytest.fixture()
def api():
    client, db, ids = build_client()
    # one stored notification for the t-gu student
    db.add(models.Notification(
        id="notif-1", tenant_id="t-gu", user_id="u-stu1", case_id="case-1",
        event_type="case_submitted", channel="in_app",
        title="Case submitted", body="Your case was submitted.", status="sent"))
    db.commit()
    yield client, db, ids


def test_notifications_list_unauthenticated_401(api):
    client, db, ids = api
    assert client.get("/api/v1/notifications").status_code == 401


def test_notifications_list_scoped(api):
    client, db, ids = api
    assert len(client.get("/api/v1/notifications", headers=stu1_h()).json()) == 1
    assert client.get("/api/v1/notifications", headers=stu2_h()).json() == []
    assert client.get("/api/v1/notifications", headers=other_h()).json() == []
    # Notifications are personal: even admin sees only their own rows,
    # so the unread badge can always be cleared by marking read.
    assert client.get("/api/v1/notifications", headers=admin_h()).json() == []


def test_read_all_clears_unread_badge(api):
    client, db, ids = api
    rows = client.get("/api/v1/notifications", headers=stu1_h()).json()
    assert sum(1 for r in rows if r["read_at"] is None) == 1
    res = client.post("/api/v1/notifications/read-all", headers=stu1_h())
    assert res.status_code == 200 and res.json()["updated"] == 1
    rows = client.get("/api/v1/notifications", headers=stu1_h()).json()
    assert sum(1 for r in rows if r["read_at"] is None) == 0


def test_notifications_empty_db_returns_empty_list(api):
    client, db, ids = api
    db.query(models.Notification).delete()
    db.commit()
    assert client.get("/api/v1/notifications", headers=admin_h()).json() == []
