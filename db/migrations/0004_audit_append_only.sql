-- =====================================================================
-- 0004_audit_append_only.sql — append-only audit trail (Borrow #3).
--
-- Pattern: PGSMS migration 20260726130000 + src/lib/audit/lifecycle.ts
-- (MIT, "Team DevOps") — pattern adapted, not copied. PGSMS enforces
-- append-only with a BEFORE UPDATE OR DELETE trigger on its
-- lifecycle_audit_events table; we apply the same trigger to our
-- existing audit_logs table (the table write_audit() already writes).
--
-- A trigger, not just app discipline, because the audit log is the
-- record a tamperer would most want to edit: any UPDATE or DELETE on
-- audit_logs now raises, on every connection, including psql / direct
-- SQL. INSERT stays open (the app must keep writing events).
--
-- APPLY: psql $DATABASE_URL -v ON_ERROR_STOP=1 -f db/migrations/0004_audit_append_only.sql
-- VERIFY: UPDATE audit_logs SET action='x' WHERE ...  -> ERROR
--         DELETE FROM audit_logs WHERE ...             -> ERROR
--         INSERT INTO audit_logs (...) VALUES (...)    -> ok
-- =====================================================================

CREATE OR REPLACE FUNCTION audit_logs_append_only()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only: % is forbidden (audit row %)',
        TG_OP, COALESCE(OLD.id::text, 'unknown');
    RETURN NULL;  -- unreachable; RAISE always aborts
END;
$$;

DROP TRIGGER IF EXISTS trg_audit_logs_append_only ON audit_logs;
CREATE TRIGGER trg_audit_logs_append_only
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION audit_logs_append_only();

-- Defence in depth with migration 0003 (RLS): the audit table is also
-- tenant-scoped at the RLS layer; the trigger binds even for the table
-- owner, so neither layer alone can be bypassed by a single bug.
