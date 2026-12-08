from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.access import Role, change_assignment, change_membership, initialize_profile
from customer_catalog import fixture_catalog

pytestmark = pytest.mark.postgres


def test_analytics_scope_and_committed_observations(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    admin, customer, operator = [uuid4() for _ in range(3)]
    with database.transaction() as conn:
        for user, role in ((admin, Role.ADMIN), (customer, Role.CUSTOMER), (operator, Role.OPERATOR)):
            initialize_profile(conn, user)
            change_membership(conn, catalog.organization, user, role, True)
        change_assignment(conn, catalog.organization, operator, catalog.main.branch, catalog.main.counter, True)
    root = f"/api/v1/organizations/{catalog.organization}"
    query = root + "/analytics"
    path = root + f"/services/{catalog.main.service}/join"
    day = datetime.now(UTC).date().isoformat()
    archived = uuid4()
    with database.transaction() as conn:
        conn.execute(
            """INSERT INTO tokens (id,number,ordinal,participant_id,organization_id,branch_id,service_id,
                 status,created_at,cancelled_at) VALUES (%s,'AR-001',1,%s,%s,%s,%s,'cancelled',
                 '2025-01-06 23:45:00+00','2025-01-06 23:45:00+00')""",
            (archived, customer, catalog.organization, catalog.archived.branch, catalog.archived.service),
        )

    with TestClient(app) as client:
        assert client.get(query).status_code == 401
        assert client.get(query, headers=headers(customer)).status_code == 403
        assert client.get(query, headers=headers(operator)).status_code == 403
        assert client.get(query, headers=headers(admin), params={"branch": catalog.second.branch}).status_code == 404
        assert client.get(query, headers=headers(admin), params={"counter": catalog.second.counter}).status_code == 404
        assert client.get(query, headers=headers(admin), params={
            "counter": catalog.annex.counter, "service": catalog.main.service,
        }).status_code == 404
        assert client.get(query, headers=headers(admin), params={"start": "2025-01-01", "end": "2026-01-01"}).status_code == 422
        created = client.post(path, headers=headers(customer))
        assert created.status_code == 201
        identifier = UUID(created.json()["id"])
        assert client.post(path, headers=headers(customer)).status_code == 409
        desk = root + f"/counters/{catalog.main.counter}"
        assert client.post(desk + "/call-next", headers=headers(operator),
                           json={"service_id": str(catalog.main.service)}).status_code == 200
        for action in ("start", "complete"):
            assert client.post(desk + f"/service/{action}", headers=headers(operator),
                               json={"token_id": str(identifier)}).status_code == 200
        with database.transaction() as conn:
            observation = conn.execute("SELECT * FROM wait_observations").fetchone()
            assert observation["token_id"] == identifier
            assert observation["features"]["ahead"] == 0
            assert observation["features"]["operating"] == 1
            assert observation["baseline_seconds"] == 0
            conn.execute("UPDATE tokens SET created_at=called_at-interval '2 minutes' WHERE id=%s", (identifier,))
        result = client.get(query, headers=headers(admin), params={"start": day, "end": day})
        assert result.status_code == 200, result.text
        assert result.headers["cache-control"] == "no-store"
        summary = result.json()["summary"]
        assert summary["issued"] == summary["completed"] == summary["baseline_labels"] == 1
        assert summary["wait_avg"] == summary["wait_median"] == summary["wait_p90"] == 120
        assert summary["baseline_mae"] == 120
        assert result.json()["counters"][0]["key"] == str(catalog.main.counter)
        assert "participant_id" not in result.text
        result = client.get(query, headers=headers(admin), params={
            "timezone": "Asia/Kolkata", "start": "2025-01-07", "end": "2025-01-07",
            "branch": catalog.archived.branch,
        })
        assert result.status_code == 200, result.text
        assert result.json()["summary"]["cancelled"] == 1
        assert result.json()["summary"]["wait_avg"] is None
        assert result.json()["hours"][0]["key"] == "5"
        assert result.json()["weekdays"][0]["key"] == "2"
        assert client.get(query, headers=headers(admin), params={
            "start": "2025-01-07", "end": "2025-01-07", "timezone": "UTC",
        }).json()["summary"]["issued"] == 0
        with database.transaction() as conn:
            change_membership(conn, catalog.organization, admin, Role.ADMIN, False)
        assert client.get(query, headers=headers(admin)).status_code == 404


def test_observation_failure_rolls_back_private_join(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    customer = uuid4()
    with database.transaction() as conn:
        initialize_profile(conn, customer)
        change_membership(conn, catalog.organization, customer, Role.CUSTOMER, True)
        conn.execute("ALTER TABLE wait_observations ADD CONSTRAINT fail_new_rows CHECK (false) NOT VALID")
    root = f"/api/v1/organizations/{catalog.organization}"
    with TestClient(app) as client:
        assert client.post(root + f"/services/{catalog.main.service}/join", headers=headers(customer)).status_code == 503
        assert client.get(root + "/notifications", headers=headers(customer)).json()["unread"] == 0
    with database.transaction() as conn:
        assert conn.execute("SELECT count(*) AS total FROM tokens").fetchone()["total"] == 0
        assert conn.execute("SELECT count(*) AS total FROM wait_observations").fetchone()["total"] == 0


def test_milestone_seven_upgrade_preserves_unobserved_history(database, monkeypatch, tmp_path):
    from app.persistence import migrations

    original = migrations.MIGRATIONS
    for file in sorted(original.glob("*.sql"))[:3]:
        (tmp_path / file.name).write_bytes(file.read_bytes())
    with monkeypatch.context() as patch:
        patch.setattr(migrations, "MIGRATIONS", tmp_path)
        assert migrations.migrate(database) == 3
    catalog = fixture_catalog(database)
    identifier = uuid4()
    with database.transaction() as conn:
        conn.execute(
            """INSERT INTO tokens (id,number,ordinal,participant_id,organization_id,branch_id,service_id,
                 status,created_at,cancelled_at) VALUES (%s,'OLD-001',1,%s,%s,%s,%s,'cancelled',now(),now())""",
            (identifier, uuid4(), catalog.organization, catalog.main.branch, catalog.main.service),
        )
    assert migrations.migrate(database) == 2
    assert migrations.migrate(database) == 0
    with database.transaction() as conn:
        assert conn.execute("SELECT status FROM tokens WHERE id=%s", (identifier,)).fetchone()["status"] == "cancelled"
        assert conn.execute("SELECT count(*) AS total FROM wait_observations").fetchone()["total"] == 0


def test_analytics_uses_local_midnight_at_dst_boundaries(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    administrator = uuid4()
    with database.transaction() as conn:
        initialize_profile(conn, administrator)
        change_membership(conn, catalog.organization, administrator, Role.ADMIN, True)
        for ordinal, stamp in enumerate((
            "2025-03-09 04:59:59+00", "2025-03-09 05:00:00+00",
            "2025-03-10 03:59:59+00", "2025-03-10 04:00:00+00",
            "2025-11-02 03:59:59+00", "2025-11-02 05:30:00+00",
            "2025-11-02 06:30:00+00", "2025-11-03 05:00:00+00",
        ), start=1):
            conn.execute(
                """INSERT INTO tokens (id,number,ordinal,participant_id,organization_id,branch_id,service_id,
                     status,created_at,cancelled_at) VALUES (%s,%s,%s,%s,%s,%s,%s,'cancelled',%s,%s)""",
                (uuid4(), f"DST-{ordinal}", ordinal, uuid4(), catalog.organization,
                 catalog.main.branch, catalog.main.service, stamp, stamp),
            )
    with TestClient(app) as client:
        for day, hours in (("2025-03-09", {"0": 1, "23": 1}), ("2025-11-02", {"1": 2})):
            result = client.get(f"/api/v1/organizations/{catalog.organization}/analytics",
                                headers=headers(administrator),
                                params={"start": day, "end": day, "timezone": "America/New_York"})
            assert result.status_code == 200
            report = result.json()
            assert report["summary"]["issued"] == 2
            assert {row["key"]: row["issued"] for row in report["hours"]} == hours
