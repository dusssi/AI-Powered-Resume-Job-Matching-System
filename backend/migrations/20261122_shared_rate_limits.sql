-- Additive shared throttling state. No account or application data is changed.
CREATE TABLE IF NOT EXISTS rate_limit_buckets (
    key VARCHAR(64) PRIMARY KEY,
    expires_at BIGINT NOT NULL,
    attempts INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_rate_limit_buckets_expires_at
    ON rate_limit_buckets (expires_at);
-- Rollback: roll back application code first. Retaining this table is harmless.
-- Removal is optional and requires a separately approved maintenance operation.
