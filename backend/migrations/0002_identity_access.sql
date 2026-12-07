ALTER TABLE organizations ADD COLUMN is_demo boolean GENERATED ALWAYS AS (
    id IN ('e9c81412-d9d2-5ad6-bdfb-70425a8339d6'::uuid, '27136b76-8a8d-524d-a990-2f116ba01f90'::uuid)
) STORED;
ALTER TABLE organizations ADD UNIQUE (id, is_demo);

CREATE TABLE user_profiles (
    id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE organization_memberships (
    organization_id uuid NOT NULL,
    user_id uuid NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('customer', 'operator', 'organization_admin')),
    is_demo boolean GENERATED ALWAYS AS (false) STORED,
    PRIMARY KEY (organization_id, user_id, role),
    FOREIGN KEY (organization_id, is_demo) REFERENCES organizations(id, is_demo)
);
CREATE INDEX organization_memberships_user ON organization_memberships (user_id, organization_id);

CREATE TABLE operator_assignments (
    organization_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    counter_id uuid NOT NULL,
    user_id uuid NOT NULL,
    role text GENERATED ALWAYS AS ('operator'::text) STORED,
    PRIMARY KEY (organization_id, user_id, counter_id),
    FOREIGN KEY (organization_id, user_id, role)
        REFERENCES organization_memberships(organization_id, user_id, role) ON DELETE CASCADE,
    FOREIGN KEY (branch_id, organization_id) REFERENCES branches(id, organization_id),
    FOREIGN KEY (counter_id, branch_id) REFERENCES counters(id, branch_id)
);
