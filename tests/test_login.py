from app.auth.login import authenticate
from app.auth.users import create_user


def test_correct_credentials_return_the_user(conn):
    create_user(conn, "giris-testi", "güçlü-parola-123", "bt")
    user = authenticate(conn, "Giris-Testi", "güçlü-parola-123")
    assert user["department"] == "bt"


def test_wrong_password_returns_none(conn):
    create_user(conn, "giris-testi", "güçlü-parola-123", "bt")
    assert authenticate(conn, "giris-testi", "yanlış-parola-123") is None


def test_unknown_user_returns_none(conn):
    assert authenticate(conn, "boyle-biri-yok", "güçlü-parola-123") is None


def test_inactive_user_cannot_log_in(conn):
    create_user(conn, "pasif-kullanici", "güçlü-parola-123", "ik")
    conn.execute("UPDATE users SET is_active = FALSE WHERE username = %s", ("pasif-kullanici",))
    assert authenticate(conn, "pasif-kullanici", "güçlü-parola-123") is None