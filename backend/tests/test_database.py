import psycopg
import pytest

from app.persistence.database import Database, StorageUnavailable


def test_remote_connection_requires_verified_tls_and_hides_driver_diagnostics(monkeypatch):
    monkeypatch.delenv("PGSERVICE", raising=False)
    recorded = {}

    def connect(_dsn, **options):
        recorded.update(options)
        raise psycopg.OperationalError("private connection detail")

    monkeypatch.setattr(psycopg, "connect", connect)
    marker = "sample-only"
    authority = f"fake:{marker}"
    database = Database(
        f"postgresql://{authority}@db.example.invalid/postgres?sslmode=disable",
        root_cert="/example/ca.pem",
    )
    with pytest.raises(StorageUnavailable, match="Database unavailable") as failure:
        database.check()
    assert recorded["sslmode"] == "verify-full"
    assert recorded["sslrootcert"] == "/example/ca.pem"
    assert recorded["gssencmode"] == "disable"
    assert "private connection detail" not in str(failure.value)
    assert "sample-only" not in repr(database)
