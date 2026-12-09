from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.auth.local import LocalIdentity, local_router
from app.auth.routes import protected_router
from app.engine.models import MissingRecord
from app.persistence.migrations import migrate

from test_access import add_branch

pytestmark = pytest.mark.postgres


def test_local_employees_share_only_the_invited_business(database):
    migrate(database)
    app = FastAPI()
    @app.exception_handler(MissingRecord)
    async def missing(_request, _error):
        return JSONResponse({"detail": "Not found."}, status_code=404)

    identity = LocalIdentity("isolated integration signing key " * 2)
    shared = "fixture-local-code"
    app.include_router(local_router(database, identity, shared))
    app.include_router(protected_router(database, identity))
    with TestClient(app) as client:
        def register(name, email, code):
            return client.post("/api/v1/local/business/register", json={
                "business_name": name, "email": email, "code": code,
                "full_name": "Test Employee", "password": "fixture employee passphrase",
            })

        def headers(response):
            assert response.status_code == 201
            return {"Authorization": f"Bearer {response.json()['access_token']}"}

        def memberships(auth):
            return client.get("/api/v1/me", headers=auth).json()["memberships"]

        endpoint = "/api/v1/organizations/"
        assert register("Lakeside", "owner@example.test", shared.upper()).status_code == 400
        with database.transaction() as conn:
            assert conn.execute("SELECT count(*) AS n FROM local_accounts").fetchone()["n"] == 0
            assert conn.execute("SELECT count(*) AS n FROM organizations").fetchone()["n"] == 0
        owner = headers(register("Lakeside", "owner@example.test", shared))
        org = memberships(owner)[0]["id"]
        foreign = headers(register("Riverside", "foreign@example.test", shared))
        other = memberships(foreign)[0]["id"]
        assert org != other
        assert client.get(f"{endpoint}{other}/admin", headers=owner).status_code == 404
        assert register("LAKESIDE", "member@example.test", shared).status_code == 409
        invitation_path = f"{endpoint}{org}/employee-invitations"
        invite = client.post(invitation_path, headers=owner, json={"email": "member@example.test"})
        assert invite.status_code == 201
        code = invite.json()["code"]
        assert register("Riverside", "member@example.test", code).status_code == 400
        assert register("Lakeside", "intruder@example.test", code).status_code == 400
        employee = headers(register("Lakeside", "member@example.test", code))
        assert memberships(employee) == [{"id": org, "name": "Lakeside", "roles": ["operator"]}]
        assert identity.verify(employee["Authorization"].split()[1]).id != identity.verify(owner["Authorization"].split()[1]).id
        assert register("Lakeside", "member@example.test", code).status_code == 400
        assert client.get(f"{endpoint}{other}/operator", headers=employee).status_code == 404
        assert client.get(f"{endpoint}{other}/analytics", headers=employee).status_code == 404
        assert client.post(invitation_path, headers=employee, json={"email": "guest@example.test"}).status_code == 403
        branch, _, counter = add_branch(database, UUID(org))
        body = {"branch_id": str(branch), "counter_id": str(counter), "enabled": True}
        assert client.put(f"{endpoint}{org}/owner-assignment", headers=owner, json=body).status_code == 204
        employee_id = client.get("/api/v1/me", headers=employee).json()["id"]
        assert client.put(f"{endpoint}{org}/operators/{employee_id}/assignments", headers=owner, json=body).status_code == 204
        assert client.get(f"{endpoint}{org}/operator", headers=employee).json() == (
            client.get(f"{endpoint}{org}/operator", headers=owner).json()
        )
        counter_path = f"{endpoint}{org}/counters/{counter}/availability/"
        assert client.post(counter_path + "pause", headers=employee).status_code == 200
        assert client.post(counter_path + "resume", headers=owner).status_code == 200
        with database.transaction() as conn:
            actors = conn.execute(
                "SELECT actor_user_id FROM queue_events WHERE organization_id=%s", (org,),
            ).fetchall()
            assert {str(row["actor_user_id"]) for row in actors} == {
                employee_id, client.get("/api/v1/me", headers=owner).json()["id"],
            }
            assert conn.execute("SELECT count(*) AS n FROM organizations").fetchone()["n"] == 2
