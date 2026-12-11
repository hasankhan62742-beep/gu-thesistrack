-- =====================================================================
-- 0005_outbox.sql — transactional outbox (Borrow #5).
--
-- Pattern: PGSMS OutboxMessage / OutboxDeliveryAttempt + src/lib/outbox/
-- service.ts (MIT, "Team DevOps") — pattern adapted, not copied.
-- One deliberate improvement over PGSMS: PGSMS's own audit (M8) warns
-- its email is at-least-once because it has NO dedup key. We add one:
-- (tenant_id, dedup_key) is UNIQUE, so the same event can never
-- enqueue twice even if the caller retries.
--
-- Lifecycle: pending -> claimed -> sent | failed -> pending (retry with
-- exponential backoff via next_attempt_at) -> dead_lettered after
-- max_attempts. Claiming is atomic: one UPDATE ... WHERE status='pending'
-- stamps lease_owner + lease_expires_at (see backend/app/services/
-- outbox.py); stale leases are recovered by the drain worker.
--
-- APPLY: psql $DATABASE_URL -v ON_ERROR_STOP=1 -f db/migrations/0005_outbox.sql
-- =====================================================================

CREATE TABLE IF NOT EXISTS outbox_messages (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    dedup_key VARCHAR(255),
    channel VARCHAR(30) NOT NULL DEFAULT 'email',
    event_type VARCHAR(100) NOT NULL,
    recipient VARCHAR(255) NOT NULL,
    title VARCHAR(255) NOT NULL,
    body TEXT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    next_attempt_at TIMESTAMP WITH TIME ZONE,
    lease_owner VARCHAR(100),
    lease_expires_at TIMESTAMP WITH TIME ZONE,
    last_error TEXT,
    provider_message_id VARCHAR(255),
    sent_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY (tenant_id) REFERENCES tenants (id),
    UNIQUE (tenant_id, dedup_key)
);
CREATE INDEX IF NOT EXISTS ix_outbox_status_due
    ON outbox_messages (status, next_attempt_at);
CREATE INDEX IF NOT EXISTS ix_outbox_dedup_key ON outbox_messages (dedup_key);

CREATE TABLE IF NOT EXISTS outbox_delivery_attempts (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    message_id VARCHAR(36) NOT NULL,
    attempted_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    outcome VARCHAR(20) NOT NULL,
    provider_message_id VARCHAR(255),
    error TEXT,
    duration_ms INTEGER,
    PRIMARY KEY (id),
    FOREIGN KEY (tenant_id) REFERENCES tenants (id),
    FOREIGN KEY (message_id) REFERENCES outbox_messages (id)
);
CREATE INDEX IF NOT EXISTS ix_outbox_attempt_message
    ON outbox_delivery_attempts (message_id);

-- RLS (same pattern as 0003_rls.sql): tenant-scoped, fails closed when
-- no app.tenant_id context is set. FORCE binds it even for the owner.
ALTER TABLE outbox_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE outbox_messages FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS outbox_messages_tenant ON outbox_messages;
CREATE POLICY outbox_messages_tenant ON outbox_messages FOR ALL
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

ALTER TABLE outbox_delivery_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE outbox_delivery_attempts FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS outbox_attempts_tenant ON outbox_delivery_attempts;
CREATE POLICY outbox_attempts_tenant ON outbox_delivery_attempts FOR ALL
    USING (tenant_id = current_setting('app.tenant_id', true))
    WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
