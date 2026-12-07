# Architecture overview

```mermaid
flowchart LR
    User[Browser] --> UI[React and TypeScript]
    UI -->|JSON over /api/v1| Proxy[Vite development proxy]
    Proxy --> API[FastAPI]
    API --> Queue[Python QueueEngine]
    Queue -->|Memory mode| State[(Process memory)]
    Queue -->|PostgreSQL mode| DB[(PostgreSQL private schema)]
    UI -. future sign-in .-> Auth[Supabase Auth]
```

## Current architecture

React owns presentation and fetches state through the TypeScript API client. FastAPI parses UUIDs and request bodies and returns a typed response. The Python domain model owns token ordering, identifiers, status and wait estimation. An app factory creates separate in-memory catalogs for the salon and college demos. Both use the same queue engine. The college simulator routes shape data through Pydantic schemas while the engine handles atomic lifecycle transitions and estimates. See [Core queue engine](queue-engine.md) for the state diagrams and storage boundary.

## Persistence

The API chooses a storage mode explicitly. PostgreSQL runs the existing engine inside an organization-scoped transaction. SQL constraints enforce catalog relationships and uniqueness, with a private schema for backend access. Migrations and fictional seeds are explicit commands. See [PostgreSQL persistence](database.md) and [Windows verification](windows-postgres.md).
