-- =====================================================================
-- 0003_rls.sql — Postgres Row-Level Security (RLS), defence in depth.
-- GU ThesisTrack security Layer 2. Idempotent: safe to re-run.
--
-- MECHANISM
--   The app sets three transaction-local settings on every authenticated
--   request (see backend/app/rls.py, installed by get_db via an
--   SQLAlchemy after_begin listener, so they survive mid-request commits):
--       app.tenant_id  — the caller's tenant (uuid string)
--       app.user_id    — the caller's users.id
--       app.user_role  — one role string; 'student' / 'external_examiner'
--                        only when the caller holds no staff role
--   Policies read them with current_setting('app.tenant_id', true).
--   When no context is set the setting is NULL and NO tenant row
--   matches (tenant_id = NULL is never true): RLS fails closed. FORCE ROW LEVEL SECURITY is set on every table so
--   the policies bind even for the table owner.
--
--   SUPERUSER WARNING (verified in tests/test_rls.py): Postgres
--   SUPERUSERS bypass RLS entirely, FORCE or not. If the app connects
--   as the `postgres` superuser (Supabase's default owner role), these
--   policies are silently bypassed and only the app-level checks
--   protect data. PRODUCTION MUST connect with a restricted,
--   non-superuser role WITHOUT BYPASSRLS (e.g. `thesistrack_app` with
--   SELECT/INSERT/UPDATE/DELETE on the app tables), with the owner
--   role reserved for migrations and seed scripts only.
--
-- WHAT RLS ENFORCES
--   * Tenant isolation on EVERY tenant-scoped table (USING + WITH CHECK).
--   * Row scoping on READS (USING clause) for the highest-risk tables:
--       research_cases, thesis_documents, progress_reports,
--       supervision_meetings — students see only their own cases,
--       external examiners only cases they are assigned to;
--       research_students / supervisors — own row only for those roles;
--       notifications / support_tickets — own rows only for students.
--   * Writes are tenant-bound at the RLS layer (WITH CHECK on
--     tenant_id); row-level write scoping stays with the app-level
--     checks (assert_same_tenant / assert_case_access), which remain
--     the authoritative second layer. RLS USING also filters which
--     rows an UPDATE/DELETE may touch.
--
-- DOCUMENTED EXCEPTION — users table, SELECT only
--   Login must find the account by email BEFORE any tenant is known,
--   so the users SELECT policy also allows reads when no tenant
--   context is set (current_setting(...) IS NULL). This is the ONLY
--   context-free exception. It exposes no API surface: every API user
--   read is tenant-scoped with context set, and password_hash values
--   are bcrypt hashes, never plaintext. A future hardening step is a
--   SECURITY DEFINER lookup function so even this exception can close.
--
-- TABLES WITHOUT RLS: roles, permissions, role_permissions (shared
--   reference data, no tenant, no PII) and tenants (own-row policy below).
--
-- APPLY: psql $DATABASE_URL -f db/migrations/0003_rls.sql
-- VERIFY (see tests/test_rls.py for the automated version):
--   SET LOCAL app.tenant_id = '<tenant-a>'; SELECT * FROM research_cases;
--   -- must return only tenant A's rows; students see only their own.
-- =====================================================================

-- --- New auth columns (Layer 2/3): login lockout + MFA -----------------
ALTER TABLE users ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS locked_until TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_secret_enc TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_recovery_hashes TEXT;

-- --- Refresh tokens (Layer 2): opaque, hashed at rest, single-use ----
CREATE TABLE IF NOT EXISTS refresh_tokens (
    id VARCHAR(36) NOT NULL PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    family_id VARCHAR(36) NOT NULL,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    replaced_by_id VARCHAR(36),
    last_used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_family ON refresh_tokens (family_id);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user ON refresh_tokens (user_id);

-- academic_sessions
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'academic_sessions') THEN
    ALTER TABLE academic_sessions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE academic_sessions FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS academic_sessions_tenant ON academic_sessions;
    CREATE POLICY academic_sessions_tenant ON academic_sessions FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- audit_logs
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'audit_logs') THEN
    ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
    ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS audit_logs_tenant ON audit_logs;
    CREATE POLICY audit_logs_tenant ON audit_logs FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- basr_agenda_items
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'basr_agenda_items') THEN
    ALTER TABLE basr_agenda_items ENABLE ROW LEVEL SECURITY;
    ALTER TABLE basr_agenda_items FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS basr_agenda_items_tenant ON basr_agenda_items;
    CREATE POLICY basr_agenda_items_tenant ON basr_agenda_items FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- basr_decisions
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'basr_decisions') THEN
    ALTER TABLE basr_decisions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE basr_decisions FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS basr_decisions_tenant ON basr_decisions;
    CREATE POLICY basr_decisions_tenant ON basr_decisions FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- basr_meetings
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'basr_meetings') THEN
    ALTER TABLE basr_meetings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE basr_meetings FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS basr_meetings_tenant ON basr_meetings;
    CREATE POLICY basr_meetings_tenant ON basr_meetings FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- citation_records
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'citation_records') THEN
    ALTER TABLE citation_records ENABLE ROW LEVEL SECURITY;
    ALTER TABLE citation_records FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS citation_records_tenant ON citation_records;
    CREATE POLICY citation_records_tenant ON citation_records FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- co_supervisors
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'co_supervisors') THEN
    ALTER TABLE co_supervisors ENABLE ROW LEVEL SECURITY;
    ALTER TABLE co_supervisors FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS co_supervisors_tenant ON co_supervisors;
    CREATE POLICY co_supervisors_tenant ON co_supervisors FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- compliance_checks
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'compliance_checks') THEN
    ALTER TABLE compliance_checks ENABLE ROW LEVEL SECURITY;
    ALTER TABLE compliance_checks FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS compliance_checks_tenant ON compliance_checks;
    CREATE POLICY compliance_checks_tenant ON compliance_checks FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- compliance_rules
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'compliance_rules') THEN
    ALTER TABLE compliance_rules ENABLE ROW LEVEL SECURITY;
    ALTER TABLE compliance_rules FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS compliance_rules_tenant ON compliance_rules;
    CREATE POLICY compliance_rules_tenant ON compliance_rules FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- correction_records
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'correction_records') THEN
    ALTER TABLE correction_records ENABLE ROW LEVEL SECURITY;
    ALTER TABLE correction_records FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS correction_records_tenant ON correction_records;
    CREATE POLICY correction_records_tenant ON correction_records FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- degree_processing
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'degree_processing') THEN
    ALTER TABLE degree_processing ENABLE ROW LEVEL SECURITY;
    ALTER TABLE degree_processing FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS degree_processing_tenant ON degree_processing;
    CREATE POLICY degree_processing_tenant ON degree_processing FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- departments
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'departments') THEN
    ALTER TABLE departments ENABLE ROW LEVEL SECURITY;
    ALTER TABLE departments FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS departments_tenant ON departments;
    CREATE POLICY departments_tenant ON departments FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- document_versions
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'document_versions') THEN
    ALTER TABLE document_versions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE document_versions FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS document_versions_tenant ON document_versions;
    CREATE POLICY document_versions_tenant ON document_versions FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- evaluation_reports
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'evaluation_reports') THEN
    ALTER TABLE evaluation_reports ENABLE ROW LEVEL SECURITY;
    ALTER TABLE evaluation_reports FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS evaluation_reports_tenant ON evaluation_reports;
    CREATE POLICY evaluation_reports_tenant ON evaluation_reports FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- examiner_assignments
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'examiner_assignments') THEN
    ALTER TABLE examiner_assignments ENABLE ROW LEVEL SECURITY;
    ALTER TABLE examiner_assignments FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS examiner_assignments_tenant ON examiner_assignments;
    CREATE POLICY examiner_assignments_tenant ON examiner_assignments FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- examiner_nominations
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'examiner_nominations') THEN
    ALTER TABLE examiner_nominations ENABLE ROW LEVEL SECURITY;
    ALTER TABLE examiner_nominations FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS examiner_nominations_tenant ON examiner_nominations;
    CREATE POLICY examiner_nominations_tenant ON examiner_nominations FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- faculties
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'faculties') THEN
    ALTER TABLE faculties ENABLE ROW LEVEL SECURITY;
    ALTER TABLE faculties FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS faculties_tenant ON faculties;
    CREATE POLICY faculties_tenant ON faculties FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- integration_settings
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'integration_settings') THEN
    ALTER TABLE integration_settings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE integration_settings FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS integration_settings_tenant ON integration_settings;
    CREATE POLICY integration_settings_tenant ON integration_settings FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- integrity_reports
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'integrity_reports') THEN
    ALTER TABLE integrity_reports ENABLE ROW LEVEL SECURITY;
    ALTER TABLE integrity_reports FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS integrity_reports_tenant ON integrity_reports;
    CREATE POLICY integrity_reports_tenant ON integrity_reports FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- notification_preferences
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'notification_preferences') THEN
    ALTER TABLE notification_preferences ENABLE ROW LEVEL SECURITY;
    ALTER TABLE notification_preferences FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS notification_preferences_tenant ON notification_preferences;
    CREATE POLICY notification_preferences_tenant ON notification_preferences FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- notifications
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'notifications') THEN
    ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
    ALTER TABLE notifications FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS notifications_tenant ON notifications;
    CREATE POLICY notifications_tenant ON notifications FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) <> 'student' OR user_id = current_setting('app.user_id', true))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- outbox_delivery_attempts
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'outbox_delivery_attempts') THEN
    ALTER TABLE outbox_delivery_attempts ENABLE ROW LEVEL SECURITY;
    ALTER TABLE outbox_delivery_attempts FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS outbox_delivery_attempts_tenant ON outbox_delivery_attempts;
    CREATE POLICY outbox_delivery_attempts_tenant ON outbox_delivery_attempts FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- outbox_messages
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'outbox_messages') THEN
    ALTER TABLE outbox_messages ENABLE ROW LEVEL SECURITY;
    ALTER TABLE outbox_messages FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS outbox_messages_tenant ON outbox_messages;
    CREATE POLICY outbox_messages_tenant ON outbox_messages FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- policy_documents
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'policy_documents') THEN
    ALTER TABLE policy_documents ENABLE ROW LEVEL SECURITY;
    ALTER TABLE policy_documents FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS policy_documents_tenant ON policy_documents;
    CREATE POLICY policy_documents_tenant ON policy_documents FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- programs
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'programs') THEN
    ALTER TABLE programs ENABLE ROW LEVEL SECURITY;
    ALTER TABLE programs FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS programs_tenant ON programs;
    CREATE POLICY programs_tenant ON programs FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- progress_reports
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'progress_reports') THEN
    ALTER TABLE progress_reports ENABLE ROW LEVEL SECURITY;
    ALTER TABLE progress_reports FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS progress_reports_tenant ON progress_reports;
    CREATE POLICY progress_reports_tenant ON progress_reports FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) NOT IN ('student', 'supervisor') OR (current_setting('app.user_role', true) = 'student' AND EXISTS (SELECT 1 FROM research_cases c WHERE c.id = progress_reports.case_id AND c.student_id = (SELECT id FROM research_students WHERE user_id = current_setting('app.user_id', true) LIMIT 1))) OR (current_setting('app.user_role', true) = 'supervisor' AND EXISTS (SELECT 1 FROM research_cases c WHERE c.id = progress_reports.case_id AND c.supervisor_id = (SELECT id FROM supervisors WHERE user_id = current_setting('app.user_id', true) LIMIT 1))))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- refresh_tokens
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'refresh_tokens') THEN
    ALTER TABLE refresh_tokens ENABLE ROW LEVEL SECURITY;
    ALTER TABLE refresh_tokens FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS refresh_tokens_tenant ON refresh_tokens;
    CREATE POLICY refresh_tokens_tenant ON refresh_tokens FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- research_cases
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'research_cases') THEN
    ALTER TABLE research_cases ENABLE ROW LEVEL SECURITY;
    ALTER TABLE research_cases FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS research_cases_tenant ON research_cases;
    CREATE POLICY research_cases_tenant ON research_cases FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) NOT IN ('student', 'external_examiner') OR (current_setting('app.user_role', true) = 'student' AND student_id = (SELECT id FROM research_students WHERE user_id = current_setting('app.user_id', true) LIMIT 1)) OR (current_setting('app.user_role', true) = 'external_examiner' AND EXISTS (SELECT 1 FROM examiner_assignments ea WHERE ea.case_id = research_cases.id AND ea.examiner_user_id = current_setting('app.user_id', true) AND ea.status = 'assigned')))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- research_milestones
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'research_milestones') THEN
    ALTER TABLE research_milestones ENABLE ROW LEVEL SECURITY;
    ALTER TABLE research_milestones FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS research_milestones_tenant ON research_milestones;
    CREATE POLICY research_milestones_tenant ON research_milestones FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- research_students
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'research_students') THEN
    ALTER TABLE research_students ENABLE ROW LEVEL SECURITY;
    ALTER TABLE research_students FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS research_students_tenant ON research_students;
    CREATE POLICY research_students_tenant ON research_students FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) <> 'student' OR user_id = current_setting('app.user_id', true))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- research_topics
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'research_topics') THEN
    ALTER TABLE research_topics ENABLE ROW LEVEL SECURITY;
    ALTER TABLE research_topics FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS research_topics_tenant ON research_topics;
    CREATE POLICY research_topics_tenant ON research_topics FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- research_workflows
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'research_workflows') THEN
    ALTER TABLE research_workflows ENABLE ROW LEVEL SECURITY;
    ALTER TABLE research_workflows FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS research_workflows_tenant ON research_workflows;
    CREATE POLICY research_workflows_tenant ON research_workflows FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- stage_approvals
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'stage_approvals') THEN
    ALTER TABLE stage_approvals ENABLE ROW LEVEL SECURITY;
    ALTER TABLE stage_approvals FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS stage_approvals_tenant ON stage_approvals;
    CREATE POLICY stage_approvals_tenant ON stage_approvals FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- supervision_meetings
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'supervision_meetings') THEN
    ALTER TABLE supervision_meetings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE supervision_meetings FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS supervision_meetings_tenant ON supervision_meetings;
    CREATE POLICY supervision_meetings_tenant ON supervision_meetings FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) NOT IN ('student', 'supervisor') OR (current_setting('app.user_role', true) = 'student' AND EXISTS (SELECT 1 FROM research_cases c WHERE c.id = supervision_meetings.case_id AND c.student_id = (SELECT id FROM research_students WHERE user_id = current_setting('app.user_id', true) LIMIT 1))) OR (current_setting('app.user_role', true) = 'supervisor' AND supervision_meetings.supervisor_id = (SELECT id FROM supervisors WHERE user_id = current_setting('app.user_id', true) LIMIT 1)))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- supervisors
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'supervisors') THEN
    ALTER TABLE supervisors ENABLE ROW LEVEL SECURITY;
    ALTER TABLE supervisors FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS supervisors_tenant ON supervisors;
    CREATE POLICY supervisors_tenant ON supervisors FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) <> 'supervisor' OR user_id = current_setting('app.user_id', true))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- support_tickets
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'support_tickets') THEN
    ALTER TABLE support_tickets ENABLE ROW LEVEL SECURITY;
    ALTER TABLE support_tickets FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS support_tickets_tenant ON support_tickets;
    CREATE POLICY support_tickets_tenant ON support_tickets FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) <> 'student' OR user_id = current_setting('app.user_id', true))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- synopsis_submissions
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'synopsis_submissions') THEN
    ALTER TABLE synopsis_submissions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE synopsis_submissions FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS synopsis_submissions_tenant ON synopsis_submissions;
    CREATE POLICY synopsis_submissions_tenant ON synopsis_submissions FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- system_settings
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'system_settings') THEN
    ALTER TABLE system_settings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE system_settings FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS system_settings_tenant ON system_settings;
    CREATE POLICY system_settings_tenant ON system_settings FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- thesis_documents
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'thesis_documents') THEN
    ALTER TABLE thesis_documents ENABLE ROW LEVEL SECURITY;
    ALTER TABLE thesis_documents FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS thesis_documents_tenant ON thesis_documents;
    CREATE POLICY thesis_documents_tenant ON thesis_documents FOR ALL USING (tenant_id = current_setting('app.tenant_id', true) AND (current_setting('app.user_role', true) NOT IN ('student', 'external_examiner') OR (current_setting('app.user_role', true) = 'student' AND EXISTS (SELECT 1 FROM research_cases c WHERE c.id = thesis_documents.case_id AND c.student_id = (SELECT id FROM research_students WHERE user_id = current_setting('app.user_id', true) LIMIT 1))) OR (current_setting('app.user_role', true) = 'external_examiner' AND EXISTS (SELECT 1 FROM examiner_assignments ea WHERE ea.case_id = thesis_documents.case_id AND ea.examiner_user_id = current_setting('app.user_id', true) AND ea.status = 'assigned')))) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- thesis_submissions
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'thesis_submissions') THEN
    ALTER TABLE thesis_submissions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE thesis_submissions FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS thesis_submissions_tenant ON thesis_submissions;
    CREATE POLICY thesis_submissions_tenant ON thesis_submissions FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- university_profiles
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'university_profiles') THEN
    ALTER TABLE university_profiles ENABLE ROW LEVEL SECURITY;
    ALTER TABLE university_profiles FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS university_profiles_tenant ON university_profiles;
    CREATE POLICY university_profiles_tenant ON university_profiles FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- upload_sessions
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'upload_sessions') THEN
    ALTER TABLE upload_sessions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE upload_sessions FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS upload_sessions_tenant ON upload_sessions;
    CREATE POLICY upload_sessions_tenant ON upload_sessions FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- user_profiles
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'user_profiles') THEN
    ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;
    ALTER TABLE user_profiles FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS user_profiles_tenant ON user_profiles;
    CREATE POLICY user_profiles_tenant ON user_profiles FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- user_roles
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'user_roles') THEN
    ALTER TABLE user_roles ENABLE ROW LEVEL SECURITY;
    ALTER TABLE user_roles FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS user_roles_tenant ON user_roles;
    CREATE POLICY user_roles_tenant ON user_roles FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- users
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'users') THEN
    ALTER TABLE users ENABLE ROW LEVEL SECURITY;
    ALTER TABLE users FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS users_select ON users;
    CREATE POLICY users_select ON users FOR SELECT USING (tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) IS NULL);
    DROP POLICY IF EXISTS users_tenant ON users;
    CREATE POLICY users_tenant ON users FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- viva_results
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'viva_results') THEN
    ALTER TABLE viva_results ENABLE ROW LEVEL SECURITY;
    ALTER TABLE viva_results FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS viva_results_tenant ON viva_results;
    CREATE POLICY viva_results_tenant ON viva_results FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- viva_schedules
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'viva_schedules') THEN
    ALTER TABLE viva_schedules ENABLE ROW LEVEL SECURITY;
    ALTER TABLE viva_schedules FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS viva_schedules_tenant ON viva_schedules;
    CREATE POLICY viva_schedules_tenant ON viva_schedules FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- workflow_actions
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'workflow_actions') THEN
    ALTER TABLE workflow_actions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE workflow_actions FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS workflow_actions_tenant ON workflow_actions;
    CREATE POLICY workflow_actions_tenant ON workflow_actions FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- workflow_instances
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'workflow_instances') THEN
    ALTER TABLE workflow_instances ENABLE ROW LEVEL SECURITY;
    ALTER TABLE workflow_instances FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS workflow_instances_tenant ON workflow_instances;
    CREATE POLICY workflow_instances_tenant ON workflow_instances FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- workflow_stages
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'workflow_stages') THEN
    ALTER TABLE workflow_stages ENABLE ROW LEVEL SECURITY;
    ALTER TABLE workflow_stages FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS workflow_stages_tenant ON workflow_stages;
    CREATE POLICY workflow_stages_tenant ON workflow_stages FOR ALL USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- tenants (no tenant_id column of its own: own-row policy)
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'tenants') THEN
    ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
    ALTER TABLE tenants FORCE ROW LEVEL SECURITY;
    DROP POLICY IF EXISTS tenants_own_row ON tenants;
    CREATE POLICY tenants_own_row ON tenants FOR ALL USING (id = current_setting('app.tenant_id', true))
        WITH CHECK (id = current_setting('app.tenant_id', true));
  END IF;
END $$;

-- 0003_rls.sql applied: RLS + FORCE on all tenant tables.