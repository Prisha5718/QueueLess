from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.access import Role, change_assignment, change_membership, initialize_profile
from app.engine.catalog import catalog_id
from customer_catalog import fixture_catalog

pytestmark = pytest.mark.postgres


def test_dashboard_membership_scopes_catalog_and_owned_tokens(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    customer, other, operator, administrator = [uuid4() for _ in range(4)]
    with database.transaction() as conn:
        for user, role in ((customer, Role.CUSTOMER), (other, Role.CUSTOMER),
                           (operator, Role.OPERATOR), (administrator, Role.ADMIN)):
            initialize_profile(conn, user)
            change_membership(conn, catalog.organization, user, role, True)
        change_membership(conn, catalog.second_organization, customer, Role.CUSTOMER, True)
        change_assignment(conn, catalog.organization, operator, catalog.main.branch, catalog.main.counter, True)

    route = f"/api/v1/organizations/{catalog.organization}"
    second = f"/api/v1/organizations/{catalog.second_organization}"
    with TestClient(app) as client:
        assert client.get(f"{route}/customer").status_code == 401
        assert client.get(f"{route}/customer", headers={"Authorization": "Bearer invalid"}).status_code == 401
        assert client.get(f"{route}/customer", headers=headers(customer, exp=1)).status_code == 401
        for actor in (operator, administrator):
            assert client.get(f"{route}/customer", headers=headers(actor)).status_code == 403
        assert client.get(f"{second}/customer", headers=headers(other)).status_code == 404
        assert client.get(
            f"/api/v1/organizations/{catalog_id('college')}/customer", headers=headers(customer),
        ).status_code == 404
        assert client.post(f"{route}/services/{catalog.second.service}/join",
                           headers=headers(customer)).status_code == 404
        assert client.post(f"{route}/services/{catalog.archived.service}/join",
                           headers=headers(customer)).status_code == 409
        assert client.post(f"{route}/services/{catalog.annex.service}/join",
                           headers=headers(customer)).status_code == 409

        def dashboard(actor=customer):
            response = client.get(f"{route}/customer", headers=headers(actor))
            assert response.headers["cache-control"] == "no-store"
            return response.json()

        snapshot = dashboard()
        assert snapshot["organization_name"] == "Willow Community Centre"
        assert [branch["id"] for branch in snapshot["branches"]] == [str(catalog.main.branch), str(catalog.annex.branch)]
        assert snapshot["branches"][0]["services"][0]["estimated_wait_minutes"] == 0
        assert not snapshot["branches"][1]["services"][0]["accepting"]
        assert snapshot["branches"][1]["services"][0]["estimated_wait_minutes"] is None
        assert snapshot["active_tokens"] == snapshot["history"] == []

        join = f"{route}/services/{catalog.main.service}/join"
        rival = client.post(join, headers=headers(other)).json()
        assert dashboard()["branches"][0]["services"][0]["estimated_wait_minutes"] == 8
        issued = client.post(join, headers=headers(customer)).json()
        assert client.post(join, headers=headers(customer)).status_code == 409
        assert client.post(f"{second}/services/{catalog.second.service}/join", headers=headers(customer)).status_code == 201
        active = dashboard()["active_tokens"]
        assert [item["id"] for item in active] == [issued["id"]]
        assert active[0]["position"] == 2 and active[0]["estimated_wait_minutes"] == 8
        assert active[0]["branch_name"] == "Central branch"
        assert "participant_id" not in active[0]
        assert dashboard(other)["active_tokens"][0]["id"] == rival["id"]
        assert client.get(f"{route}/tokens/{rival['id']}", headers=headers(customer)).status_code == 404
        assert client.post(f"{route}/tokens/{rival['id']}/cancel", headers=headers(customer)).status_code == 404

        assert client.post(f"{route}/tokens/{rival['id']}/cancel", headers=headers(other)).status_code == 200
        assert dashboard()["active_tokens"][0]["position"] == 1
        call = client.post(
            f"{route}/counters/{catalog.main.counter}/call-next",
            headers=headers(operator), json={"service_id": str(catalog.main.service)},
        )
        assert call.json()["id"] == issued["id"]
        assert dashboard()["active_tokens"][0]["counter_name"] == "Help desk"
        assert client.post(f"{route}/tokens/{issued['id']}/cancel", headers=headers(customer)).status_code == 200
        snapshot = dashboard()
        assert not snapshot["active_tokens"]
        assert [(record["id"], record["status"]) for record in snapshot["history"]] == [(issued["id"], "cancelled")]
        assert client.get(f"{second}/customer", headers=headers(customer)).json()["organization_name"] == "Juniper Learning Hub"
        assert client.get(f"/api/v1/demo/tokens/{issued['id']}").status_code == 404
        assert client.get(f"/api/v1/demo/simulator/tokens/{issued['id']}").status_code == 404


def test_customer_history_is_bounded_newest_first(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    owner = uuid4()
    with database.transaction() as conn:
        initialize_profile(conn, owner)
        change_membership(conn, catalog.organization, owner, Role.CUSTOMER, True)
        for ordinal in range(1, 28):
            conn.execute(
                """INSERT INTO tokens (id, number, ordinal, participant_id, organization_id, branch_id,
                                       service_id, status, created_at, cancelled_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, 'cancelled',
                           now() + %s * interval '1 second', now() + %s * interval '1 second')""",
                (uuid4(), f"VA-{ordinal:03}", ordinal, owner, catalog.organization, catalog.main.branch,
                 catalog.main.service, ordinal, ordinal),
            )
    with TestClient(app) as client:
        data = client.get(f"/api/v1/organizations/{catalog.organization}/customer", headers=headers(owner)).json()
    assert data["history_truncated"]
    assert [row["number"] for row in data["history"]] == [f"VA-{count:03}" for count in range(27, 2, -1)]


def test_revoked_customer_membership_rejects_existing_session(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    owner = uuid4()
    with database.transaction() as conn:
        initialize_profile(conn, owner)
        change_membership(conn, catalog.organization, owner, Role.CUSTOMER, True)
        change_membership(conn, catalog.organization, owner, Role.ADMIN, True)

    authorization = headers(owner)
    route = f"/api/v1/organizations/{catalog.organization}"
    join = f"{route}/services/{catalog.main.service}/join"
    with TestClient(app) as client:
        issued = client.post(join, headers=authorization)
        assert issued.status_code == 201
        token = f"{route}/tokens/{issued.json()['id']}"

        with database.transaction() as conn:
            change_membership(conn, catalog.organization, owner, Role.CUSTOMER, False)

        assert client.get(f"{route}/customer", headers=authorization).status_code == 403
        assert client.get(token, headers=authorization).status_code == 403
        assert client.post(f"{token}/cancel", headers=authorization).status_code == 403
        assert client.post(join, headers=authorization).status_code == 403
