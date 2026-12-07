CREATE TABLE organizations (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    description text NOT NULL,
    active boolean NOT NULL
);

CREATE TABLE branches (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES organizations(id),
    name text NOT NULL,
    location text NOT NULL,
    active boolean NOT NULL,
    UNIQUE (id, organization_id)
);

CREATE TABLE services (
    id uuid PRIMARY KEY,
    branch_id uuid NOT NULL REFERENCES branches(id),
    name text NOT NULL,
    prefix text NOT NULL CHECK (prefix <> ''),
    minutes integer NOT NULL CHECK (minutes > 0),
    description text NOT NULL,
    active boolean NOT NULL,
    accepting boolean NOT NULL,
    display_order integer NOT NULL,
    UNIQUE (id, branch_id)
);

CREATE TABLE counters (
    id uuid PRIMARY KEY,
    branch_id uuid NOT NULL REFERENCES branches(id),
    name text NOT NULL,
    status text NOT NULL CHECK (status IN ('available', 'paused', 'closed')),
    display_order integer NOT NULL,
    UNIQUE (id, branch_id)
);

CREATE TABLE counter_services (
    counter_id uuid NOT NULL,
    service_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    PRIMARY KEY (counter_id, service_id),
    FOREIGN KEY (counter_id, branch_id) REFERENCES counters(id, branch_id),
    FOREIGN KEY (service_id, branch_id) REFERENCES services(id, branch_id)
);

CREATE TABLE tokens (
    id uuid PRIMARY KEY,
    number text NOT NULL,
    ordinal bigint NOT NULL CHECK (ordinal > 0),
    participant_id uuid NOT NULL,
    organization_id uuid NOT NULL,
    branch_id uuid NOT NULL,
    service_id uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('waiting', 'called', 'in_service', 'completed', 'cancelled', 'no_show')),
    created_at timestamptz NOT NULL,
    counter_id uuid,
    called_at timestamptz,
    started_at timestamptz,
    completed_at timestamptz,
    cancelled_at timestamptz,
    no_show_at timestamptz,
    FOREIGN KEY (branch_id, organization_id) REFERENCES branches(id, organization_id),
    FOREIGN KEY (service_id, branch_id) REFERENCES services(id, branch_id),
    FOREIGN KEY (counter_id, service_id) REFERENCES counter_services(counter_id, service_id),
    UNIQUE (service_id, ordinal),
    UNIQUE (service_id, number),
    UNIQUE (id, service_id, counter_id),
    CHECK ((counter_id IS NOT NULL) = (called_at IS NOT NULL)),
    CHECK (called_at IS NULL OR called_at >= created_at),
    CHECK (started_at IS NULL OR started_at >= called_at),
    CHECK (completed_at IS NULL OR completed_at >= started_at),
    CHECK (cancelled_at IS NULL OR cancelled_at >= COALESCE(called_at, created_at)),
    CHECK (no_show_at IS NULL OR no_show_at >= called_at),
    CHECK ((status IN ('in_service', 'completed')) = (started_at IS NOT NULL)),
    CHECK ((status = 'completed') = (completed_at IS NOT NULL)),
    CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL)),
    CHECK ((status = 'no_show') = (no_show_at IS NOT NULL)),
    CHECK (status = 'cancelled' OR (status <> 'waiting') = (called_at IS NOT NULL))
);

CREATE UNIQUE INDEX tokens_one_active_per_customer
    ON tokens(service_id, participant_id) WHERE status IN ('waiting', 'called', 'in_service');
CREATE UNIQUE INDEX tokens_one_active_per_counter
    ON tokens(counter_id) WHERE status IN ('called', 'in_service');
CREATE INDEX tokens_scope_order ON tokens(organization_id, service_id, ordinal);
CREATE INDEX branches_organization ON branches(organization_id);
CREATE INDEX services_branch ON services(branch_id);
CREATE INDEX counters_branch ON counters(branch_id);

CREATE TABLE service_sessions (
    token_id uuid PRIMARY KEY,
    service_id uuid NOT NULL,
    counter_id uuid NOT NULL,
    started_at timestamptz NOT NULL,
    completed_at timestamptz,
    duration_seconds double precision CHECK (duration_seconds >= 0),
    FOREIGN KEY (token_id, service_id, counter_id) REFERENCES tokens(id, service_id, counter_id),
    CHECK (completed_at >= started_at),
    CHECK ((completed_at IS NOT NULL) = (duration_seconds IS NOT NULL))
);

CREATE TABLE queue_events (
    id uuid PRIMARY KEY,
    ordinal bigint GENERATED ALWAYS AS IDENTITY,
    organization_id uuid NOT NULL REFERENCES organizations(id),
    token_id uuid REFERENCES tokens(id),
    service_id uuid REFERENCES services(id),
    counter_id uuid REFERENCES counters(id),
    kind text NOT NULL CHECK (kind IN (
        'joined', 'called', 'in_service', 'completed', 'cancelled', 'no_show',
        'counter_pause', 'counter_resume', 'counter_close', 'counter_reopen'
    )),
    timestamp timestamptz NOT NULL
);
CREATE UNIQUE INDEX queue_events_scope_order ON queue_events(organization_id, ordinal DESC);
