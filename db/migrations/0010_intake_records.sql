-- =====================================================================
-- 0010_intake_records.sql — intake: student/supervisor records created
-- from self-built profiles, case creation, supervisor assignment
-- (12 Dec 2026). Idempotent: safe to re-run.
--
-- WHAT IT DOES
--   * research_students.program_id becomes nullable: the record is
--     created from a complete profile (registration number, faculty,
--     department, semester) before a program level is chosen; case
--     creation find-or-creates the per-department Program row and
--     links it. user_id links already exist since 0001
--     (research_students.user_id, supervisors.user_id, both UNIQUE).
--   * research_students.semester: synced from the profile.
--   * research_cases.program_level: MS / MPhil / PhD chosen at intake.
--   No new tables, so no new RLS policies are needed (0003 policies
--   already cover research_students / supervisors / co_supervisors /
--   research_cases).
--
-- APPLY: Supabase SQL Editor (production branch), run whole file once.
-- Until it runs, intake endpoints (and profile saves that would sync
-- a record) return an honest 503 ("database migration has not been
-- applied yet"); login is unaffected.
-- =====================================================================

ALTER TABLE research_students ALTER COLUMN program_id DROP NOT NULL;
ALTER TABLE research_students ADD COLUMN IF NOT EXISTS semester INTEGER;
ALTER TABLE research_cases ADD COLUMN IF NOT EXISTS program_level VARCHAR(20);

-- Verify (optional):
-- SELECT column_name, is_nullable FROM information_schema.columns
--  WHERE (table_name = 'research_students'
--         AND column_name IN ('program_id', 'semester'))
--     OR (table_name = 'research_cases' AND column_name = 'program_level');
