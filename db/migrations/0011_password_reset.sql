-- =====================================================================
-- 0011_password_reset.sql — password reset by email code (12 Dec 2026).
-- Idempotent: safe to re-run.
--
-- WHAT IT DOES
--   * users.reset_code_hash / reset_expires_at / reset_attempts /
--     reset_last_sent_at: purpose-separated from the signup
--     verification columns (migration 0007). Only the SHA-256 hash of
--     "reset:<user_id>:<6-digit code>" is stored; the code itself is
--     only ever emailed. 15-minute expiry, 5-try cap, 60s cooldown
--     are enforced in backend/app/routers/auth.py.
--
-- APPLY: Supabase SQL Editor (production branch), run whole file once.
-- Until it runs, POST /auth/forgot-password and /auth/reset-password
-- return the honest 503 "database migration has not been applied yet"
-- (Postgres 42703 handler in backend/app/main.py); login is unaffected.
-- =====================================================================

ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_code_hash VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_expires_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_last_sent_at TIMESTAMPTZ;

-- Verify (optional):
-- SELECT column_name, data_type FROM information_schema.columns
--  WHERE table_name = 'users'
--    AND column_name IN ('reset_code_hash','reset_expires_at',
--                        'reset_attempts','reset_last_sent_at')
--  ORDER BY column_name;
