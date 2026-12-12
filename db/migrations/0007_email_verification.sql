-- 0007_email_verification.sql — self-signup email verification.
--
-- Adds the verification-code state to users:
--   verification_code_hash    SHA-256 hex of "<user_id>:<6-digit code>"
--                             (per-user salt = user id; the code itself is
--                             never stored, only emailed to the user)
--   verification_expires_at   code expiry (15 minutes after issue)
--   verification_attempts     wrong-code tries against the current code
--                             (code is invalidated at 5)
--   verification_last_sent_at last code email sent (60s resend cooldown)
--
-- Idempotent: safe to re-run. Existing accounts (e.g. the seeded admin,
-- is_verified = true) are unaffected — all new columns are nullable /
-- defaulted and only self-signup accounts ever carry a code.
ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_code_hash VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_expires_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_last_sent_at TIMESTAMPTZ;
