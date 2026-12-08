import asyncio
from time import time
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.auth import realtime
from app.auth.access import Role, change_assignment, change_membership, initialize_profile
from app.auth.identity import Identity
from app.auth.realtime import StreamHub, observe
from app.engine.models import MissingRecord, Organization
from app.persistence.repository import postgres_engine
from customer_catalog import fixture_catalog

pytestmark = pytest.mark.postgres


@pytest.fixture
def scenario(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    customers = [uuid4() for _ in range(4)]
    operator = uuid4()
    with database.transaction() as conn:
        for user in customers + [operator]:
            initialize_profile(conn, user)
            change_membership(conn, catalog.organization, user, Role.OPERATOR if user == operator else Role.CUSTOMER, True)
        change_assignment(conn, catalog.organization, operator, catalog.main.branch, catalog.main.counter, True)
    return app, headers, catalog, customers, operator


def test_inbox_lifecycle_visibility_and_read_state(database, scenario):
    app, headers, catalog, customers, operator = scenario
    root = f"/api/v1/organizations/{catalog.organization}"
    with TestClient(app) as client:
        def get(user):
            response = client.get(root + "/notifications", headers=headers(user))
            assert response.headers["cache-control"] == "no-store"
            return response.json()

        tokens = [
            client.post(root + f"/services/{catalog.main.service}/join", headers=headers(user)).json()["id"]
            for user in customers
        ]
        assert {item["kind"] for item in get(customers[3])["notifications"]} == {"joined"}
        assert client.post(root + f"/services/{catalog.main.service}/join", headers=headers(customers[3])).status_code == 409
        desk = root + f"/counters/{catalog.main.counter}"
        assert client.post(desk + "/call-next", headers=headers(operator),
                           json={"service_id": str(catalog.main.service)}).json()["id"] == tokens[0]
        assert {item["kind"] for item in get(customers[3])["notifications"]} == {"joined", "approaching"}
        first = get(customers[0])
        called = next(item for item in first["notifications"] if item["kind"] == "called")
        assert called["counter_name"] == "Help desk"
        path = root + f"/notifications/{called['id']}/read"
        assert client.put(path, headers=headers(customers[1])).status_code == 404
        assert client.put(path, headers=headers(customers[0])).status_code == 204
        assert get(customers[0])["unread"] == first["unread"] - 1
        assert client.put(path, headers=headers(customers[0])).status_code == 204
        for action in ("start", "complete"):
            assert client.post(desk + "/service/" + action, headers=headers(operator),
                               json={"token_id": tokens[0]}).status_code == 200
        assert client.post(desk + "/call-next", headers=headers(operator),
                           json={"service_id": str(catalog.main.service)}).json()["id"] == tokens[1]
        assert client.post(desk + "/service/no-show", headers=headers(operator),
                           json={"token_id": tokens[1]}).status_code == 200
        assert client.post(root + f"/tokens/{tokens[2]}/cancel", headers=headers(customers[2])).status_code == 200
        assert [item["kind"] for item in get(customers[0])["notifications"]] == [
            "completed", "in_service", "called", "approaching", "joined",
        ]
        assert get(customers[1])["notifications"][0]["kind"] == "no_show"
        assert get(customers[2])["notifications"][0]["kind"] == "cancelled"
        assert len(get(customers[3])["notifications"]) == 2
        assert client.put(root + "/notifications/read-all", headers=headers(customers[0])).status_code == 204
        assert get(customers[0])["unread"] == 0
        assert client.get(f"/api/v1/organizations/{catalog.second_organization}/notifications",
                          headers=headers(customers[0])).status_code == 404
        assert client.get(root + "/notifications", headers=headers(operator)).status_code == 403
        with database.transaction() as conn:
            change_membership(conn, catalog.organization, customers[0], Role.CUSTOMER, False)
        assert client.get(root + "/notifications", headers=headers(customers[0])).status_code == 404


def test_stream_protocol_cleanup_and_revalidation(database, scenario, monkeypatch):
    _, _, catalog, customers, operator = scenario
    monkeypatch.setattr(realtime, "INTERVAL_SECONDS", 0.03)
    monkeypatch.setattr(realtime, "SUBJECT_LIMIT", 1)

    async def exercise():
        hub = StreamHub()
        user = Identity(customers[0], int(time()) + 30)
        response = await hub.open(database, catalog.organization, user, Role.CUSTOMER)
        assert response.headers["cache-control"] == "no-store"
        with pytest.raises(HTTPException, match="limit"):
            await hub.open(database, catalog.organization, user, Role.CUSTOMER)
        stream = response.body_iterator
        assert "ready" in await anext(stream)
        assert "heartbeat" in await anext(stream)
        with database.transaction() as conn:
            change_membership(conn, catalog.organization, customers[0], Role.CUSTOMER, False)
        assert "revoked" in await anext(stream)
        await stream.aclose()
        assert not hub.slots
        identity = Identity(operator, int(time()) + 30)
        response = await hub.open(database, catalog.organization, identity, Role.OPERATOR)
        stream = response.body_iterator
        assert "ready" in await anext(stream)
        with database.transaction() as conn:
            change_assignment(conn, catalog.organization, operator, catalog.main.branch, catalog.main.counter, False)
        assert await anext(stream) == "event: changed\ndata: {}\n\n"
        await stream.aclose()
        assert not hub.slots
        with pytest.raises(HTTPException) as expired:
            await hub.open(database, catalog.organization, Identity(operator, 1), Role.OPERATOR)
        assert expired.value.status_code == 401
        clock = time()
        monkeypatch.setattr(realtime, "time", lambda: clock)
        expires_at = int(clock) + 20
        response = await hub.open(database, catalog.organization, Identity(operator, expires_at), Role.OPERATOR)
        stream = response.body_iterator
        assert "ready" in await anext(stream)
        clock = expires_at
        assert "expired" in await anext(stream)
        await stream.aclose()
        assert not hub.slots

    asyncio.run(asyncio.wait_for(exercise(), 8))


def test_committed_scoped_changes_and_rollback(database, scenario):
    app, headers, catalog, customers, operator = scenario
    root = f"/api/v1/organizations/{catalog.organization}"
    with TestClient(app) as client:
        path = root + "/events/customer"
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer invalid"}).status_code == 401
        assert client.get(path, headers=headers(customers[0], exp=1)).status_code == 401
        assert client.get(path, headers=headers(operator)).status_code == 403
        assert client.get(f"/api/v1/organizations/{catalog.second_organization}/events/customer",
                          headers=headers(customers[0])).status_code == 404
        org = catalog.organization
        customer = customers[0]
        stamp, digest = observe(database, org, customer, Role.CUSTOMER, None)
        with pytest.raises(RuntimeError):
            with database.transaction() as conn:
                with postgres_engine(conn, Organization(org, "Willow Community Centre")) as engine:
                    engine.join(catalog.main.service, customer)
                raise RuntimeError("Force rollback")
        assert observe(database, org, customer, Role.CUSTOMER, None) == (stamp, digest)
        assert client.get(root + "/notifications", headers=headers(customer)).json()["unread"] == 0
        response = client.post(root + f"/services/{catalog.annex.service}/join", headers=headers(customer))
        assert response.status_code == 409
        token = client.post(root + f"/services/{catalog.main.service}/join", headers=headers(customer)).json()
        assert observe(database, org, customer, Role.CUSTOMER, (*stamp, digest))[1] != digest
        with database.transaction() as conn:
            change_assignment(conn, org, operator, catalog.main.branch, catalog.main.counter, False)
            change_assignment(conn, org, operator, catalog.annex.branch, catalog.annex.counter, True)
        stamp, digest = observe(database, org, operator, Role.OPERATOR, None)
        client.post(root + f"/tokens/{token['id']}/cancel", headers=headers(customer))
        assert observe(database, org, operator, Role.OPERATOR, (*stamp, digest))[1] == digest
        with pytest.raises(MissingRecord):
            observe(database, catalog.second_organization, customer, Role.CUSTOMER, None)


def test_migration_upgrade_and_bounded_inbox(database, monkeypatch, tmp_path):
    from app.persistence import migrations

    original = migrations.MIGRATIONS
    for file in sorted(original.glob("*.sql"))[:2]:
        (tmp_path / file.name).write_bytes(file.read_bytes())
    with monkeypatch.context() as patch:
        patch.setattr(migrations, "MIGRATIONS", tmp_path)
        assert migrations.migrate(database) == 2
    catalog = fixture_catalog(database)
    user = uuid4()
    with database.transaction() as conn:
        initialize_profile(conn, user)
        change_membership(conn, catalog.organization, user, Role.CUSTOMER, True)
    assert migrations.migrate(database) == 3
    assert migrations.migrate(database) == 0
    org = Organization(catalog.organization, "Willow Community Centre")
    for _ in range(11):
        with database.transaction() as conn:
            with postgres_engine(conn, org) as engine:
                token = engine.join(catalog.main.service, user).token
        with database.transaction() as conn:
            with postgres_engine(conn, org) as engine:
                engine.cancel(token.id)
    inbox = realtime.inbox(database, org.id, user)
    assert inbox.unread == 33
    assert len(inbox.notifications) == 30
    realtime.mark_read(database, org.id, user, None)
    assert realtime.inbox(database, org.id, user).unread == 0


def test_stream_admission_released_on_send_failures_and_database_outage(database, scenario, monkeypatch):
    _, _, catalog, customers, _ = scenario

    monkeypatch.setattr(realtime, "SEND_TIMEOUT_SECONDS", 0.03)
    monkeypatch.setattr(realtime, "INTERVAL_SECONDS", 0.03)

    async def exercise():
        hub = realtime.StreamHub()
        identity = Identity(customers[0], int(time()) + 30)
        scope = {"type": "http", "asgi": {"spec_version": "2.4"}}

        async def receive():
            await asyncio.Event().wait()

        async def broken_send(message):
            raise OSError("Client disconnected before receiving the headers")

        response = await hub.open(database, catalog.organization, identity, Role.CUSTOMER)
        await response(scope, receive, broken_send)
        assert not hub.slots

        async def stalled_send(message):
            if message["type"] == "http.response.body":
                await asyncio.Event().wait()

        response = await hub.open(database, catalog.organization, identity, Role.CUSTOMER)
        await response(scope, receive, stalled_send)
        assert not hub.slots

        def unavailable(*args):
            raise realtime.StorageUnavailable("Fixture database offline.")

        response = await hub.open(database, catalog.organization, identity, Role.CUSTOMER)
        stream = response.body_iterator
        assert "ready" in await anext(stream)
        with monkeypatch.context() as patch:
            patch.setattr(realtime, "observe", unavailable)
            with pytest.raises(StopAsyncIteration):
                await anext(stream)
            assert not hub.slots
            with pytest.raises(realtime.StorageUnavailable):
                await hub.open(database, catalog.organization, identity, Role.CUSTOMER)
            assert not hub.slots

    asyncio.run(asyncio.wait_for(exercise(), 8))
