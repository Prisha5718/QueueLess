from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import Settings, create_app

PREFIX = "/api/v1/demo/simulator"


@pytest.fixture
def client():
    with TestClient(create_app(Settings(environment="test"))) as client:
        yield client


def test_simulator_workflow(client):
    dashboard = client.get(f"{PREFIX}/dashboard").json()
    service = dashboard["services"][0]["id"]
    counter = dashboard["counters"][0]["id"]
    join = f"{PREFIX}/services/{service}/join"
    actions = f"{PREFIX}/counters/{counter}"
    participant = str(uuid4())
    assert len(client.get(f"{PREFIX}/services").json()) == 4
    assert len(client.get(f"{PREFIX}/counters").json()) == 4
    assert client.post(f"{actions}/call-next", json={"service_id": service}).json() is None
    result = client.post(join, json={"participant_id": participant})
    assert result.status_code == 201
    issued = result.json()
    assert issued["position"] == 1 and issued["estimated_wait_minutes"] == 0
    assert "participant_id" not in issued
    body = {"token_id": issued["id"]}
    assert client.get(f"{PREFIX}/services/{service}/queue").json()["waiting"] == 1
    assert client.post(join, json={"participant_id": participant}).status_code == 409
    assert client.post(f"{actions}/call-next", json={"service_id": service}).json()["status"] == "called"
    assert client.get(actions).json()["token"]["id"] == issued["id"]
    assert client.post(f"{actions}/service/start", json=body).json()["status"] == "in_service"
    assert client.post(f"{actions}/service/complete", json=body).json()["status"] == "completed"
    assert client.post(f"{actions}/service/complete", json=body).status_code == 409
    assert client.get(f"{PREFIX}/tokens/{issued['id']}").json()["status"] == "completed"
    assert client.get(f"{PREFIX}/statistics").json()["tokens"]["completed"] == 1
    assert client.get(f"{PREFIX}/events").json()[0]["kind"] == "completed"
    assert client.post(f"{actions}/availability/pause").json()["status"] == "paused"
    assert client.post(f"{actions}/availability/close").json()["status"] == "closed"
    assert client.post(f"{actions}/availability/reopen").json()["status"] == "available"


def test_invalid_requests_and_production_restriction(client):
    assert client.get(f"{PREFIX}/tokens/{uuid4()}").status_code == 404
    assert client.get(f"{PREFIX}/services/bad/queue").status_code == 422
    counter = client.get(f"{PREFIX}/counters").json()[0]
    service = client.get(f"{PREFIX}/services").json()[1]
    invalid = client.post(f"{PREFIX}/counters/{counter['id']}/call-next", json={"service_id": service["id"]})
    assert invalid.status_code == 409
    assert isinstance(invalid.json()["detail"], str)
    assert client.post(f"{PREFIX}/services/{service['id']}/join", json={
        "participant_id": str(uuid4()), "name": "unnecessary",
    }).status_code == 422
    with TestClient(create_app(Settings(
        environment="production", storage_mode="postgres", database_url="postgresql://app@db.example.invalid/db",
        auth_mode="jwks", supabase_url="https://auth.example.invalid",
        frontend_origins=["https://queue.example.invalid"],
    ))) as production:
        assert production.get(f"{PREFIX}/dashboard").status_code == 404
        assert production.post(f"{PREFIX}/services/{service['id']}/join", json={}).status_code == 404
        assert production.get("/openapi.json").status_code == 404
