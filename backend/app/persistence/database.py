import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row


LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def is_loopback_dsn(dsn: str) -> bool:
    try:
        info = conninfo_to_dict(dsn)
        return (dsn.startswith(("postgresql://", "postgres://")) and info.get("host") in LOOPBACK_HOSTS
                and not {"hostaddr", "service", "options"}.intersection(info) and not os.getenv("PGSERVICE"))
    except (psycopg.Error, ValueError):
        return False


class StorageUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class Database:
    dsn: str = field(repr=False)
    schema: str = "queueless"
    root_cert: str = ""

    def __post_init__(self):
        if not re.fullmatch(r"queueless(?:_test_[0-9a-f]{32})?", self.schema):
            raise ValueError("Invalid QueueLess schema name.")

    @contextmanager
    def transaction(self) -> Iterator[psycopg.Connection]:
        if not self.dsn:
            raise StorageUnavailable("Database storage requires QLS_DATABASE_URL.")
        failure = "Database unavailable. Check connectivity, TLS and the QueueLess schema."
        try:
            info = conninfo_to_dict(self.dsn)
            host = info.get("host")
            if (not self.dsn.startswith(("postgresql://", "postgres://")) or not host or "," in host
                    or {"hostaddr", "service", "options"}.intersection(info) or os.getenv("PGSERVICE")):
                raise StorageUnavailable("Use a single-host PostgreSQL URI with a hostname.")
            local = host in LOOPBACK_HOSTS
            tls = {"sslmode": info.get("sslmode", "prefer") if local else "verify-full"}
            if self.root_cert and not local:
                tls["sslrootcert"] = self.root_cert
            with psycopg.connect(
                self.dsn, **tls, hostaddr="", options="", gssencmode="disable",
                connect_timeout=5, row_factory=dict_row, prepare_threshold=None,
            ) as conn:
                conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
                conn.execute(sql.SQL("SET LOCAL search_path TO {}, pg_catalog").format(sql.Identifier(self.schema)))
                conn.execute("SET LOCAL TIME ZONE 'UTC'")
                conn.execute("SET LOCAL lock_timeout = '5s'")
                conn.execute("SET LOCAL statement_timeout = '10s'")
                yield conn
        except (psycopg.Error, OSError):
            raise StorageUnavailable(failure) from None

    def check(self) -> None:
        with self.transaction() as conn:
            if not conn.execute("SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = '0007_employee_registration') AS ready").fetchone()["ready"]:
                raise StorageUnavailable("The QueueLess database migrations have not been applied.")
