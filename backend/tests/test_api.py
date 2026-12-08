from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import Settings, create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(environment="development", supabase_url="", database_url=""))) as client:
        yield client


def test_service_health(client):
    assert client.get("/").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/api/v1/health").json() == {
        "name": "QueueLess", "status": "ok", "version": "0.1.0",
        "environment": "development", "database": "not_configured",
    }


def test_health_reports_configuration_without_secrets():
    settings = Settings(environment="test", supabase_url="https://example.invalid", database_url="private-dsn")
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/health")
    assert response.json()["database"] == "configured_not_connected"
    assert settings.database_url.get_secret_value() not in response.text


def test_demo_workflow(client):
    prefix = "/api/v1/demo"
    participant = {"participant_id": str(uuid4())}
    response = client.post(f"{prefix}/queue/join", json=participant)
    assert response.status_code == 201
    token = response.json()
    assert token["position"] == 1 and token["estimated_wait_minutes"] == 0
    assert client.get(f"{prefix}/queue").json()["waiting"] == 1
    assert client.post(f"{prefix}/queue/join", json=participant).status_code == 409
    path = f"{prefix}/tokens/{token['id']}"
    assert client.get(path).json() == token
    assert client.post(path + "/cancel").json()["status"] == "cancelled"
    assert client.post(path + "/cancel").status_code == 409
    assert client.get(f"{prefix}/queue").json()["waiting"] == 0


def test_demo_rejects_invalid_input(client):
    prefix = "/api/v1/demo"
    assert client.post(f"{prefix}/queue/join", json={"participant_id": "invalid"}).status_code == 422
    response = client.post(f"{prefix}/queue/join", json={"participant_id": str(uuid4()), "name": "example"})
    assert response.status_code == 422
    assert "example" not in response.text
    assert client.get(f"{prefix}/tokens/{uuid4()}").status_code == 404


def test_demo_routes_are_absent_in_production():
    with TestClient(create_app(Settings(
        environment="production", storage_mode="postgres", database_url="postgresql://app@db.example.invalid/db",
        auth_mode="jwks", supabase_url="https://auth.example.invalid",
        frontend_origins=["https://queue.example.invalid"],
    ))) as client:
        assert client.get("/api/v1/demo/queue").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_development_cors(client):
    def preflight(origin):
        return client.options("/api/v1/demo/queue/join", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        })

    assert preflight("http://localhost:3000").headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in preflight("https://example.invalid").headers


def test_salon_snapshot_distinguishes_total_position_and_estimate(client):
    prefix = "/api/v1/demo/queue"
    assert client.get(f"{prefix}/snapshot").json() == {"waiting": 0, "counters": 2, "token": None}
    first, second, third = [
        client.post(f"{prefix}/join", json={"participant_id": str(uuid4())}).json()
        for _ in range(3)
    ]
    params = {"token_id": first["id"]}
    client.post(f"/api/v1/demo/tokens/{third['id']}/cancel")
    snapshot = client.get(f"{prefix}/snapshot", params=params).json()
    assert snapshot == {"waiting": 2, "counters": 2, "token": first}
    assert first["position"] == 1 and first["estimated_wait_minutes"] == 0
    assert second["position"] == 2 and second["estimated_wait_minutes"] == 0
    assert third["position"] == 3 and third["estimated_wait_minutes"] == 8
    client.post(f"/api/v1/demo/tokens/{first['id']}/cancel")
    snapshot = client.get(f"{prefix}/snapshot", params=params).json()
    assert snapshot["waiting"] == 1
    assert snapshot["token"]["status"] == "cancelled"
    assert snapshot["token"]["position"] is None
    assert client.get(f"{prefix}/snapshot", params={"token_id": str(uuid4())}).json()["token"] is None


def test_requested_postgres_never_falls_back_or_exposes_credentials():
    marker = "example-only"
    authority = f"fake:{marker}"
    supplied = f"postgresql://{authority}@127.0.0.1:1/postgres"
    settings = Settings(environment="test", storage_mode="postgres", database_url=supplied)
    with TestClient(create_app(settings)) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 503
        assert health.json()["database"] == "unavailable"
        for path in ("/api/v1/demo/queue", "/api/v1/demo/simulator/dashboard"):
            response = client.get(path)
            assert response.status_code == 503
            assert "example-only" not in response.text
    assert "example-only" not in repr(settings)
