from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.auth.local import LocalIdentity
from app.main import Settings


@pytest.mark.parametrize("overrides", [
    {"environment": "production"},
    {"environment": "staging"},
    {"environment": "test"},
    {"database_url": "postgresql://user@example.invalid/queueless_local"},
    {"database_url": "postgresql://user@127.0.0.1/postgres"},
    {"database_url": "postgresql://user@127.0.0.1/queueless_local?hostaddr=192.0.2.1"},
    {"auth_mode": "jwks"},
])
def test_local_identity_rejects_unsafe_configuration(overrides):
    settings = {
        "storage_mode": "postgres", "database_url": "postgresql://user@127.0.0.1/queueless_local",
        "local_auth_key": "y" * 40,
    }
    with pytest.raises(ValidationError):
        Settings(**(settings | overrides))


def test_local_token_requires_correct_issuer_audience_and_key():
    provider = LocalIdentity("test" * 12)
    subject = uuid4()
    token = provider.session(subject, "local@example.test")["access_token"]
    assert provider.verify(token).id == subject
    assert provider.verify(token).email == "local@example.test"
    claims = jwt.decode(token, options={"verify_signature": False})
    invalid = [
        jwt.encode(claims | {"iss": "another"}, provider.key),
        jwt.encode(claims | {"aud": "another"}, provider.key),
        jwt.encode(claims | {"exp": 1}, provider.key),
        jwt.encode(claims, "wrong" * 10),
    ]
    for raw in invalid:
        with pytest.raises(HTTPException, match="valid access token"):
            provider.verify(raw)


def test_shared_activation_cannot_be_enabled_without_local_identity():
    with pytest.raises(ValidationError, match="requires isolated local authentication"):
        Settings(local_business_code="isolated fixture")
