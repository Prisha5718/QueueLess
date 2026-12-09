ALTER TABLE business_activation_codes
    ADD COLUMN target_organization_id uuid REFERENCES organizations(id),
    DROP CONSTRAINT business_activation_codes_organization_id_key,
    ADD CHECK (target_organization_id IS NULL OR intended_email IS NOT NULL),
    ADD CHECK (target_organization_id IS NULL OR organization_id IS NULL
               OR target_organization_id = organization_id);

CREATE UNIQUE INDEX business_activation_single_founder
    ON business_activation_codes(organization_id) WHERE target_organization_id IS NULL;

CREATE TABLE local_registration_limit (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    started_at timestamptz NOT NULL,
    attempts integer NOT NULL CHECK (attempts BETWEEN 1 AND 21)
);

ALTER TABLE queue_events ADD COLUMN actor_user_id uuid REFERENCES user_profiles(id);
