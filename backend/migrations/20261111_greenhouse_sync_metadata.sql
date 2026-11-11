-- Greenhouse Harvest v3 read-only sync metadata.
-- No OAuth tokens or candidate profile payloads are persisted.

ALTER TABLE greenhouse_record_mappings
    ADD COLUMN IF NOT EXISTS source_url TEXT,
    ADD COLUMN IF NOT EXISTS external_updated_at TIMESTAMP WITHOUT TIME ZONE;

CREATE TABLE IF NOT EXISTS greenhouse_sync_runs (
    id BIGSERIAL PRIMARY KEY,
    actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    entity_type VARCHAR(30) NOT NULL CHECK (entity_type IN ('jobs', 'candidates', 'applications')),
    direction VARCHAR(10) NOT NULL DEFAULT 'import' CHECK (direction IN ('import')),
    status VARCHAR(30) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'succeeded', 'partial', 'failed')),
    started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITHOUT TIME ZONE,
    items_seen INTEGER NOT NULL DEFAULT 0 CHECK (items_seen >= 0),
    items_created INTEGER NOT NULL DEFAULT 0 CHECK (items_created >= 0),
    items_updated INTEGER NOT NULL DEFAULT 0 CHECK (items_updated >= 0),
    items_skipped INTEGER NOT NULL DEFAULT 0 CHECK (items_skipped >= 0),
    error_code VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS ix_greenhouse_sync_runs_started_at
    ON greenhouse_sync_runs (started_at DESC);
CREATE INDEX IF NOT EXISTS ix_greenhouse_sync_runs_entity_status
    ON greenhouse_sync_runs (entity_type, status);
