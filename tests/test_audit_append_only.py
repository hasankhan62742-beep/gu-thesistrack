"""Append-only audit trail (borrow #3).

The Postgres trigger lives in db/migrations/0004_audit_append_only.sql.
Postgres is not available in this harness, so the tests install the
equivalent SQLite trigger (same semantics: BEFORE UPDATE OR DELETE
raises) and verify the behaviour the migration promises. Live
Postgres verification of the real migration is still pending (see
docs/IMPLEMENTATION_REPORT.md).
"""
import pytest
from sqlalchemy import text

from _api_helpers import build_client, admin_h, stu1_h
import app.models as models

# SQLite equivalent of migration 0004 (same rule, different dialect).
# SQLite triggers fire on ONE event only, so the rule needs two
# triggers (one BEFORE UPDATE, one BEFORE DELETE).
SQLITE_TRIGGERS = [
    """
    CREATE TRIGGER trg_audit_logs_append_only_upd
    BEFORE UPDATE ON audit_logs
    FOR EACH ROW BEGIN
      SELECT RAISE(ABORT, 'audit_logs is append-only');
    END;
    """,
    """
    CREATE TRIGGER trg_audit_logs_append_only_del
    BEFORE DELETE ON audit_logs
    FOR EACH ROW BEGIN
      SELECT RAISE(ABORT, 'audit_logs is append-only');
    END;
    """,
]


@pytest.fixture()
def api():
    client, db, ids = build_client()
    for trigger_sql in SQLITE_TRIGGERS:
        db.execute(text(trigger_sql))
    db.commit()
    yield client, db, ids


def test_migration_0004_defines_append_only_trigger():
    sql = open("db/migrations/0004_audit_append_only.sql").read()
    assert "BEFORE UPDATE OR DELETE" in sql
    assert "audit_logs" in sql
    assert "RAISE EXCEPTION" in sql
    assert "trg_audit_logs_append_only" in sql


def test_audit_insert_works(api):
    client, db, ids = api
    db.add(models.AuditLog(tenant_id="t-gu", actor_id="u-admin", action="test.insert",
                           resource_type="case", resource_id="case-1"))
    db.commit()
    assert db.query(models.AuditLog).filter(models.AuditLog.action == "test.insert").count() == 1


def test_audit_update_rejected(api):
    client, db, ids = api
    row = models.AuditLog(tenant_id="t-gu", actor_id="u-admin", action="test.update",
                          resource_type="case", resource_id="case-1")
    db.add(row)
    db.commit()
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("UPDATE audit_logs SET action='tampered' WHERE id=:id"),
                   {"id": row.id})
        db.commit()
    db.rollback()
    assert db.query(models.AuditLog).filter(models.AuditLog.id == row.id).first().action == "test.update"


def test_audit_delete_rejected(api):
    client, db, ids = api
    row = models.AuditLog(tenant_id="t-gu", actor_id="u-admin", action="test.delete",
                          resource_type="case", resource_id="case-1")
    db.add(row)
    db.commit()
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("DELETE FROM audit_logs WHERE id=:id"), {"id": row.id})
        db.commit()
    db.rollback()
    assert db.query(models.AuditLog).filter(models.AuditLog.id == row.id).count() == 1


def test_existing_audit_writes_still_work(api):
    """Login + BASR decision audit writes (the two existing writers)
    must keep working with the trigger installed."""
    client, db, ids = api
    from datetime import date
    db.add(models.BasrMeeting(id="m-1", tenant_id="t-gu", meeting_ref="BASR-1",
                              meeting_date=date(2026, 12, 11)))
    db.flush()
    db.add(models.BasrAgendaItem(id="ag-1", tenant_id="t-gu", meeting_id="m-1",
                                 case_id="case-1", agenda_no=1, item_type="synopsis"))
    # Case must sit in a BASR stage submitted/under review for a
    # decision to be recordable (workflow wiring, 12 Dec 2026).
    case = db.query(models.ResearchCase).filter(
        models.ResearchCase.id == "case-1").first()
    case.current_stage_order = 9
    case.current_status = "under_review"
    db.commit()
    # BASR decision endpoint writes an AuditLog row directly.
    r = client.post("/api/v1/basr/decisions", json={
        "agenda_item_id": "ag-1", "case_id": "case-1", "meeting_id": "m-1",
        "decision_type": "approved", "decision_date": "2026-12-11",
        "approval_ref": "GU-BASR/2026/001", "decision_maker": "Director BASR",
        "remarks": "test"}, headers=admin_h())
    assert r.status_code == 201, r.text
    assert db.query(models.AuditLog).filter(
        models.AuditLog.action == "basr.decision").count() == 1
