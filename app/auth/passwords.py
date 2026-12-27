import bcrypt

MIN_LENGTH = 10
MAX_BYTES = 72


class WeakPassword(ValueError):
    pass


def validate_password(password):
    if len(password) < MIN_LENGTH:
        raise WeakPassword(f"parola en az {MIN_LENGTH} karakter olmalı")
    if len(password.encode("utf-8")) > MAX_BYTES:
        raise WeakPassword(f"parola en fazla {MAX_BYTES} bayt olabilir")


def hash_password(password):
    validate_password(password)
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password, password_hash):
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False