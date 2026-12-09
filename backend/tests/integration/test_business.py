from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.identity import SupabaseVerifier
from app.business.service import issue
from app.engine.catalog import catalog_id
from app.persistence import migrations

from test_access import add_branch

pytestmark = pytest.mark.postgres
ROOT = "/api/v1"


def activation(code):
    return {"code": code, "name": "Lakeside Studio", "category": "Salon", "description": "Walk-in services"}


def test_publication_enrollment_and_revocation(database, identity_server, monkeypatch):
    app, headers = identity_server
    monkeypatch.setattr(SupabaseVerifier, "verified_email", lambda *_: "owner@example.test")
    owner, customer, outsider = (uuid4() for _ in range(3))
    code = issue(database, 24, "owner@example.test")
    with TestClient(app) as client:
        customer_headers = headers(customer)
        owner_headers = headers(owner)
        activate = f"{ROOT}/businesses/activation"
        assert client.post(activate, json=activation(code)).status_code == 401
        assert client.post(activate + "/check", json={"code": code}).status_code == 401
        assert client.post(activate + "/check", headers=owner_headers, json={"code": code}).status_code == 204
        assert client.get(f"{ROOT}/me", headers=owner_headers).json()["memberships"] == []
        with database.transaction() as conn:
            assert conn.execute("SELECT redeemed_at FROM business_activation_codes").fetchone()["redeemed_at"] is None
        assert client.post(activate, json=activation("x" * 80), headers=owner_headers).status_code == 400
        response = client.post(activate, json=activation(code), headers=owner_headers)
        assert response.status_code == 201
        org = response.json()
        assert client.post(activate, json=activation(code), headers=owner_headers).json() == org
        assert client.post(activate, json=activation(code), headers=customer_headers).status_code == 400
        public = f"{ROOT}/businesses/{org}"
        scope = f"{ROOT}/organizations/{org}"
        settings = {"published": True, "enrollment_open": True}
        assert client.get(public).status_code == 404
        assert client.get(f"{ROOT}/businesses/{catalog_id('college')}").status_code == 404
        assert client.put(f"{scope}/publication", headers=owner_headers, json=settings).status_code == 409
        assert client.put(f"{scope}/publication", headers=customer_headers, json=settings).status_code == 404
        branch, service, counter = add_branch(database, org)
        assignment = {"branch_id": str(branch), "counter_id": str(counter), "enabled": True}
        assert client.put(f"{scope}/owner-assignment", headers=owner_headers, json=assignment).status_code == 204
        assert client.put(f"{scope}/publication", headers=owner_headers, json=settings).status_code == 204
        assert client.get(f"{ROOT}/businesses?category=Clinic").json()["businesses"] == []
        assert client.get(f"{ROOT}/businesses?q=LAKESIDE").json()["businesses"][0]["id"] == org
        response = client.get(public)
        assert response.headers["cache-control"] == "no-store"
        first_service = response.json()["services"][0]
        assert (first_service["waiting"], first_service["available_counters"], first_service["operating_counters"]) == (0, 1, 1)
        assert first_service["estimated_wait_minutes"] == 0
        assert client.post(f"{public}/services/{uuid4()}/enroll", headers=customer_headers).status_code == 404
        assert client.get(f"{ROOT}/me", headers=customer_headers).json()["memberships"] == []
        enroll = f"{public}/services/{service}/enroll"
        assert client.post(enroll).status_code == 401
        with database.transaction() as conn:
            conn.execute("ALTER TABLE wait_observations ADD CONSTRAINT fail_observation CHECK (false) NOT VALID")
        assert client.post(enroll, headers=customer_headers).status_code == 503
        assert client.get(f"{ROOT}/me", headers=customer_headers).json()["memberships"] == []
        with database.transaction() as conn:
            assert conn.execute("SELECT count(*) AS n FROM tokens WHERE organization_id=%s", (org,)).fetchone()["n"] == 0
            assert conn.execute("SELECT count(*) AS n FROM customer_notifications WHERE organization_id=%s",
                                (org,)).fetchone()["n"] == 0
            conn.execute("ALTER TABLE wait_observations DROP CONSTRAINT fail_observation")
        token = client.post(enroll, headers=customer_headers)
        assert token.status_code == 201
        assert client.post(enroll, headers=customer_headers).status_code == 409
        assert client.get(f"{ROOT}/me", headers=customer_headers).json()["memberships"][0]["roles"] == ["customer"]
        assert client.get(f"{scope}/operator", headers=customer_headers).status_code == 403
        assert client.get(f"{scope}/tokens/{token.json()['id']}", headers=headers(outsider)).status_code == 404
        assert client.get(public).json()["services"][0]["waiting"] == 1
        assert client.put(f"{scope}/publication", headers=owner_headers,
                          json={"published": False, "enrollment_open": False}).status_code == 204
        assert client.get(public).status_code == 404
        private_token = client.get(f"{scope}/tokens/{token.json()['id']}", headers=customer_headers)
        assert private_token.status_code == 200
        assert private_token.json()["status"] == "waiting"
        assert client.post(f"{scope}/services/{service}/join", headers=customer_headers).status_code == 409
        assert client.put(f"{scope}/publication", headers=owner_headers, json=settings).status_code == 204
        assert client.put(f"{scope}/members/{customer}", headers=owner_headers,
                          json={"role": "customer", "enabled": False}).status_code == 204
        assert client.post(enroll, headers=customer_headers).status_code == 403


def test_one_time_activation_and_email_binding(database, identity_server, monkeypatch):
    app, headers = identity_server
    monkeypatch.setattr(SupabaseVerifier, "verified_email", lambda *_: "owner@example.test")
    code = issue(database, 1, "OWNER@example.test")
    wrong_email = issue(database, 1, "another@example.test")
    expired = issue(database, 1, None)
    revoked = issue(database, 1, None)
    with database.transaction() as conn:
        conn.execute("UPDATE business_activation_codes SET expires_at=clock_timestamp() WHERE id=%s",
                     (expired.split(".")[0],))
        conn.execute("UPDATE business_activation_codes SET revoked_at=clock_timestamp() WHERE id=%s",
                     (revoked.split(".")[0],))

    def activate(secret, identity):
        with TestClient(app) as client:
            return client.post(f"{ROOT}/businesses/activation", json=activation(secret), headers=headers(identity))

    for value in [wrong_email, expired, revoked]:
        assert activate(value, uuid4()).status_code == 400
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda subject: activate(code, subject), [uuid4(), uuid4()]))
    assert sorted(response.status_code for response in responses) == [201, 400]
    with database.transaction() as conn:
        assert conn.execute("SELECT count(*) AS n FROM business_profiles").fetchone()["n"] == 1


def test_migration_upgrades_and_preserves_existing_catalog(database, monkeypatch, tmp_path):
    original = migrations.MIGRATIONS
    for file in sorted(original.glob("*.sql"))[:4]:
        (tmp_path / file.name).write_bytes(file.read_bytes())
    with monkeypatch.context() as patch:
        patch.setattr(migrations, "MIGRATIONS", tmp_path)
        assert migrations.migrate(database) == 4
        migrations.seed(database)
    assert migrations.migrate(database) == 3
    assert migrations.migrate(database) == 0
    with database.transaction() as conn:
        assert conn.execute("SELECT count(*) AS n FROM organizations WHERE is_demo").fetchone()["n"] == 2
        assert conn.execute("SELECT count(*) AS n FROM business_profiles").fetchone()["n"] == 0


def test_discovery_is_bounded_and_searches_matching_active_branches(database, identity_server):
    app, _ = identity_server
    with database.transaction() as conn:
        for index in range(23):
            org, branch, service = uuid4(), uuid4(), uuid4()
            conn.execute("INSERT INTO organizations (id,name,description,active) VALUES (%s,%s,'',true)",
                         (org, f"Catalog {index:02}"))
            conn.execute("INSERT INTO branches VALUES (%s,%s,'City Centre','Pune',true)", (branch, org))
            conn.execute("INSERT INTO services VALUES (%s,%s,'Haircut','CUT',5,'',true,%s,0)",
                         (service, branch, index == 0))
            conn.execute("INSERT INTO business_profiles VALUES (%s,'Salon','',true,%s)", (org, index < 2))
    with TestClient(app) as client:
        url = f"{ROOT}/businesses"
        params = {"q": " Haircut ", "location": "pune ", "category": "Salon"}
        first = client.get(url, params=params).json()
        second = client.get(url, params=params | {"offset": 20}).json()
        assert len(first["businesses"]) == 20 and first["more"]
        assert len(second["businesses"]) == 3 and not second["more"]
        assert second["businesses"][0]["name"] == "Catalog 20"
        assert first["businesses"][0]["branch"] == {"name": "City Centre", "location": "Pune"}
        assert len(client.get(url, params=params | {"open_only": True}).json()["businesses"]) == 1
        assert client.get(url, params=params | {"location": "other"}).json()["businesses"] == []
        assert client.get(url, params=params | {"q": "%' OR 1=1 --"}).json()["businesses"] == []
        assert client.get(url, params={"offset": 10000}).status_code == 422
