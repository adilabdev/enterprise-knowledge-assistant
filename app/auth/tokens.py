import datetime

import jwt

ALGORITHM = "HS256"
MIN_SECRET_LENGTH = 32


class InvalidToken(Exception):
    pass


def check_secret(secret):
    if len(secret) < MIN_SECRET_LENGTH:
        raise RuntimeError("JWT_SECRET en az 32 karakter olmalı (.env dosyasına ekle)")


def create_token(user_id, secret, expires_minutes=60, now=None):
    check_secret(secret)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + datetime.timedelta(minutes=expires_minutes),
    }
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_token(token, secret):
    check_secret(secret)
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
    except jwt.InvalidTokenError as error:
        raise InvalidToken(str(error)) from error
    try:
        return int(claims["sub"])
    except ValueError as error:
        raise InvalidToken("sub geçersiz") from error