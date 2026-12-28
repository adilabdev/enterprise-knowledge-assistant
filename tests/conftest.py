import os

import psycopg
import pytest

from app.auth.users import ensure_schema
from app.db import connect


@pytest.fixture
def conn():
    try:
        connection = connect()
    except psycopg.OperationalError:
        if os.environ.get("REQUIRE_DB"):
            pytest.fail("REQUIRE_DB ayarlı ama PostgreSQL'e ulaşılamıyor")
        pytest.skip("PostgreSQL çalışmıyor")
    ensure_schema(connection)
    connection.commit()
    yield connection
    connection.rollback()
    connection.close()