import pytest

from app.api.health import check_postgres
from app.auth.passwords import WeakPassword, verify_password
from app.auth.users import UserExists, create_user, ensure_schema, get_user, normalize_username
from app.db import connect

requires_db = pytest.mark.skipif(not check_postgres(), reason="PostgreSQL çalışmıyor")


def test_username_is_normalized():
    assert normalize_username("  Ali.Veli ") == "ali.veli"


@pytest.mark.parametrize("bad", ["ab", "a b c", "ali;drop", "x" * 40])
def test_bad_usernames_are_rejected(bad):
    with pytest.raises(ValueError):
        normalize_username(bad)


@pytest.fixture
def conn():
    connection = connect()
    ensure_schema(connection)
    connection.commit()
    yield connection
    connection.rollback()
    connection.close()


@requires_db
def test_create_and_get_user(conn):
    user_id = create_user(conn, "Ali.Veli", "güçlü-parola-123", "ik")
    user = get_user(conn, "ali.veli")
    assert user["id"] == user_id
    assert user["department"] == "ik"
    assert user["is_active"] is True
    assert user["password_hash"] != "güçlü-parola-123"
    assert verify_password("güçlü-parola-123", user["password_hash"])


@requires_db
def test_duplicate_username_is_rejected_case_insensitively(conn):
    create_user(conn, "ayse", "güçlü-parola-123", "bt")
    with pytest.raises(UserExists):
        create_user(conn, "AYSE", "başka-parola-123", "finans")


@requires_db
def test_unknown_user_returns_none(conn):
    assert get_user(conn, "yok-boyle-biri") is None


@requires_db
def test_weak_password_and_bad_department_are_rejected_before_writing(conn):
    with pytest.raises(WeakPassword):
        create_user(conn, "zayif", "kisa", "ik")
    with pytest.raises(ValueError):
        create_user(conn, "yanlis", "güçlü-parola-123", "yonetim")
    assert get_user(conn, "zayif") is None