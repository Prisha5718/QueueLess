CREATE TABLE business_profiles (
    organization_id uuid PRIMARY KEY REFERENCES organizations(id),
    category text NOT NULL,
    description text NOT NULL DEFAULT '',
    published boolean NOT NULL DEFAULT false,
    enrollment_open boolean NOT NULL DEFAULT false,
    CHECK (published OR NOT enrollment_open)
);
CREATE INDEX business_discovery_category ON business_profiles(category, organization_id) WHERE published;

CREATE TABLE business_activation_codes (
    id uuid PRIMARY KEY,
    digest bytea NOT NULL CHECK (octet_length(digest) = 32),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    intended_email text,
    revoked_at timestamptz,
    redeemed_at timestamptz,
    redeemed_by uuid REFERENCES user_profiles(id),
    organization_id uuid UNIQUE REFERENCES organizations(id),
    CHECK ((redeemed_at IS NULL) = (redeemed_by IS NULL)),
    CHECK ((redeemed_at IS NULL) = (organization_id IS NULL))
);
CREATE TABLE activation_attempts (
    user_id uuid PRIMARY KEY REFERENCES user_profiles(id) ON DELETE CASCADE,
    window_start timestamptz NOT NULL,
    attempts integer NOT NULL CHECK (attempts BETWEEN 1 AND 6)
);

-- Used exclusively by the explicit loopback development identity provider.
CREATE TABLE local_accounts (
    id uuid PRIMARY KEY REFERENCES user_profiles(id) ON DELETE CASCADE,
    email text NOT NULL UNIQUE,
    salt bytea NOT NULL,
    password_hash bytea NOT NULL
);

-- Track the restricted origin of a self-enrolled customer membership.
CREATE TABLE public_enrollments (
    organization_id uuid NOT NULL REFERENCES organizations(id),
    user_id uuid NOT NULL REFERENCES user_profiles(id),
    PRIMARY KEY (organization_id, user_id)
);

CREATE INDEX business_discovery_active_branches ON branches (organization_id, name, id) WHERE active;
CREATE INDEX business_discovery_active_services ON services (branch_id, display_order, id) WHERE active;
CREATE INDEX business_discovery_waiting_tokens ON tokens (organization_id, service_id) WHERE status = 'waiting';
