import pytest

from app.auth.passwords import WeakPassword, hash_password, verify_password


def test_hash_verifies_and_is_not_the_password():
    hashed = hash_password("parola-şifre-123")
    assert hashed != "parola-şifre-123"
    assert verify_password("parola-şifre-123", hashed)


def test_wrong_password_is_rejected():
    hashed = hash_password("doğru-parola-123")
    assert not verify_password("yanlış-parola-123", hashed)


def test_same_password_gives_different_hashes():
    assert hash_password("aynı-parola-123") != hash_password("aynı-parola-123")


def test_short_password_is_rejected():
    with pytest.raises(WeakPassword):
        hash_password("kisa")


def test_password_over_72_bytes_is_rejected():
    with pytest.raises(WeakPassword):
        hash_password("ğ" * 40)


def test_garbage_hash_does_not_crash():
    assert verify_password("herhangi-bir-parola", "bu bir hash değil") is False