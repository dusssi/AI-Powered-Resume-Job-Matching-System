-- Career Copilot conversation storage. Additive migration; existing user and
-- career data is unchanged. Conversation/message rows are deleted with their owner.
BEGIN;

CREATE TABLE IF NOT EXISTS copilot_conversations (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(120) NOT NULL,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_copilot_conversations_user_id
    ON copilot_conversations(user_id);
CREATE INDEX IF NOT EXISTS ix_copilot_conversations_user_updated
    ON copilot_conversations(user_id, updated_at);

CREATE TABLE IF NOT EXISTS copilot_messages (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES copilot_conversations(id) ON DELETE CASCADE,
    role VARCHAR(16) NOT NULL,
    content TEXT NOT NULL,
    tool_calls_used INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_copilot_messages_conversation_id
    ON copilot_messages(conversation_id);
CREATE INDEX IF NOT EXISTS ix_copilot_messages_conversation_created
    ON copilot_messages(conversation_id, created_at);

COMMIT;
