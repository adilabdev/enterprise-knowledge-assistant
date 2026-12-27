import functools

from app.auth.passwords import hash_password, verify_password
from app.auth.users import get_user


@functools.cache
def dummy_hash():
    return hash_password("zamanlama-icin-sahte-parola")


def authenticate(conn, username, password):
    user = get_user(conn, username)
    password_hash = user["password_hash"] if user else dummy_hash()
    password_ok = verify_password(password, password_hash)
    if user is None or not password_ok or not user["is_active"]:
        return None
    return user