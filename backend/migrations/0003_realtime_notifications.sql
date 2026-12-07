ALTER TABLE tokens ADD UNIQUE (organization_id, participant_id, id);

CREATE TABLE customer_notifications (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES organizations(id),
    user_id uuid NOT NULL REFERENCES user_profiles(id),
    token_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('joined','approaching','called','in_service','completed','cancelled','no_show')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    read_at timestamptz,
    FOREIGN KEY (organization_id, user_id, token_id) REFERENCES tokens (organization_id, participant_id, id),
    UNIQUE (token_id, kind)
);
CREATE INDEX customer_notifications_inbox
    ON customer_notifications (organization_id, user_id, created_at DESC, id DESC);
CREATE INDEX customer_notifications_unread
    ON customer_notifications (organization_id, user_id) WHERE read_at IS NULL;

CREATE TABLE workspace_revisions (
    organization_id uuid PRIMARY KEY REFERENCES organizations(id),
    revision bigint NOT NULL
);

CREATE FUNCTION bump_workspace_revision() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    record_data jsonb;
    scope uuid;
BEGIN
    IF TG_OP = 'DELETE' THEN
        record_data := to_jsonb(OLD);
    ELSE
        record_data := to_jsonb(NEW);
    END IF;
    scope := (record_data->>'organization_id')::uuid;
    IF scope IS NULL THEN
        SELECT organization_id INTO scope FROM branches WHERE id = (record_data->>'branch_id')::uuid;
    END IF;
    IF EXISTS (SELECT 1 FROM organizations WHERE id = scope AND NOT is_demo) THEN
        INSERT INTO workspace_revisions VALUES (scope, 1)
        ON CONFLICT (organization_id) DO UPDATE SET revision = workspace_revisions.revision + 1;
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER realtime_tokens AFTER INSERT OR UPDATE ON tokens
    FOR EACH ROW EXECUTE FUNCTION bump_workspace_revision();
CREATE TRIGGER realtime_branches AFTER INSERT OR UPDATE ON branches
    FOR EACH ROW EXECUTE FUNCTION bump_workspace_revision();
CREATE TRIGGER realtime_services AFTER INSERT OR UPDATE ON services
    FOR EACH ROW EXECUTE FUNCTION bump_workspace_revision();
CREATE TRIGGER realtime_counters AFTER INSERT OR UPDATE ON counters
    FOR EACH ROW EXECUTE FUNCTION bump_workspace_revision();
CREATE TRIGGER realtime_eligibility AFTER INSERT OR DELETE ON counter_services
    FOR EACH ROW EXECUTE FUNCTION bump_workspace_revision();
CREATE TRIGGER realtime_memberships AFTER INSERT OR DELETE ON organization_memberships
    FOR EACH ROW EXECUTE FUNCTION bump_workspace_revision();
CREATE TRIGGER realtime_assignments AFTER INSERT OR DELETE ON operator_assignments
    FOR EACH ROW EXECUTE FUNCTION bump_workspace_revision();
