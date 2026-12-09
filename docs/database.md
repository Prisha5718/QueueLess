# PostgreSQL persistence

QueueLess supports `memory` and `postgres` storage. FastAPI and the existing engine serve both. The memory mode is the credential-free default. PostgreSQL mode is selected explicitly. A database failure returns HTTP 503 with a safe message, and the requested operation stays in PostgreSQL mode. The health endpoint confirms a connection and the base migration ledger entry. Successful access to the demo routes also requires the demo catalog seed.

## Schema

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ BRANCHES : has
    BRANCHES ||--o{ SERVICES : offers
    BRANCHES ||--o{ COUNTERS : houses
    COUNTERS ||--o{ COUNTER_SERVICES : supports
    SERVICES ||--o{ COUNTER_SERVICES : eligible
    SERVICES ||--o{ TOKENS : issues
    COUNTER_SERVICES o|--o{ TOKENS : assigns
    TOKENS ||--o| SERVICE_SESSIONS : tracks
    ORGANIZATIONS ||--o{ QUEUE_EVENTS : owns
    TOKENS o|--o{ QUEUE_EVENTS : records
```

The private `queueless` schema contains the catalog, anonymous tokens, service sessions, events, and migration ledger. There is a many-to-many counter eligibility table. Composite foreign keys constrain a token to its organization, branch, service and eligible counter. Token issuance orders each service by a dedicated ordinal. Human-readable numbers and ordinals are unique within a service. Partial unique indexes enforce one active token per participant per service and one called or serving token per counter. The assigned token is the source of the counter's reserved or busy state. Counters persist their idle availability.

Tokens and sessions use `timestamptz`. The session runs in UTC and obtains the transaction's operation timestamp from PostgreSQL after taking the organization lock. Token checks ensure legal statuses, consistent lifecycle timestamps, and required assignments. The Python engine enforces transitions from the previous status, including terminal states. Events preserve successful transitions for historical inspection. The API shows only the most recent 100.

## Transaction boundary

Each simulator operation opens one short-lived Psycopg 3 connection and releases it on success or failure. A READ COMMITTED transaction locks the relevant organization row before loading a consistent, scoped snapshot. It executes the same queue policy as memory mode, saves changed tokens, counters, sessions and events, and commits them together. Competing operations on the same organization wait for that lock, and operations on a different organization can proceed independently. A failed event insert rolls back the preceding token write. API requests always use their configured demo organization scope. Schema relationships add a second layer of integrity.

Psycopg's binary distribution supports Windows and bundles libpq. The small SQL migration runner uses Psycopg directly. This keeps the SQL constraints visible and avoids an ORM and a separate migration dependency. The Supabase Session pooler provides the upstream connection management. This milestone opens one connection per operation and loads the organization's token and session history. It is suitable for bounded fictional datasets. As history grows, indexed targeted queries and narrower locks can reduce read cost and contention. Requests made outside QueueLess's repository do not participate in its locking protocol. Browser refreshes that involve separate endpoints can still observe different committed moments. Each dashboard or salon snapshot is consistent on its own.

## Migrations and rollback

From `backend/`, using the project's Python interpreter:

```text
python -m app.db check
python -m app.db migrate
python -m app.db seed
```

`check` runs a read-only `SELECT 1`. The other commands are explicit writes. Run them against a live database only with the owner's approval. Migrations run in filename order with a transaction-scoped advisory lock and SHA-256 ledger. The runner hashes normalized LF line endings and accepts previously recorded CRLF digests for identical SQL. An execution failure rolls back schema changes and ledger writes. A successful migration stays applied. Keep applied files immutable and use a new reviewed forward migration or a restored backup to address a problem. Application startup never runs migrations, seeds or resets. Seed uses stable fictional UUIDs and insert-only conflict handling, so re-running it leaves existing tokens, sessions and counter state intact.

## Secret and network boundaries

Set `QLS_DATABASE_URL` in the backend process and set `QLS_STORAGE_MODE=postgres` explicitly. The driver forces certificate and hostname verification (`verify-full`) for remote hosts. Use the exact Session pooler hostname and provide a trusted PEM CA chain via `QLS_DATABASE_ROOT_CERT` or libpq's trusted root configuration. The loopback exception is for disposable development databases. DSNs are redacted from settings representations and API errors. Keep them in a password manager or a Vault-backed environment binding. Browser environment variables contain only public settings.

Keep the `queueless` schema out of Supabase Data API exposed schemas. Migration revokes schema privileges from `PUBLIC` and the Supabase API roles when present. Migration 0002 adds user profiles, organization memberships and operator assignments. FastAPI enforces organization roles in the same transaction as queue updates. There is no production tenant RLS for the privileged database connection. See [authentication and organization access](authentication.md). The development backend connects directly and the demo handles are anonymous. Use fictional data. Public deployment and a separately provisioned least-privilege runtime role require a later security review.

See [Windows verification](windows-postgres.md) for setup, the live test gate, and cleanup.

Migration `0005_business_activation.sql` adds draft and published business profiles, hashed activation records, activation throttling, public-enrollment provenance and local account hashes. It reuses the existing organizations, catalogs and membership tables. Existing organizations have no discovery listing by default. See [business onboarding](business-onboarding.md).

Migration `0006_local_account_name.sql` adds an optional display name to local development accounts with an empty default for existing accounts. It does not change hosted identity data or queue records. The existing Windows launcher applies it to the isolated development database on startup.

Migration `0007_employee_registration.sql` adds organization-scoped invitations, a single-row local registration throttle and private operator identity attribution to queue events. The existing organization, account and membership relations remain the source of truth.
