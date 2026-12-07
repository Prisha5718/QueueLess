import hashlib
from dataclasses import asdict
from pathlib import Path

from psycopg import sql

from ..engine.catalog import build_college, build_salon
from .database import Database, StorageUnavailable

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def migrate(database: Database) -> int:
    with database.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("queueless-migrations:" + database.schema,))
        schema = sql.Identifier(database.schema)
        conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(schema))
        conn.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC").format(schema))
        for role in ("anon", "authenticated", "service_role"):
            if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():
                conn.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM {}").format(schema, sql.Identifier(role)))
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        applied = {row["version"]: row["sha256"] for row in conn.execute("SELECT version, sha256 FROM schema_migrations")}
        files = sorted(MIGRATIONS.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        versions = [file.stem for file in files]
        if not files or set(applied) != set(versions[:len(applied)]):
            raise StorageUnavailable("The recorded migration sequence does not match the local migration files.")
        changed = 0
        for file in files:
            data = file.read_bytes().replace(b"\r\n", b"\n")
            digest = hashlib.sha256(data).hexdigest()
            if file.stem in applied:
                # Earlier releases hashed the checkout bytes, including Windows CRLF.
                legacy_digest = hashlib.sha256(data.replace(b"\n", b"\r\n")).hexdigest()
                if applied[file.stem] not in {digest, legacy_digest}:
                    raise StorageUnavailable("An applied migration does not match its recorded checksum.")
                continue
            conn.execute(data.decode(), prepare=False)
            conn.execute("INSERT INTO schema_migrations (version, sha256) VALUES (%s, %s)", (file.stem, digest))
            changed += 1
        return changed


def seed(database: Database) -> None:
    salon, _ = build_salon(2, 8)
    college, _, _ = build_college()
    with database.transaction() as conn:
        for engine in (salon, college):
            store = engine.store
            for row in store.organizations.values():
                conn.execute(
                    """INSERT INTO organizations (id, name, description, active)
                       VALUES (%(id)s, %(name)s, %(description)s, %(active)s)
                       ON CONFLICT (id) DO NOTHING""", asdict(row),
                )
                conn.execute("SELECT id FROM organizations WHERE id = %s FOR UPDATE", (row.id,))
            for row in store.branches.values():
                conn.execute(
                    """INSERT INTO branches (id, organization_id, name, location, active)
                       VALUES (%(id)s, %(organization_id)s, %(name)s, %(location)s, %(active)s)
                       ON CONFLICT (id) DO NOTHING""", asdict(row),
                )
            for index, row in enumerate(store.services.values()):
                conn.execute(
                    """INSERT INTO services (id, branch_id, name, prefix, minutes, description, active, accepting, display_order)
                       VALUES (%(id)s, %(branch_id)s, %(name)s, %(prefix)s, %(minutes)s, %(description)s,
                               %(active)s, %(accepting)s, %(display_order)s) ON CONFLICT (id) DO NOTHING""",
                    {**asdict(row), "display_order": index},
                )
            for index, row in enumerate(store.counters.values()):
                conn.execute(
                    """INSERT INTO counters (id, branch_id, name, status, display_order)
                       VALUES (%s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING""",
                    (row.id, row.branch_id, row.name, row.status, index),
                )
                for service_id in row.service_ids:
                    conn.execute(
                        """INSERT INTO counter_services (counter_id, service_id, branch_id)
                           VALUES (%s, %s, %s) ON CONFLICT DO NOTHING""", (row.id, service_id, row.branch_id),
                    )
