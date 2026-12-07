import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.auth.access import provision_admin
from app.engine.catalog import catalog_id
from app.engine.models import MissingRecord, QueueConflict
from app.main import Settings, create_app
from app.persistence import migrations

pytestmark = pytest.mark.postgres
ORIGIN = "https://auth.example.invalid"


@pytest.fixture
def identity_server(database, monkeypatch):
    migrations.migrate(database)
    migrations.seed(database)
    key = ec.generate_private_key(ec.SECP256R1())
    jwk = jwt.algorithms.ECAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(kid="local", alg="ES256")

    def load(client):
        data = {"keys": [jwk]}
        client.jwk_set_cache.put(data)
        return data

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", load)

    def headers(subject, **metadata):
        now = int(time.time())
        token = jwt.encode({
            "sub": str(subject), "aud": "authenticated", "iss": ORIGIN + "/auth/v1",
            "iat": now, "exp": now + 120, "role": "authenticated", "user_metadata": metadata,
        }, key, algorithm="ES256", headers={"kid": "local"})
        return {"Authorization": f"Bearer {token}"}

    app = create_app(Settings(
        environment="test", storage_mode="postgres", database_url=database.dsn,
        database_root_cert=database.root_cert, auth_mode="jwks", supabase_url=ORIGIN,
    ), database_schema=database.schema)
    return app, headers


def add_branch(database, org):
    branch, service, counter = uuid4(), uuid4(), uuid4()
    with database.transaction() as conn:
        conn.execute("INSERT INTO branches VALUES (%s, %s, 'Private branch', '', true)", (branch, org))
        conn.execute(
            "INSERT INTO services VALUES (%s, %s, 'Private queue', 'PRI', 5, '', true, true, 0)", (service, branch),
        )
        conn.execute("INSERT INTO counters VALUES (%s, %s, 'Private desk', 'available', 0)", (counter, branch))
        conn.execute("INSERT INTO counter_services VALUES (%s, %s, %s)", (counter, service, branch))
    return branch, service, counter


def test_profiles_are_idempotent_and_ignore_registration_metadata(database, identity_server):
    app, headers = identity_server
    subject = uuid4()

    def initialize(_):
        with TestClient(app) as client:
            response = client.get("/api/v1/me", headers=headers(subject, role="organization_admin"))
            assert response.headers["cache-control"] == "no-store"
            return response.json()

    with ThreadPoolExecutor(max_workers=4) as workers:
        assert list(workers.map(initialize, range(8))) == [{"id": str(subject), "memberships": []}] * 8
    with database.transaction() as conn:
        assert conn.execute("SELECT count(*) AS count FROM user_profiles").fetchone()["count"] == 1
        assert conn.execute("SELECT count(*) AS count FROM organization_memberships").fetchone()["count"] == 0


def test_rbac_scopes_ownership_and_demo_isolation(database, identity_server):
    app, headers = identity_server
    admin, customer, other, operator = (uuid4() for _ in range(4))
    org, second_org = uuid4(), uuid4()
    root = f"/api/v1/organizations/{org}"
    unrelated = f"/api/v1/organizations/{second_org}"

    with TestClient(app) as client:
        for actor in (admin, customer, other, operator):
            assert client.get("/api/v1/me", headers=headers(actor)).status_code == 200
        provision_admin(database, org, admin, "Private organization")
        provision_admin(database, second_org, other, "Second organization")
        with pytest.raises(MissingRecord):
            provision_admin(database, catalog_id("college"), customer, None)
        branch, service, counter = add_branch(database, org)
        second_branch, second_service, second_counter = add_branch(database, org)
        _, foreign_service, _ = add_branch(database, second_org)

        def membership(actor, target, role, enabled=True):
            return client.put(f"{root}/members/{target}", headers=headers(actor),
                              json={"role": role, "enabled": enabled})

        def assignment(actor, target, target_branch, target_counter, enabled=True):
            return client.put(
                f"{root}/operators/{target}/assignments", headers=headers(actor), json={
                    "branch_id": str(target_branch), "counter_id": str(target_counter), "enabled": enabled,
                },
            )

        assert client.get(f"{root}/services").status_code == 401
        assert client.get(f"{root}/services", headers=headers(other)).status_code == 404
        assert client.get(f"{unrelated}/members", headers=headers(admin)).status_code == 404
        assert membership(admin, admin, "operator").status_code == 403
        assert membership(admin, customer, "organization_admin").status_code == 422
        assert membership(admin, customer, "customer").status_code == 204
        assert membership(admin, other, "customer").status_code == 204
        assert membership(admin, operator, "operator").status_code == 204
        assert membership(customer, customer, "operator").status_code == 403
        assert membership(operator, customer, "operator").status_code == 403
        assert assignment(admin, customer, branch, counter).status_code == 409
        assert assignment(admin, operator, branch, second_counter).status_code == 404
        assert assignment(admin, operator, branch, counter).status_code == 204

        services = client.get(f"{root}/services", headers=headers(operator)).json()
        assert [item["id"] for item in services] == [str(service)]
        assert len(client.get(f"{root}/counters", headers=headers(operator)).json()) == 1
        assert client.get(f"{root}/members", headers=headers(operator)).status_code == 403
        assert len(client.get(f"{root}/members", headers=headers(admin)).json()) == 4
        assert client.post(f"{root}/services/{foreign_service}/join", headers=headers(customer)).status_code == 404
        assert client.post(f"{root}/services/{service}/join", headers=headers(operator)).status_code == 403

        joined = client.post(
            f"{root}/services/{service}/join", headers=headers(customer), json={"participant_id": str(other)},
        )
        assert joined.status_code == 201
        token_id = joined.json()["id"]
        private_token = f"{root}/tokens/{token_id}"
        assert client.get(private_token, headers=headers(customer)).json()["position"] == 1
        assert client.get(private_token, headers=headers(other)).status_code == 404
        assert client.post(private_token + "/cancel", headers=headers(other)).status_code == 404
        assert client.get(f"/api/v1/demo/tokens/{token_id}").status_code == 404
        assert client.get(f"/api/v1/demo/simulator/tokens/{token_id}").status_code == 404
        assert client.post(f"/api/v1/demo/simulator/services/{service}/join", json={
            "participant_id": str(customer),
        }).status_code == 404
        assert client.get(
            f"/api/v1/organizations/{catalog_id('college')}/services", headers=headers(customer),
        ).status_code == 404

        call_path = f"{root}/counters/{counter}/call-next"
        assert client.post(call_path, headers=headers(customer), json={"service_id": str(service)}).status_code == 403
        assert client.post(call_path, headers=headers(operator),
                           json={"service_id": str(second_service)}).status_code == 403
        assert client.post(f"{root}/counters/{second_counter}/call-next", headers=headers(operator),
                           json={"service_id": str(second_service)}).status_code == 403
        called = client.post(call_path, headers=headers(operator), json={"service_id": str(service)}).json()
        assert called == {"id": token_id, "number": "PRI-001", "service_id": str(service), "status": "called"}
        for action, status in (("start", "in_service"), ("complete", "completed")):
            served = client.post(f"{root}/counters/{counter}/service/{action}",
                                 headers=headers(operator), json={"token_id": token_id})
            assert served.json()["status"] == status

        second = client.post(f"{root}/services/{service}/join", headers=headers(customer)).json()
        cancelled = client.post(f"{root}/tokens/{second['id']}/cancel", headers=headers(customer))
        assert cancelled.json()["status"] == "cancelled"
        assert membership(admin, operator, "operator", enabled=False).status_code == 204
        assert client.post(call_path, headers=headers(operator), json={"service_id": str(service)}).status_code == 404
    with database.transaction() as conn:
        assert not conn.execute("SELECT 1 FROM operator_assignments WHERE user_id = %s", (operator,)).fetchone()


def test_migration_preserves_milestone_three_tokens(database, monkeypatch, tmp_path):
    original = migrations.MIGRATIONS
    (tmp_path / "0001_initial.sql").write_bytes((original / "0001_initial.sql").read_bytes())
    with monkeypatch.context() as patch:
        patch.setattr(migrations, "MIGRATIONS", tmp_path)
        assert migrations.migrate(database) == 1
    migrations.seed(database)
    salon = catalog_id("salon")
    token = uuid4()
    with database.transaction() as conn:
        conn.execute(
            """INSERT INTO tokens (id, number, ordinal, participant_id, organization_id, branch_id, service_id,
                                   status, created_at) VALUES (%s, 'QLS-001', 1, %s, %s, %s, %s, 'waiting', now())""",
            (token, uuid4(), salon, catalog_id("salon/main"), catalog_id("salon/walk-in")),
        )
    assert migrations.migrate(database) == 1
    with database.transaction() as conn:
        assert conn.execute("SELECT status FROM tokens WHERE id = %s", (token,)).fetchone()["status"] == "waiting"
        assert conn.execute("SELECT is_demo FROM organizations WHERE id = %s", (salon,)).fetchone()["is_demo"]



def test_admin_bootstrap_rejects_conflicting_organization_name(database, identity_server):
    app, headers = identity_server
    owner, candidate, organization = uuid4(), uuid4(), uuid4()
    with TestClient(app) as client:
        for subject in (owner, candidate):
            assert client.get("/api/v1/me", headers=headers(subject)).status_code == 200
        provision_admin(database, organization, owner, "Existing organization")
        provision_admin(database, organization, owner, "Existing organization")
        with pytest.raises(QueueConflict, match="different name"):
            provision_admin(database, organization, candidate, "Intended new organization")
        assert client.get("/api/v1/me", headers=headers(candidate)).json()["memberships"] == []
