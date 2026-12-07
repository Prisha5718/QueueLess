import time
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient

from app.auth.identity import SupabaseVerifier
from app.main import Settings, create_app

ORIGIN = "https://auth.example.invalid"


@pytest.fixture
def signing(monkeypatch):
    private = ec.generate_private_key(ec.SECP256R1())
    key = jwt.algorithms.ECAlgorithm.to_jwk(private.public_key(), as_dict=True)
    key.update(kid="fixture", alg="ES256")

    def fetch(client):
        data = {"keys": [key]}
        client.jwk_set_cache.put(data)
        return data

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fetch)
    return private


def claims(**overrides):
    now = int(time.time())
    return {
        "sub": str(uuid4()), "iss": ORIGIN + "/auth/v1", "aud": "authenticated",
        "iat": now, "exp": now + 120, "role": "authenticated", **overrides,
    }


def encoded(private, **overrides):
    return jwt.encode(claims(**overrides), private, algorithm="ES256", headers={"kid": "fixture"})


def test_protected_auth_rejects_missing_malformed_and_bad_claims(signing):
    with TestClient(create_app(Settings(environment="test", auth_mode="jwks", supabase_url=ORIGIN))) as client:
        invalid = [
            "", "invalid", encoded(signing, exp=1), encoded(signing, iss="https://other.example.invalid/auth/v1"),
            encoded(signing, aud="anon"), encoded(signing, sub="not-a-user"),
            encoded(signing, role="service_role"), encoded(signing, is_anonymous=True),
            encoded(ec.generate_private_key(ec.SECP256R1())),
            jwt.encode(claims(), key=None, algorithm="none"),
            jwt.encode(claims(), "test-fixture-only" * 3, algorithm="HS256"),
        ]
        for token in invalid:
            response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"} if token else {})
            assert response.status_code == 401
            assert response.headers["WWW-Authenticate"] == "Bearer"
        response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {encoded(signing)}"})
        assert response.status_code == 503
        assert "PostgreSQL" in response.json()["detail"]
        assert client.get("/api/v1/demo/queue").status_code == 200


def test_jwks_refreshes_for_new_key_and_supports_rsa(monkeypatch):
    first = ec.generate_private_key(ec.SECP256R1())
    second = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    first_jwk = jwt.algorithms.ECAlgorithm.to_jwk(first.public_key(), as_dict=True)
    second_jwk = jwt.algorithms.RSAAlgorithm.to_jwk(second.public_key(), as_dict=True)
    first_jwk.update(kid="one", alg="ES256")
    second_jwk.update(kid="two", alg="RS256")
    keys = [first_jwk]
    requests = []

    def fetch(client):
        requests.append(True)
        data = {"keys": list(keys)}
        client.jwk_set_cache.put(data)
        return data

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fetch)
    verifier = SupabaseVerifier(ORIGIN, "jwks")
    payload = claims()
    for index, (key, algorithm, kid) in enumerate(((first, "ES256", "one"), (second, "RS256", "two")), 1):
        raw = jwt.encode(payload, key, algorithm=algorithm, headers={"kid": kid})
        assert str(verifier.verify(raw).id) == payload["sub"]
        assert len(requests) == index
        keys.append(second_jwk)


def test_legacy_requires_provider_verification(monkeypatch):
    payload = claims()
    token = jwt.encode(payload, "test-fixture-only" * 3, algorithm="HS256")
    verifier = SupabaseVerifier(ORIGIN, "legacy", "sb_publishable_fixture")
    attempted = []

    def valid(url, *, headers, timeout, follow_redirects):
        assert url == ORIGIN + "/auth/v1/user"
        assert headers["Authorization"] == f"Bearer {token}"
        assert not follow_redirects
        attempted.append(url)
        return httpx.Response(200, json={"id": payload["sub"], "email_confirmed_at": "2026-01-01T00:00:00Z"})

    monkeypatch.setattr(httpx, "get", valid)
    assert str(verifier.verify(token).id) == payload["sub"]
    assert len(attempted) == 1
    monkeypatch.setattr(httpx, "get", lambda *_args, **_kwargs: httpx.Response(401))
    with TestClient(create_app(Settings(
        environment="test", auth_mode="legacy", auth_publishable_key="sb_publishable_fixture", supabase_url=ORIGIN,
    ))) as client:
        assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
