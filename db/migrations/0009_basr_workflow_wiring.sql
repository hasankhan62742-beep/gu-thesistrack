-- =====================================================================
-- 0009_basr_workflow_wiring.sql — BASR decisions + workflow transitions
-- wired live (12 Dec 2026). Idempotent: safe to re-run.
--
-- WHAT IT DOES
--   * research_cases.current_stage_order (1-28) + stage_entered_at:
--     the stored workflow position becomes the source of truth
--     (progress_percent is derived from it, never the reverse).
--     Backfilled from workflow_stages when linked, else from the old
--     progress_percent formula, else stage 1. Cases already submitted/
--     under review with no stage link are placed at BASR stage 9 so
--     they appear in the BASR queue.
--   * basr_decisions: agenda_item_id / meeting_id become optional
--     (a decision may be recorded before a meeting exists) and a
--     conditions column is added for approved_with_conditions.
--   * case_stage_history: append-only transition trail.
--   * case_comments: persisted case discussion.
--   * RLS (enable + force + tenant policy) on the two new tables,
--     matching migration 0003.
--
-- APPLY: Supabase SQL Editor (production branch), run whole file once.
-- Until it runs, the new endpoints return an honest 503
-- ("database migration has not been applied yet"); login is unaffected.
-- =====================================================================

-- --- Stored workflow position ---------------------------------------
ALTER TABLE research_cases
    ADD COLUMN IF NOT EXISTS current_stage_order INTEGER NOT NULL DEFAULT 1;
ALTER TABLE research_cases
    ADD COLUMN IF NOT EXISTS stage_entered_at TIMESTAMPTZ;

-- Backfill only rows still at the default that carry better evidence.
UPDATE research_cases c
SET current_stage_order = ws.order_index
FROM workflow_stages ws
WHERE c.current_stage_id = ws.id
  AND ws.order_index BETWEEN 1 AND 28
  AND c.current_stage_order = 1
  AND ws.order_index <> 1;

UPDATE research_cases
SET current_stage_order = 9
WHERE current_stage_order = 1
  AND current_status IN ('submitted', 'under_review');

UPDATE research_cases
SET current_stage_order = LEAST(28, GREATEST(1,
        ROUND((progress_percent::numeric / 100) * 28)::int + 1))
WHERE current_stage_order = 1
  AND progress_percent > 0
  AND current_status NOT IN ('submitted', 'under_review');

UPDATE research_cases
SET stage_entered_at = COALESCE(stage_entered_at, updated_at, created_at, now())
WHERE stage_entered_at IS NULL;

-- --- BASR decisions: optional meeting/agenda + conditions -----------
ALTER TABLE basr_decisions ALTER COLUMN agenda_item_id DROP NOT NULL;
ALTER TABLE basr_decisions ALTER COLUMN meeting_id DROP NOT NULL;
ALTER TABLE basr_decisions ADD COLUMN IF NOT EXISTS conditions TEXT;

-- --- Stage history ---------------------------------------------------
CREATE TABLE IF NOT EXISTS case_stage_history (
    id VARCHAR(36) NOT NULL PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    case_id VARCHAR(36) NOT NULL REFERENCES research_cases(id),
    from_stage_order INTEGER,
    to_stage_order INTEGER NOT NULL,
    action VARCHAR(50) NOT NULL,
    actor_id VARCHAR(36) NOT NULL REFERENCES users(id),
    actor_email VARCHAR(255),
    reason TEXT,
    is_override BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_case_stage_history_case
    ON case_stage_history (case_id);
CREATE INDEX IF NOT EXISTS ix_case_stage_history_tenant
    ON case_stage_history (tenant_id);

-- --- Case comments ---------------------------------------------------
CREATE TABLE IF NOT EXISTS case_comments (
    id VARCHAR(36) NOT NULL PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    case_id VARCHAR(36) NOT NULL REFERENCES research_cases(id),
    author_id VARCHAR(36) NOT NULL REFERENCES users(id),
    author_name VARCHAR(255),
    author_role VARCHAR(100),
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_case_comments_case ON case_comments (case_id);
CREATE INDEX IF NOT EXISTS ix_case_comments_tenant ON case_comments (tenant_id);

-- --- RLS on the new tables (same tenant policy as migration 0003) ---
ALTER TABLE case_stage_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_stage_history FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS case_stage_history_tenant ON case_stage_history;
CREATE POLICY case_stage_history_tenant ON case_stage_history
    FOR ALL
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

ALTER TABLE case_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_comments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS case_comments_tenant ON case_comments;
CREATE POLICY case_comments_tenant ON case_comments
    FOR ALL
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

-- Verify (optional):
-- SELECT column_name FROM information_schema.columns
--  WHERE table_name IN ('research_cases','basr_decisions')
--    AND column_name IN ('current_stage_order','stage_entered_at','conditions');
-- SELECT count(*) FROM case_stage_history; SELECT count(*) FROM case_comments;
