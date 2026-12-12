-- =====================================================================
-- 0012_examination_seal_rls.sql — examiner/viva/submissions wiring,
-- HMAC record seals, and RLS hardening (12 Dec 2026). Idempotent.
--
-- WHAT IT DOES
--   1. Evaluation lifecycle columns (draft/submitted, coordinator
--      release), viva result remarks, submission review columns.
--   2. record_seals table (HMAC tamper-evidence for BASR decisions and
--      viva results; NOT a legal signature) with tenant RLS.
--   3. RLS enabled+forced on the three reference tables that lacked it
--      (roles, permissions, role_permissions): SELECT for everyone,
--      no write policy (the app never writes them at runtime; seeds
--      run as the owner role). Plus a sweep: every other public table
--      gets ENABLE+FORCE, and any tenant-scoped table still missing a
--      policy gets the standard tenant policy. The document table is
--      thesis_documents (already RLS-enabled+forced since 0003).
--   4. refresh_tokens SELECT bootstrap policy: refresh/logout look a
--      token up by hash BEFORE any tenant is known (same documented
--      exception as users SELECT in 0003; tokens are hashed at rest).
--      The app sets app.tenant_id immediately after resolving the row,
--      before any write.
--   5. Restricted app role `thesistrack_app` (LOGIN, NOBYPASSRLS,
--      NOSUPERUSER, no DDL): SELECT/INSERT/UPDATE/DELETE on public app
--      tables + sequence usage; SELECT-only on the reference tables.
--      NO PASSWORD IS SET HERE — the administrator sets it in the SQL
--      Editor and switches Render's DATABASE_URL to this role (see
--      docs/DEPLOYMENT.md). Until then the app keeps working on the
--      existing connection; nothing in this file breaks login.
--
-- APPLY: Supabase SQL Editor (production branch), run whole file once.
-- =====================================================================

-- --- 1. Examination / submission columns ----------------------------
ALTER TABLE evaluation_reports
    ADD COLUMN IF NOT EXISTS status VARCHAR(30) NOT NULL DEFAULT 'draft';
ALTER TABLE evaluation_reports ADD COLUMN IF NOT EXISTS released_at TIMESTAMPTZ;
ALTER TABLE evaluation_reports ADD COLUMN IF NOT EXISTS released_by VARCHAR(36)
    REFERENCES users(id);
ALTER TABLE viva_results ADD COLUMN IF NOT EXISTS remarks TEXT;
ALTER TABLE thesis_submissions ADD COLUMN IF NOT EXISTS reviewed_by VARCHAR(36)
    REFERENCES users(id);
ALTER TABLE thesis_submissions ADD COLUMN IF NOT EXISTS review_comment TEXT;
ALTER TABLE thesis_submissions ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
ALTER TABLE synopsis_submissions ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;

-- --- 2. Record seals -------------------------------------------------
CREATE TABLE IF NOT EXISTS record_seals (
    id VARCHAR(36) NOT NULL PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    case_id VARCHAR(36) NOT NULL REFERENCES research_cases(id),
    record_type VARCHAR(30) NOT NULL,
    record_id VARCHAR(36) NOT NULL,
    seal VARCHAR(128) NOT NULL,
    prev_seal VARCHAR(128),
    sealed_by VARCHAR(36) REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_seal_tenant_record
        UNIQUE (tenant_id, record_type, record_id)
);
CREATE INDEX IF NOT EXISTS ix_record_seals_case ON record_seals (case_id);
CREATE INDEX IF NOT EXISTS ix_record_seals_record ON record_seals (record_id);
CREATE INDEX IF NOT EXISTS ix_record_seals_tenant ON record_seals (tenant_id);

CREATE TABLE IF NOT EXISTS ticket_replies (
    id VARCHAR(36) NOT NULL PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    ticket_id VARCHAR(36) NOT NULL REFERENCES support_tickets(id),
    author_id VARCHAR(36) NOT NULL REFERENCES users(id),
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_ticket_replies_ticket ON ticket_replies (ticket_id);
CREATE INDEX IF NOT EXISTS ix_ticket_replies_tenant ON ticket_replies (tenant_id);

-- --- 3. RLS sweep ----------------------------------------------------
-- Reference data: readable by the app, writable by nobody at runtime.
DO $$
DECLARE t TEXT;
BEGIN
  FOREACH t IN ARRAY ARRAY['roles', 'permissions', 'role_permissions'] LOOP
    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'public' AND table_name = t) THEN
      EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
      EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
      EXECUTE format('DROP POLICY IF EXISTS %I ON %I', t || '_select', t);
      EXECUTE format(
        'CREATE POLICY %I ON %I FOR SELECT USING (true)', t || '_select', t);
    END IF;
  END LOOP;
END $$;

-- Every public table: ENABLE + FORCE. Tenant-scoped tables that still
-- have no policy at all get the standard tenant policy (existing
-- row-scoped policies from 0003/0005/0006/0009 are left untouched).
DO $$
DECLARE r RECORD;
BEGIN
  FOR r IN
    SELECT tablename FROM pg_tables WHERE schemaname = 'public'
  LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', r.tablename);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', r.tablename);
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = 'public' AND table_name = r.tablename
                 AND column_name = 'tenant_id')
       AND NOT EXISTS (SELECT 1 FROM pg_policies
                       WHERE schemaname = 'public'
                         AND tablename = r.tablename) THEN
      EXECUTE format(
        'CREATE POLICY %I ON %I FOR ALL '
        'USING (tenant_id = current_setting(''app.tenant_id'', true)) '
        'WITH CHECK (tenant_id = current_setting(''app.tenant_id'', true))',
        r.tablename || '_tenant', r.tablename);
    END IF;
  END LOOP;
END $$;

ALTER TABLE ticket_replies ENABLE ROW LEVEL SECURITY;
ALTER TABLE ticket_replies FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS ticket_replies_tenant ON ticket_replies;
CREATE POLICY ticket_replies_tenant ON ticket_replies FOR ALL
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

-- record_seals tenant policy (explicit, in case the sweep ran before
-- the table existed in some environment).
ALTER TABLE record_seals ENABLE ROW LEVEL SECURITY;
ALTER TABLE record_seals FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS record_seals_tenant ON record_seals;
CREATE POLICY record_seals_tenant ON record_seals FOR ALL
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

-- --- 4. Refresh-token bootstrap SELECT -------------------------------
-- Refresh/logout resolve the token row by hash before any tenant
-- context exists. Permissive policies OR together, so this only adds
-- the context-free SELECT; writes still require the tenant policy.
DROP POLICY IF EXISTS refresh_tokens_bootstrap_select ON refresh_tokens;
CREATE POLICY refresh_tokens_bootstrap_select ON refresh_tokens
    FOR SELECT
    USING (current_setting('app.tenant_id', true) IS NULL
           OR tenant_id = current_setting('app.tenant_id', true));

-- --- 5. Restricted application role ----------------------------------
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'thesistrack_app') THEN
    CREATE ROLE thesistrack_app LOGIN NOBYPASSRLS NOSUPERUSER
        NOCREATEDB NOCREATEROLE NOREPLICATION;
  END IF;
END $$;
ALTER ROLE thesistrack_app LOGIN NOBYPASSRLS NOSUPERUSER
    NOCREATEDB NOCREATEROLE NOREPLICATION;

GRANT USAGE ON SCHEMA public TO thesistrack_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA public TO thesistrack_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO thesistrack_app;
-- Reference data is read-only for the app role.
REVOKE INSERT, UPDATE, DELETE
    ON roles, permissions, role_permissions FROM thesistrack_app;
-- Future tables created by the owner (migrations) are usable too.
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO thesistrack_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO thesistrack_app;

-- Verify (optional):
-- SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname='public'
--   AND rowsecurity = false;  -- must return 0 rows
-- SELECT rolname, rolbypassrls, rolsuper FROM pg_roles
--   WHERE rolname = 'thesistrack_app';  -- f | f
