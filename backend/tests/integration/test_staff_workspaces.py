from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.access import Role, change_assignment, change_membership, initialize_profile
from customer_catalog import fixture_catalog

pytestmark = pytest.mark.postgres


@pytest.fixture
def staff(database, identity_server):
    app, headers = identity_server
    catalog = fixture_catalog(database)
    users = {role: uuid4() for role in ("admin", "customer", "other", "operator", "unassigned")}
    with database.transaction() as conn:
        for name, subject in users.items():
            initialize_profile(conn, subject)
            role = {"admin": Role.ADMIN, "customer": Role.CUSTOMER, "other": Role.CUSTOMER,
                    "operator": Role.OPERATOR, "unassigned": Role.OPERATOR}[name]
            change_membership(conn, catalog.organization, subject, role, True)
        change_assignment(conn, catalog.organization, users["operator"], catalog.main.branch, catalog.main.counter, True)
    with TestClient(app) as client:
        yield client, catalog, users, {name: headers(subject) for name, subject in users.items()}


def test_operator_scope_fifo_concurrency_and_lifecycle(staff, database):
    client, catalog, users, auth = staff
    route = f"/api/v1/organizations/{catalog.organization}"
    operator = auth["operator"]
    counter = f"{route}/counters/{catalog.main.counter}"
    assert client.get(f"{route}/operator").status_code == 401
    for actor in ("admin", "customer"):
        assert client.get(f"{route}/operator", headers=auth[actor]).status_code == 403
    assert client.get(f"{route}/operator", headers=auth["unassigned"]).json()["counters"] == []
    assert client.get(f"{route}/admin", headers=operator).status_code == 403
    assert client.post(f"{counter}/availability/pause", headers=auth["unassigned"]).status_code == 403
    assert client.post(f"{counter}/call-next", headers=operator,
                       json={"service_id": str(catalog.annex.service)}).status_code == 403
    assert client.get(f"/api/v1/organizations/{catalog.second_organization}/operator", headers=operator).status_code == 404
    extra = uuid4()
    with database.transaction() as conn:
        conn.execute("INSERT INTO counters VALUES (%s, %s, 'Second desk', 'available', 0)", (extra, catalog.main.branch))
        conn.execute("INSERT INTO counter_services VALUES (%s, %s, %s)", (extra, catalog.main.service, catalog.main.branch))
        change_assignment(conn, catalog.organization, users["unassigned"], catalog.main.branch, extra, True)
        change_membership(conn, catalog.organization, users["operator"], Role.CUSTOMER, True)

    join = f"{route}/services/{catalog.main.service}/join"
    first = client.post(join, headers=auth["customer"]).json()["id"]
    second = client.post(join, headers=auth["other"]).json()["id"]
    snapshot = client.get(f"{route}/operator", headers=operator)
    assert snapshot.headers["cache-control"] == "no-store"
    desk, = snapshot.json()["counters"]
    upcoming = desk["queues"][0]["upcoming"]
    assert [token["id"] for token in upcoming] == [first, second]
    assert all(set(token) == {"id", "number", "service_id", "status", "created_at"} for token in upcoming)
    assert upcoming[0]["created_at"] <= upcoming[1]["created_at"]
    assert client.get(f"{route}/customer", headers=operator).status_code == 200
    payload = {"service_id": str(catalog.main.service), "expected_token_id": first}

    def call(path, headers):
        return client.post(f"{path}/call-next", headers=headers, json=payload)

    other_counter = f"{route}/counters/{extra}"
    with ThreadPoolExecutor(2) as pool:
        responses = [pool.submit(call, counter, operator), pool.submit(call, other_counter, auth["unassigned"])]
        results = [response.result() for response in responses]
    assert sorted(result.status_code for result in results) == [200, 409]
    assert next(result.json() for result in results if result.status_code == 200)["id"] == first
    active_path, active_auth = (counter, operator) if results[0].status_code == 200 else (other_counter, auth["unassigned"])
    assert client.post(f"{active_path}/availability/close", headers=active_auth).status_code == 409
    assert client.post(f"{active_path}/service/start", headers=active_auth, json={"token_id": second}).status_code == 404
    assert client.post(f"{active_path}/service/complete", headers=active_auth, json={"token_id": first}).status_code == 409
    assert client.post(f"{active_path}/service/start", headers=active_auth, json={"token_id": first}).status_code == 200
    assert client.get(f"{route}/tokens/{first}", headers=auth["customer"]).json()["status"] == "in_service"
    assert client.post(f"{active_path}/service/complete", headers=active_auth, json={"token_id": first}).status_code == 200
    assert client.post(f"{active_path}/service/complete", headers=active_auth, json={"token_id": first}).status_code == 404
    assert client.post(f"{counter}/call-next", headers=operator,
                       json={**payload, "expected_token_id": second}).json()["id"] == second
    assert client.post(f"{counter}/service/no-show", headers=operator, json={"token_id": second}).status_code == 200
    for action, state in (("pause", "paused"), ("resume", "available"), ("close", "closed"), ("reopen", "available")):
        response = client.post(f"{counter}/availability/{action}", headers=operator)
        assert response.json()["status"] == state
    assert client.get(f"/api/v1/demo/tokens/{first}").status_code == 404
    assert client.get(f"/api/v1/demo/simulator/tokens/{first}").status_code == 404


def test_admin_catalog_membership_and_safe_assignment_changes(staff):
    client, catalog, users, auth = staff
    route = f"/api/v1/organizations/{catalog.organization}"
    admin = auth["admin"]

    def write(path, body, status=201, method="POST"):
        response = client.request(method, route + path, headers=admin, json=body)
        assert response.status_code == status, response.text
        return response.json() if response.content else None

    assert client.get(f"{route}/admin", headers=auth["customer"]).status_code == 403
    assert client.get(f"{route}/customer", headers=admin).status_code == 403
    assert client.get(f"/api/v1/organizations/{catalog.second_organization}/admin", headers=admin).status_code == 404
    branch_body = {"name": "Test reception", "location": "Lobby", "active": True}
    branch = write("/admin/branches", branch_body)
    write(f"/admin/branches/{catalog.second.branch}", branch_body, 404, "PUT")
    write(f"/admin/branches/{branch}", {**branch_body, "name": "Reception"}, 200, "PUT")
    service_body = {"name": "Appointments", "branch_id": branch, "prefix": "AP", "minutes": 5}
    service = write("/admin/services", service_body)
    write("/admin/services", {**service_body, "minutes": 0}, 422)
    counter_body = {"name": "Reception desk", "branch_id": branch, "service_ids": [service]}
    counter = write("/admin/counters", counter_body)
    write(f"/admin/counters/{counter}", {**counter_body, "service_ids": [str(catalog.main.service)]}, 404, "PUT")
    member = f"/members/{users['unassigned']}"
    write(f"/members/{users['admin']}", {"role": "operator", "enabled": True}, 403, "PUT")
    write(member, {"role": "organization_admin", "enabled": True}, 422, "PUT")
    assignment = f"/operators/{users['unassigned']}/assignments"
    grant = {"branch_id": branch, "counter_id": counter, "enabled": True}
    write(assignment, {**grant, "branch_id": str(catalog.second.branch)}, 404, "PUT")
    write(assignment, grant, 204, "PUT")
    join = f"{route}/services/{service}/join"
    issued = client.post(join, headers=auth["customer"]).json()["id"]
    write(f"/admin/branches/{branch}", {**branch_body, "active": False}, 409, "PUT")
    write(f"/admin/counters/{counter}", {**counter_body, "service_ids": []}, 409, "PUT")
    write(f"/admin/services/{service}", {**service_body, "accepting": False}, 200, "PUT")
    assert client.post(join, headers=auth["other"]).status_code == 409
    path = f"{route}/counters/{counter}"
    operator = auth["unassigned"]
    assert client.post(f"{path}/call-next", headers=operator, json={"service_id": service}).json()["id"] == issued
    write(assignment, {**grant, "enabled": False}, 409, "PUT")
    write(member, {"role": "operator", "enabled": False}, 409, "PUT")
    write(f"/operators/{users['operator']}/assignments", grant, 204, "PUT")
    write(member, {"role": "operator", "enabled": False}, 204, "PUT")
    assert client.get(f"{route}/operator", headers=operator).status_code == 404
    assert client.post(f"{path}/service/start", headers=operator, json={"token_id": issued}).status_code == 404
    for action in ("start", "complete"):
        assert client.post(f"{path}/service/{action}", headers=auth["operator"], json={"token_id": issued}).status_code == 200
    write(f"/admin/counters/{counter}", {**counter_body, "service_ids": []}, 409, "PUT")
    write(f"/admin/counters/{counter}", {**counter_body, "name": "Updated desk"}, 200, "PUT")
    write(f"/admin/services/{service}", {**service_body, "prefix": "NEW"}, 409, "PUT")
    write(f"/admin/branches/{branch}", {**branch_body, "active": False}, 200, "PUT")
    overview = client.get(f"{route}/admin", headers=admin)
    assert overview.headers["cache-control"] == "no-store"
    data = overview.json()
    assert data["tokens"]["completed"] == 1
    assert not any(item["user_id"] == str(users["unassigned"]) for item in data["assignments"])
    assert client.get(f"{route}/customer", headers=auth["customer"]).json()["history"][0]["id"] == issued


def test_staff_cache_controls_and_create_update_boundaries(staff):
    client, catalog, _, auth = staff
    route = f"/api/v1/organizations/{catalog.organization}"
    admin = auth["admin"]
    for response, status in (
        (client.get(f"{route}/admin"), 401),
        (client.get(f"{route}/operator", headers=auth["customer"]), 403),
        (client.get(f"{route}/admin", headers={"Authorization": "Bearer invalid"}), 401),
        (client.get(f"{route}/admin", headers=auth["operator"]), 403),
        (client.put(f"{route}/admin/branches/{uuid4()}", headers=admin, json={"name": "Missing"}), 404),
        (client.post(f"{route}/admin/branches", headers=admin, json={"name": " "}), 422),
    ):
        assert response.status_code == status
        assert response.headers["cache-control"] == "no-store"

    response = client.post(f"{route}/admin/branches?identifier={catalog.main.branch}",
                           headers=admin, json={"name": "New reception"})
    assert response.status_code == 201
    assert response.json() != str(catalog.main.branch)
    branches = client.get(f"{route}/admin", headers=admin).json()["branches"]
    assert next(b["name"] for b in branches if b["id"] == str(catalog.main.branch)) == "Central branch"
    assert "no-store" not in client.get("/api/v1/demo/queue").headers.get("cache-control", "")


def test_revoking_assignment_or_membership_during_service(staff, database):
    client, catalog, users, auth = staff
    route = f"/api/v1/organizations/{catalog.organization}"
    counter = f"{route}/counters/{catalog.main.counter}"
    operator = auth["operator"]
    admin = auth["admin"]
    with database.transaction() as conn:
        change_membership(conn, catalog.organization, users["operator"], Role.CUSTOMER, True)
    join = client.post(f"{route}/services/{catalog.main.service}/join", headers=auth["customer"])
    assert join.status_code == 201
    token = join.json()["id"]
    payload = {"service_id": str(catalog.main.service), "expected_token_id": token}
    assert client.post(f"{counter}/call-next", headers=operator, json=payload).status_code == 200
    assert client.post(f"{counter}/service/start", headers=operator, json={"token_id": token}).status_code == 200
    scope = {"branch_id": str(catalog.main.branch), "counter_id": str(catalog.main.counter)}
    assignment = f"{route}/operators/{users['operator']}/assignments"
    replacement = f"{route}/operators/{users['unassigned']}/assignments"
    revoke = {"role": "operator", "enabled": False}
    membership = f"{route}/members/{users['operator']}"
    assert client.put(assignment, headers=admin, json={**scope, "enabled": False}).status_code == 409
    blocked = client.put(membership, headers=admin, json=revoke)
    assert blocked.status_code == 409
    assert blocked.headers["cache-control"] == "no-store"
    assert client.put(replacement, headers=admin, json={**scope, "enabled": True}).status_code == 204
    assert client.put(assignment, headers=admin, json={**scope, "enabled": False}).status_code == 204
    assert client.get(f"{route}/operator", headers=operator).json()["counters"] == []
    assert client.post(f"{counter}/service/complete", headers=operator, json={"token_id": token}).status_code == 403
    assert client.put(membership, headers=admin, json=revoke).status_code == 204
    assert client.get(f"{route}/operator", headers=operator).status_code == 403
    assert client.get(f"{route}/customer", headers=operator).status_code == 200
    assert client.post(f"{counter}/service/complete", headers=auth["unassigned"],
                       json={"token_id": token}).status_code == 200
