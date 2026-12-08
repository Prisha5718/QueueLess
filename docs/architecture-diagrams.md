# QueueLess architecture diagrams

## System

```mermaid
flowchart LR
 C[Customer] --> R[React and TypeScript]
 O[Operator] --> R
 A[Administrator] --> R
 R -->|Sign in| S[Supabase Auth]
 R -->|Bearer REST| F[FastAPI]
 F -->|Verify ES256 JWKS| S
 F --> P[Membership and assignment checks]
 P --> Q[Queue engine and persistence]
 P --> X[Read-only analytics]
 Q --> W[Rule-based ETA and local-only prediction]
 Q --> D[(PostgreSQL)]
 X --> D
 D --> N[Notification inbox and committed revisions]
 N --> F
 F -->|Authorized SSE invalidation| R
```

## Database relationships

```mermaid
erDiagram
 organizations ||--o{ branches : contains
 branches ||--o{ services : contains
 branches ||--o{ counters : contains
 counters ||--o{ counter_services : qualifies
 services ||--o{ counter_services : offered
 organizations ||--o{ organization_memberships : grants
 user_profiles ||--o{ organization_memberships : receives
 organization_memberships ||--o{ operator_assignments : controls
 branches ||--o{ operator_assignments : scopes
 counters ||--o{ operator_assignments : assigns
 branches ||--o{ tokens : scopes
 services ||--o{ tokens : queues
 counter_services o|--o{ tokens : serves
 tokens ||--o| service_sessions : tracks
 tokens o|--o{ queue_events : records
 organizations ||--o{ queue_events : scopes
 user_profiles ||--o{ customer_notifications : receives
 tokens ||--o{ customer_notifications : emits
 organizations ||--o{ customer_notifications : scopes
 organizations ||--o| workspace_revisions : versions
 tokens ||--o| wait_observations : captures
```

Private token ownership is checked against the verified subject. Tokens also support anonymous fictional demos, so there is no blanket user-profile foreign key on tokens. A notification's composite foreign key ties it to token scope and participant.

## Token lifecycle

```mermaid
stateDiagram-v2
 [*] --> Waiting: issue
 Waiting --> Called: eligible FIFO dispatch
 Waiting --> Cancelled
 Called --> Cancelled
 Called --> InService: start
 Called --> NoShow
 InService --> Completed
 Cancelled --> [*]
 Completed --> [*]
 NoShow --> [*]
```

## Authentication and authorization

```mermaid
sequenceDiagram
 participant C as Browser
 participant S as Supabase Auth
 participant A as FastAPI
 participant P as PostgreSQL
 C->>S: Email/password sign-in
 S-->>C: Access and refresh credentials
 C->>A: Bearer request
 A->>S: Retrieve or cache signing keys
 A->>A: Verify signature and claims
 A->>P: Check current membership and resource scope
 P-->>A: Scoped result or denial
 A-->>C: Protected no-store response
```

## Real-time updates

```mermaid
sequenceDiagram
 participant O as Operator
 participant A as API
 participant P as PostgreSQL
 participant C as Customer
 O->>A: REST mutation with expected token
 A->>P: Commit token, event, notification and revision
 C->>A: Open Bearer SSE stream
 A->>P: Read committed revision and scoped projection
 A-->>C: Empty change signal
 C->>A: Retrieve authoritative REST snapshot
 Note over C,A: Reconnect fetches a new snapshot after missed changes
```

## Prediction pipeline

```mermaid
flowchart LR
 S[Before-join queue features] --> O[Committed observation]
 O --> L[First-call label]
 L --> T[Chronological split with label cutoff]
 T --> V[Train Ridge and select on validation]
 V --> H[One-time paired holdout and baseline comparison]
 H --> G{Acceptance gates}
 G -->|Accepted synthetic| D[Explicit local demo]
 G -->|Ordinary or unsupported| B[Queue-engine fallback]
```

## Proposed deployment

```mermaid
flowchart LR
 U[Browser] -->|HTTPS static assets| N[Netlify candidate]
 U -->|HTTPS Auth| S[Supabase Auth]
 U -->|HTTPS REST and SSE| R[Render candidate, one Uvicorn worker]
 R -->|Session pooler, verified TLS| P[(Approved Supabase database)]
```
