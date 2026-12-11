-- =====================================================================
-- 0006_upload_sessions.sql — staged upload sessions (Borrow #1).
--
-- Pattern: PGSMS src/lib/uploads/{sessions,verification}.ts +
-- UploadSession / StagedUploadFile models (MIT, "Team DevOps") —
-- pattern adapted, not copied. Fixes PGSMS's own RISK-015 class of
-- bug: document metadata must NEVER be committed before the bytes are
-- verified in storage. The session row records only the *declared*
-- file facts; ThesisDocument + DocumentVersion rows are created by
-- the verify step, after the server re-reads the real bytes from
-- storage and checks size / SHA-256 / magic type / ZIP safety.
--
-- Statuses: created -> uploaded -> verified | failed | expired | aborted
-- Sessions expire 30 minutes after creation; expired sessions can
-- never be verified (see backend/app/routers/documents.py).
--
-- APPLY: psql $DATABASE_URL -v ON_ERROR_STOP=1 -f db/migrations/0006_upload_sessions.sql
-- =====================================================================

CREATE TABLE IF NOT EXISTS upload_sessions (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    case_id VARCHAR(36) NOT NULL,
    category VARCHAR(50) NOT NULL,
    file_name VARCHAR(500) NOT NULL,
    declared_size_bytes INTEGER NOT NULL,
    declared_sha256 VARCHAR(64) NOT NULL,
    declared_mime_type VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'created',
    storage_key VARCHAR(500) NOT NULL,
    storage_bucket VARCHAR(100) DEFAULT 'private-theses',
    received_size_bytes INTEGER,
    received_sha256 VARCHAR(64),
    received_mime_type VARCHAR(100),
    verification_errors TEXT,
    document_id VARCHAR(36),
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_by VARCHAR(36) NOT NULL,
    verified_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY (tenant_id) REFERENCES tenants (id),
    FOREIGN KEY (case_id) REFERENCES research_cases (id),
    FOREIGN KEY (document_id) REFERENCES thesis_documents (id),
    FOREIGN KEY (created_by) REFERENCES users (id)
);
CREATE INDEX IF NOT EXISTS ix_upload_sessions_status
    ON upload_sessions (status, expires_at);

-- RLS (same pattern as 0003_rls.sql).
ALTER TABLE upload_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE upload_sessions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS upload_sessions_tenant ON upload_sessions;
CREATE POLICY upload_sessions_tenant ON upload_sessions FOR ALL
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
