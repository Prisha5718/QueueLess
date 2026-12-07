import os
import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from psycopg import sql

from app.main import Settings, create_app
from app.persistence import migrations
from app.persistence.database import Database


@pytest.fixture
def database():
    dsn = os.getenv("QLS_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set QLS_TEST_DATABASE_URL to run real PostgreSQL tests.")
    database = Database(dsn, f"queueless_test_{uuid4().hex}", os.getenv("QLS_DATABASE_ROOT_CERT", ""))
    with database.transaction() as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(database.schema)))
    try:
        yield database
    finally:
        with database.transaction() as conn:
            conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(database.schema)))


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
            "iat": now, "exp": metadata.pop("exp", now + 120), "role": "authenticated", "user_metadata": metadata,
        }, key, algorithm="ES256", headers={"kid": "local"})
        return {"Authorization": f"Bearer {token}"}

    app = create_app(Settings(
        environment="test", storage_mode="postgres", database_url=database.dsn,
        database_root_cert=database.root_cert, auth_mode="jwks", supabase_url=ORIGIN,
    ), database_schema=database.schema)
    return app, headers
