import datetime

import jwt
import pytest

from app.auth.tokens import ALGORITHM, InvalidToken, create_token, read_token

SECRET = "s" * 40


def test_token_roundtrip():
    assert read_token(create_token(42, SECRET), SECRET) == 42


def test_expired_token_is_rejected():
    past = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=2)
    token = create_token(1, SECRET, expires_minutes=60, now=past)
    with pytest.raises(InvalidToken):
        read_token(token, SECRET)


def test_token_signed_with_another_secret_is_rejected():
    token = create_token(1, "a" * 40)
    with pytest.raises(InvalidToken):
        read_token(token, "b" * 40)


def test_tampered_token_is_rejected():
    token = create_token(1, SECRET)
    tampered = token[:-3] + ("AAA" if not token.endswith("AAA") else "BBB")
    with pytest.raises(InvalidToken):
        read_token(tampered, SECRET)


def test_short_secret_is_refused():
    with pytest.raises(RuntimeError):
        create_token(1, "kisa")


def test_unsigned_token_with_alg_none_is_rejected():
    forged = jwt.encode({"sub": "1", "exp": 9999999999}, key=None, algorithm="none")
    with pytest.raises(InvalidToken):
        read_token(forged, SECRET)


def test_token_without_expiry_is_rejected():
    token = jwt.encode({"sub": "1"}, SECRET, algorithm=ALGORITHM)
    with pytest.raises(InvalidToken):
        read_token(token, SECRET)