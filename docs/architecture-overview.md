# Architecture overview

```mermaid
flowchart LR
    User[Browser] --> UI[React and TypeScript]
    UI -->|JSON over /api/v1| Proxy[Vite development proxy]
    Proxy --> API[FastAPI]
    API --> Queue[Python DemoQueue]
    Queue --> State[(Process memory)]
    API -. future repository .-> DB[(Supabase PostgreSQL)]
    UI -. future sign-in .-> Auth[Supabase Auth]
```

## Starter

React owns presentation and fetches state through the TypeScript API client. FastAPI parses UUIDs and request bodies and returns a typed response. The Python domain model owns token ordering, identifiers, status and wait estimation. An app factory provides an independent queue for each test app.

## Persistence plan

In Milestone 3, introduce a PostgreSQL-backed repository at the domain boundary and run versioned migrations. Model organizations, branches, services, counters, queues and historical tokens with explicit foreign keys and tenant scope. Use an atomic sequence per queue or service day, transactional updates and a partial unique index or equivalent invariant for one active token per customer and queue. Test concurrent join and dispatch, migration repeatability and database failure behavior. There is no existing demo data to migrate.

`QLS_SUPABASE_URL` and `QLS_DATABASE_URL` are blank backend placeholders. In a later approved milestone, configure them using environment secrets and select the appropriate database connection mode. Never place connection strings or privileged credentials in Vite configuration exposed to browsers. Health only reports configuration state in the starter.
