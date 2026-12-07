import os
from uuid import uuid4

import pytest
from psycopg import sql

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
