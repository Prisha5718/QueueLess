# Database migration and recovery

The existing owner-managed Supabase development project is the intended checkpoint. Verify the project name and reference in the owner's dashboard and match it to the saved Session pooler configuration. The owner reported migration 0002 applied. Migrations 0003 and 0004 remain pending there. This work made no hosted request and verified no hosted backup.

| Migration | Expected effects |
| --- | --- |
| 0003 | Adds the transactional workspace revision, notification inbox, supporting indexes and triggers, and a token ownership constraint. Existing records remain in place. |
| 0004 | Adds wait observations and a scoped arrival-cohort index. Existing tokens receive no fabricated prediction features. |

## Before the approved change

1. Pause queue writes and identify one migration operator. Use an owner-authorized role with schema creation and alteration, grant control, and access to migration objects. The runtime role needs narrower table, sequence and trigger-dependent privileges. Review grants before altering them.
2. Confirm the saved URI uses the Session pooler hostname and verified TLS. Inspect the ledger and schema visibility through an approved connection. Keep the `queueless` schema out of exposed Data API schemas. Local migration tests verify PUBLIC, anon and authenticated lack access in the application schema. Hosted grants and settings need the owner's approval and inspection.
3. Create an approved provider backup or encrypted logical dump using a suitable PostgreSQL client and verified TLS. Keep it outside the repository. Confirm the provider plan supports restore and identify its restore target. A schema-only logical backup omits records, and a `queueless`-only dump omits Supabase Auth and provider configuration. Store any needed role/privilege and Auth recovery information separately through approved provider mechanisms.
4. Inspect the backup and rehearse recovery into a separate disposable target. Do not proceed if the backup is missing, unverified, or cannot be restored. Reserve a maintenance window. The migration runner takes a schema advisory lock. Constraint and index creation can lock the tokens table. Duration depends on data size and lock contention.

Example read-only verification queries from an approved SQL session:

~~~sql
SELECT version, applied_at FROM queueless.schema_migrations ORDER BY version;
SELECT to_regclass('queueless.customer_notifications'),
       to_regclass('queueless.workspace_revisions'),
       to_regclass('queueless.wait_observations');
SELECT has_schema_privilege('anon', 'queueless', 'USAGE'),
       has_schema_privilege('authenticated', 'queueless', 'USAGE');
~~~

## Approved Windows ARM64 procedure

Use PowerShell 5.1 and the existing checkout, virtual environment, native libpq path and trusted CA configuration. Use the reviewed branch or commit after it is approved. Check architecture and the dependency environment with commands below. Do not reveal the connection string.

~~~powershell
Set-Location "$HOME\QueueLess"
git fetch origin
git status --short
git rev-parse HEAD
Set-Location backend
$env:PSYCOPG_IMPL = 'python'
.\.venv\Scripts\python.exe -c "import platform, psycopg; print(platform.machine(), psycopg.pq.__impl__)"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.db check
~~~

Expect ARM64 and the Python Psycopg implementation. The read-only connection check should succeed. Stop on TLS or environment errors and resolve the existing certificate or libpq setup. After **explicit hosted migration approval**, backup verification and a write pause, run:

~~~powershell
.\.venv\Scripts\python.exe -m app.db migrate
.\.venv\Scripts\python.exe -m app.db check
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
~~~

Expect two applied migrations if 0002 is the latest ledger entry. Confirm 0003 and 0004 with the query above. In a second shell, use `npm.cmd ci` and `npm.cmd run dev` from `$HOME\QueueLess\frontend`. Check `http://127.0.0.1:8010/api/v1/health` and sign in at `http://localhost:3000` with the existing account. Verify the read-only owner workflow first. The owner may keep multi-user actions deferred. Run automated PostgreSQL tests against a separate disposable database only.

## Recovery

The runner commits the migration ledger and schema changes together. After an error, retain output locally, confirm ledger state, resolve the specific error and rerun the unmodified migrations. An already committed schema change needs forward repair or restoration. Recover into a separate approved target, verify token, catalog, membership, assignment, observation and notification consistency, review privileges and then approve cutover. Do not drop the original hosted schema as a rollback shortcut.

A disposable rehearsal used a PostgreSQL custom-format schema dump, restored it to a fresh database, recovered the seeded catalog, a queue token and all four migration ledger entries, and verified reapplication returned zero. It did not restore a Supabase Auth tenant or verify hosted backups.
