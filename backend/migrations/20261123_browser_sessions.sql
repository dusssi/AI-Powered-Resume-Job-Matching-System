-- Additive revocable browser sessions; bearer API clients remain compatible.
CREATE TABLE IF NOT EXISTS browser_sessions (
    token_hash VARCHAR(64) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_browser_sessions_user_id ON browser_sessions(user_id);
CREATE INDEX IF NOT EXISTS ix_browser_sessions_expires_at ON browser_sessions(expires_at);
-- Roll back application code before any separately approved table removal.
