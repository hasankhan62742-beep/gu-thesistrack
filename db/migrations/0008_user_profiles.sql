-- 0008_user_profiles.sql — self-built user profiles.
--
-- The user_profiles table already exists (migration 0001: id, tenant_id,
-- user_id UNIQUE, designation, cnic_last4, office, bio, timestamps) and
-- already has ENABLE + FORCE row-level security with the tenant policy
-- user_profiles_tenant (migration 0003). This migration only adds the
-- profile-builder columns:
--   faculty_id          faculties.id the user belongs to (TEXT, like the
--                       other id columns in this schema)
--   department_id       departments.id (must belong to faculty_id —
--                       enforced in the API, see PATCH /auth/me/profile)
--   semester            student's current semester (1-12, API-enforced)
--   registration_number student's university registration number
--   avatar_data_url     profile picture as a data URL (image/jpeg or
--                       image/png, decoded size <= 300 KB — API-enforced;
--                       the client resizes to max 256x256 before sending)
--
-- Idempotent: safe to re-run. Existing rows (if any) keep their data;
-- new columns are nullable. Login does not touch this table, so accounts
-- keep working whether or not this migration has run yet.
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS faculty_id TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS department_id TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS semester INTEGER;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS registration_number TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS avatar_data_url TEXT;
