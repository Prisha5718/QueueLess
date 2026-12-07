CREATE TABLE wait_observations (
    token_id uuid PRIMARY KEY REFERENCES tokens(id),
    schema_version integer NOT NULL CHECK (schema_version = 1),
    features jsonb NOT NULL CHECK (jsonb_typeof(features) = 'object'),
    baseline_seconds integer CHECK (baseline_seconds >= 0),
    predicted_seconds integer CHECK (predicted_seconds >= 0),
    model_version text,
    CHECK ((predicted_seconds IS NULL) = (model_version IS NULL))
);
CREATE INDEX tokens_analytics_cohort ON tokens (organization_id, created_at);
