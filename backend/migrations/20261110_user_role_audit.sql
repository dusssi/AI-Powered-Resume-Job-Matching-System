-- Persist an audit event for every database role change.
-- Role assignment remains an operational action; no public API is added.
BEGIN;

CREATE TABLE IF NOT EXISTS user_role_audit (
    id BIGSERIAL PRIMARY KEY,
    target_user_id INTEGER NOT NULL,
    previous_role VARCHAR(20) NOT NULL,
    new_role VARCHAR(20) NOT NULL,
    actor_user_id INTEGER,
    actor_db_user TEXT NOT NULL,
    actor_label TEXT NOT NULL,
    reason TEXT NOT NULL,
    changed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_user_role_audit_target_changed
    ON user_role_audit (target_user_id, changed_at DESC);

CREATE OR REPLACE FUNCTION audit_user_role_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    actor_id_text TEXT;
    actor_id_value INTEGER;
    actor_role TEXT;
    actor_label_value TEXT;
    reason_value TEXT;
BEGIN
    IF NEW.role IS DISTINCT FROM OLD.role THEN
        actor_id_text := NULLIF(current_setting('careermatch.role_actor_id', true), '');
        actor_label_value := COALESCE(
            NULLIF(current_setting('careermatch.role_actor_label', true), ''),
            session_user
        );
        reason_value := COALESCE(
            NULLIF(current_setting('careermatch.role_change_reason', true), ''),
            'Direct database role change'
        );

        IF actor_id_text IS NOT NULL THEN
            actor_id_value := actor_id_text::INTEGER;
            SELECT role INTO actor_role FROM users WHERE id = actor_id_value;
            IF actor_role IS DISTINCT FROM 'admin' THEN
                RAISE EXCEPTION 'Role changes require an administrator actor';
            END IF;
        END IF;

        INSERT INTO user_role_audit (
            target_user_id,
            previous_role,
            new_role,
            actor_user_id,
            actor_db_user,
            actor_label,
            reason
        ) VALUES (
            NEW.id,
            OLD.role,
            NEW.role,
            actor_id_value,
            session_user,
            actor_label_value,
            reason_value
        );
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_audit_user_role_change ON users;
CREATE TRIGGER trg_audit_user_role_change
AFTER UPDATE OF role ON users
FOR EACH ROW
EXECUTE FUNCTION audit_user_role_change();

COMMIT;
