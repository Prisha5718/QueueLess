# Architecture overview

```mermaid
flowchart LR
    User[Browser] --> UI[React and TypeScript]
    UI -->|JSON over /api/v1| Proxy[Vite development proxy]
    Proxy --> API[FastAPI]
    API --> Queue[Python QueueEngine]
    Queue -->|Memory mode| State[(Process memory)]
    Queue -->|PostgreSQL mode| DB[(PostgreSQL private schema)]
    UI -->|Email sign-in| Auth[Supabase Auth]
```

## Current architecture

React owns presentation and fetches state through the TypeScript API client. FastAPI parses UUIDs and request bodies and returns a typed response. The Python domain model owns token ordering, identifiers, status and wait estimation. An app factory creates separate in-memory catalogs for the salon and college demos. Both use the same queue engine. The college simulator routes shape data through Pydantic schemas while the engine handles atomic lifecycle transitions and estimates. See [Core queue engine](queue-engine.md) for the state diagrams and storage boundary.

## Persistence

The API chooses a storage mode explicitly. PostgreSQL runs the existing engine inside an organization-scoped transaction. SQL constraints enforce catalog relationships and uniqueness, with a private schema for backend access. Migrations and fictional seeds are explicit commands. See [PostgreSQL persistence](database.md) and [Windows verification](windows-postgres.md).

## Customer dashboard

The authenticated account routes the customer to `/account/customer`. The organization selector uses customer memberships from `/api/v1/me`. The dashboard endpoint takes the organization lock, verifies that membership and uses the existing queue engine to build a read snapshot. Branch and service selection lives in React, and joins and cancellations use the existing protected endpoints. Switching organizations unmounts the scoped snapshot. The displayed profile is keyed to the current session, so logout and account changes drop the previous customer's data. The dashboard uses manual refresh. No additional migration is required.

## Staff dashboards

The operator and administrator views share a role-scoped React workspace. They load organization snapshots through FastAPI and reset private state on organization, account or token changes. The operator snapshot projects only assigned counters, bounded FIFO previews and anonymous token numbers. Commands still use the existing queue engine. The dashboard sends the expected next or current token identifier so a concurrent change cannot silently dispatch or modify a different ticket.

Administrator catalog edits, role changes, assignment changes and queue operations take the same PostgreSQL organization lock. Validation and writes occur in one transaction. Catalog edits preserve historical references, and removing the last operator from a counter with a called or serving token returns a conflict. Snapshot response size scales with the scoped catalog and memberships. Neither staff endpoint returns full token history.

## Live updates

Private workspaces pair REST snapshots with a small authenticated SSE stream. PostgreSQL revisions become visible only after the organization transaction commits. Read-only checks project authorized views and emit an invalidation only when that view changes. Customer lifecycle and approaching-turn records are committed with token changes. See [live updates and notifications](realtime.md).

## Analytics and wait prediction

The administrator report aggregates a consistent arrival cohort in PostgreSQL and leaves the queue writer lock free. The prediction layer uses the same prediction-time state for the prospective estimate and the committed join observation. Synthetic artifacts consist of validated numbers and metadata, and local opt-in is limited to an explicitly configured fictional organization. Read-only analytics uses manual refresh with the existing live workspace alongside it. See [analytics](analytics.md) and [prediction](ml-prediction.md).

For the full system, database ER, lifecycle, Auth, SSE and proposed deployment diagrams, see [Architecture diagrams](architecture-diagrams.md). The [release probe](performance.md) verifies two local processes sharing PostgreSQL.

## Customer discovery and business activation

The public catalog projects published organization profiles and active branches and services directly from PostgreSQL. An authenticated public join takes the organization lock and validates publication before granting a customer membership and calling the existing token issuance path. Staff operations still use current membership and counter assignment. Business activation uses a separate row lock on a one-time code and creates a private draft organization in the same transaction. [Product flow and data boundaries](business-onboarding.md)
