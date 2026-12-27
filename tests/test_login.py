import pytest

from app.api.health import check_postgres
from app.auth.login import authenticate
from app.auth.users import create_user, ensure_schema
from app.db import connect

requires_db = pytest.mark.skipif(not check_postgres(), reason="PostgreSQL çalışmıyor")


@pytest.fixture
def conn():
    connection = connect()
    ensure_schema(connection)
    connection.commit()
    yield connection
    connection.rollback()
    connection.close()


@requires_db
def test_correct_credentials_return_the_user(conn):
    create_user(conn, "giris-testi", "güçlü-parola-123", "bt")
    user = authenticate(conn, "Giris-Testi", "güçlü-parola-123")
    assert user["department"] == "bt"


@requires_db
def test_wrong_password_returns_none(conn):
    create_user(conn, "giris-testi", "güçlü-parola-123", "bt")
    assert authenticate(conn, "giris-testi", "yanlış-parola-123") is None


@requires_db
def test_unknown_user_returns_none(conn):
    assert authenticate(conn, "boyle-biri-yok", "güçlü-parola-123") is None


@requires_db
def test_inactive_user_cannot_log_in(conn):
    create_user(conn, "pasif-kullanici", "güçlü-parola-123", "ik")
    conn.execute("UPDATE users SET is_active = FALSE WHERE username = %s", ("pasif-kullanici",))
    assert authenticate(conn, "pasif-kullanici", "güçlü-parola-123") is None