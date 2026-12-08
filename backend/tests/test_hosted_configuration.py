import pytest
from fastapi.testclient import TestClient

from app.main import Settings, create_app

HOSTED = {
    "storage_mode": "postgres",
    "database_url": "postgresql://app@db.example.invalid/db",
    "auth_mode": "jwks",
    "supabase_url": "https://auth.example.invalid",
    "frontend_origins": ["https://queue.example.invalid"],
}


@pytest.mark.parametrize("environment", ["staging", "production"])
def test_hosted_auth_cors_and_liveness(environment):
    app = create_app(Settings(environment=environment, **HOSTED))
    with TestClient(app) as client:
        assert client.get("/api/v1/live").json() == {"status": "ok"}
        assert client.get("/docs").status_code == 404
        assert client.get("/api/v1/demo/simulator/dashboard").status_code == 404
        response = client.get("/api/v1/me", headers={"Origin": HOSTED["frontend_origins"][0]})
        assert response.status_code == 401
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["access-control-allow-origin"] == HOSTED["frontend_origins"][0]
        assert response.headers["x-content-type-options"] == "nosniff"
        assert len(response.headers["x-request-id"]) == 32
        assert "access-control-allow-credentials" not in response.headers
        denied = client.options("/api/v1/me", headers={
            "Origin": "https://unrelated.example.invalid", "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        })
        assert denied.status_code == 400
        assert "access-control-allow-origin" not in denied.headers


@pytest.mark.parametrize("override", [
    {"auth_mode": "disabled"}, {"storage_mode": "memory"}, {"database_url": ""},
    {"frontend_origins": ["*"]}, {"frontend_origins": ["https://queue.example.invalid/"]},
    {"frontend_origins": ["http://queue.example.invalid"]}, {"frontend_origins": ["https://localhost"]},
    {"synthetic_model_organization": "42da54ae-f4dd-467f-ad51-be19346b4bda"},
])
def test_hosted_settings_reject_unsafe_configuration(override):
    with pytest.raises(ValueError):
        Settings(environment="production", **{**HOSTED, **override})
