import hashlib
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from app.main import Settings, create_app
from app.persistence import migrations
from app.persistence.database import Database, StorageUnavailable
from app.persistence.migrations import migrate, seed

PREFIX = "/api/v1/demo/simulator"
pytestmark = pytest.mark.postgres


@pytest.fixture
def database():
    dsn = os.getenv("QLS_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set QLS_TEST_DATABASE_URL to run real PostgreSQL tests.")
    database = Database(dsn, f"queueless_test_{uuid4().hex}", os.getenv("QLS_DATABASE_ROOT_CERT", ""))
    with database.transaction() as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(database.schema)))
    try:
        yield database
    finally:
        with database.transaction() as conn:
            conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(database.schema)))


@pytest.fixture
def ready_db(database):
    migrate(database)
    seed(database)
    return database


def app_for(database):
    return create_app(Settings(
        environment="test", storage_mode="postgres", database_url=database.dsn,
        database_root_cert=database.root_cert,
    ), database_schema=database.schema)


def test_migration_and_seed_are_explicit_idempotent_and_private(database):
    with TestClient(app_for(database)) as client:
        assert client.get("/api/v1/health").status_code == 503
        assert client.get(f"{PREFIX}/dashboard").status_code == 503
        assert migrate(database) == 1
        assert migrate(database) == 0
        assert client.get("/api/v1/health").json()["database"] == "connected"
        assert client.get(f"{PREFIX}/dashboard").status_code == 503
        seed(database)
        dashboard = client.get(f"{PREFIX}/dashboard").json()
        service = dashboard["services"][0]["id"]
        assert client.post(f"{PREFIX}/services/{service}/join", json={"participant_id": str(uuid4())}).status_code == 201
        seed(database)
        assert client.get(f"{PREFIX}/dashboard").json() == {
            **dashboard,
            "services": [{**dashboard["services"][0], "waiting": 1}, *dashboard["services"][1:]],
            "statistics": {**dashboard["statistics"], "tokens": {**dashboard["statistics"]["tokens"], "waiting": 1}},
            "events": client.get(f"{PREFIX}/events").json(),
        }
        with database.transaction() as conn:
            grants = conn.execute(
                """SELECT count(*) AS count FROM pg_namespace n CROSS JOIN LATERAL aclexplode(n.nspacl) a
                   WHERE n.nspname = %s AND a.grantee = 0""", (database.schema,),
            ).fetchone()
            assert grants["count"] == 0


def test_fifo_lifecycle_scope_and_restart(ready_db):
    with TestClient(app_for(ready_db)) as client:
        dashboard = client.get(f"{PREFIX}/dashboard").json()
        service, other = [row["id"] for row in dashboard["services"][:2]]
        counter = dashboard["counters"][0]["id"]
        join = f"{PREFIX}/services/{service}/join"
        actions = f"{PREFIX}/counters/{counter}"
        participant = str(uuid4())
        first = client.post(join, json={"participant_id": participant}).json()
        second = client.post(join, json={"participant_id": str(uuid4())}).json()
        assert (first["position"], second["position"]) == (1, 2)
        assert client.post(join, json={"participant_id": participant}).status_code == 409
        assert client.post(f"{PREFIX}/services/{other}/join", json={"participant_id": participant}).json()["position"] == 1
        assert client.get(f"/api/v1/demo/tokens/{first['id']}").status_code == 404
        salon = client.post("/api/v1/demo/queue/join", json={"participant_id": participant}).json()
        assert client.get(f"{PREFIX}/tokens/{salon['id']}").status_code == 404
        assert client.post(f"{actions}/call-next", json={"service_id": other}).status_code == 409
        for item, action in ((first, "no-show"), (second, "start")):
            assert client.post(f"{actions}/call-next", json={"service_id": service}).json()["id"] == item["id"]
            result = client.post(f"{actions}/service/{action}", json={"token_id": item["id"]})
            assert result.json()["status"] == ("no_show" if action == "no-show" else "in_service")
        assert client.post(f"{actions}/service/complete", json={"token_id": second["id"]}).json()["status"] == "completed"
        assert client.post(f"{actions}/service/complete", json={"token_id": second["id"]}).status_code == 409
        assert client.get(actions).json()["status"] == "available"
        remaining = client.post(join, json={"participant_id": participant}).json()
        assert client.post(f"{PREFIX}/tokens/{remaining['id']}/cancel").json()["status"] == "cancelled"
    script = """
import os
from fastapi.testclient import TestClient
from app.main import Settings, create_app
app = create_app(Settings(
    environment="test", storage_mode="postgres", database_url=os.environ["QLS_TEST_DATABASE_URL"],
    database_root_cert=os.getenv("QLS_DATABASE_ROOT_CERT", ""),
), database_schema=os.environ["QLS_RESTART_SCHEMA"])
with TestClient(app) as client:
    token = client.get("/api/v1/demo/simulator/tokens/" + os.environ["QLS_RESTART_TOKEN"]).json()
    assert token["status"] == "completed"
    assert client.get("/api/v1/demo/simulator/statistics").json()["tokens"]["completed"] == 1
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env={**os.environ, "QLS_RESTART_SCHEMA": ready_db.schema, "QLS_RESTART_TOKEN": second["id"]},
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, "A fresh Python backend process failed the persistence check."
    with ready_db.transaction() as conn:
        row = conn.execute("SELECT completed_at, duration_seconds FROM service_sessions WHERE token_id = %s",
                           (second["id"],)).fetchone()
        assert row["completed_at"] is not None and row["duration_seconds"] >= 0
        with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
            salon_branch = conn.execute("SELECT id FROM branches WHERE name = 'Studio North'").fetchone()["id"]
            conn.execute("UPDATE tokens SET branch_id = %s WHERE id = %s", (salon_branch, second["id"]))


def test_transaction_rollback_when_event_insert_fails(ready_db):
    with ready_db.transaction() as conn:
        conn.execute("ALTER TABLE queue_events ADD CONSTRAINT reject_join CHECK (kind <> 'joined')")
    with TestClient(app_for(ready_db)) as client:
        participant = str(uuid4())
        dashboard = client.get(f"{PREFIX}/dashboard").json()
        service = dashboard["services"][0]["id"]
        response = client.post(f"{PREFIX}/services/{service}/join", json={"participant_id": participant})
        assert response.status_code == 503
        assert client.get(f"{PREFIX}/statistics").json()["tokens"]["waiting"] == 0
        assert client.get(f"{PREFIX}/events").json() == []
        with ready_db.transaction() as conn:
            conn.execute("ALTER TABLE queue_events DROP CONSTRAINT reject_join")
        issued = client.post(f"{PREFIX}/services/{service}/join", json={"participant_id": participant}).json()
        assert issued["number"] == "ADM-001"


def test_concurrent_database_issuance_and_operator_claims(ready_db):
    def run_race(*functions):
        barrier = Barrier(len(functions))

        def worker(function):
            with TestClient(app_for(ready_db)) as client:
                barrier.wait(timeout=10)
                return function(client)

        with ThreadPoolExecutor(max_workers=len(functions)) as pool:
            return list(pool.map(worker, functions))

    with TestClient(app_for(ready_db)) as client:
        dashboard = client.get(f"{PREFIX}/dashboard").json()
    service = dashboard["services"][0]["id"]
    counters = [counter["id"] for counter in dashboard["counters"] if service in counter["service_ids"]]
    participant = str(uuid4())

    def join(client, participant_id=participant):
        return client.post(f"{PREFIX}/services/{service}/join", json={"participant_id": participant_id})

    duplicates = run_race(join, join)
    assert sorted(response.status_code for response in duplicates) == [201, 409]
    claims = run_race(*(lambda client, counter=counter: client.post(
        f"{PREFIX}/counters/{counter}/call-next", json={"service_id": service},
    ) for counter in counters))
    assert all(response.status_code == 200 for response in claims)
    assert sum(response.json() is not None for response in claims) == 1
    issued = run_race(*(lambda client: join(client, str(uuid4())) for _ in range(4)))
    assert all(response.status_code == 201 for response in issued)
    assert {response.json()["number"] for response in issued} == {f"ADM-{index:03}" for index in range(2, 6)}


def test_migration_checksum_mismatch_is_rejected(ready_db):
    with ready_db.transaction() as conn:
        conn.execute("UPDATE schema_migrations SET sha256 = 'unexpected'")
    with pytest.raises(StorageUnavailable, match="checksum"):
        migrate(ready_db)



def test_migration_accepts_windows_line_endings_and_legacy_ledger(ready_db, monkeypatch, tmp_path):
    original = migrations.MIGRATIONS / "0001_initial.sql"
    crlf = original.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    (tmp_path / original.name).write_bytes(crlf)
    with monkeypatch.context() as patch:
        patch.setattr(migrations, "MIGRATIONS", tmp_path)
        assert migrate(ready_db) == 0

    with ready_db.transaction() as conn:
        conn.execute("UPDATE schema_migrations SET sha256 = %s", (hashlib.sha256(crlf).hexdigest(),))
    assert migrate(ready_db) == 0
