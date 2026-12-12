-- =====================================================================
-- 0013_rls_bootstrap_empty_context.sql — RLS bootstrap fix (12 Dec 2026).
-- Idempotent: safe to re-run.
--
-- ROOT CAUSE (proven live + reproduced on local Postgres): the two
-- unauthenticated bootstrap policies tested
--   current_setting('app.tenant_id', true) IS NULL
-- but an unset custom GUC is NOT reliably NULL: through the Supabase
-- pooler (and whenever anything has set the GUC to '' on the pooled
-- connection) it reads back as the empty string ''. '' IS NULL is
-- false, so the bootstrap SELECT matched zero rows and login under
-- the restricted thesistrack_app role returned 401 "Invalid email or
-- password" for correct credentials. The switch was rolled back.
--
-- FIX: treat '' exactly like NULL in both bootstrap policies via
-- NULLIF(current_setting('app.tenant_id', true), '') IS NULL.
-- Tenant policies (tenant_id = current_setting(...)) need no change:
-- '' matches no tenant, so they already fail closed.
--
-- Sweep note: these are the ONLY two policies in 0003/0005/0006/0009/
-- 0012 that test the context for NULL (verified by grep); every other
-- policy compares tenant_id (or id) for equality and fails closed on
-- both NULL and ''.
--
-- APPLY: Supabase SQL Editor (production branch), run whole file once,
-- BEFORE retrying the thesistrack_app DATABASE_URL switch. Safe to run
-- while the app still connects as the owner role (no behaviour change
-- for bypassing roles; login keeps working either way).
-- =====================================================================

-- users SELECT bootstrap (login / verify / reset look the account up
-- by email before any tenant is known; writes still require the
-- tenant policy from 0003).
DROP POLICY IF EXISTS users_select ON users;
CREATE POLICY users_select ON users FOR SELECT
    USING (tenant_id = current_setting('app.tenant_id', true)
           OR NULLIF(current_setting('app.tenant_id', true), '') IS NULL);

-- refresh_tokens SELECT bootstrap (refresh/logout resolve the token
-- row by hash before any tenant is known; tokens are hashed at rest,
-- writes still require the tenant policy from 0003).
DROP POLICY IF EXISTS refresh_tokens_bootstrap_select ON refresh_tokens;
CREATE POLICY refresh_tokens_bootstrap_select ON refresh_tokens
    FOR SELECT
    USING (NULLIF(current_setting('app.tenant_id', true), '') IS NULL
           OR tenant_id = current_setting('app.tenant_id', true));

-- Verify (optional): both policies must show the NULLIF pattern.
-- SELECT tablename, policyname, qual FROM pg_policies
--  WHERE schemaname = 'public'
--    AND policyname IN ('users_select', 'refresh_tokens_bootstrap_select');
