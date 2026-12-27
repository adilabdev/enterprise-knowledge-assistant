import re

import psycopg

from app.auth.passwords import hash_password
from app.ingestion.metadata import DEPARTMENTS

USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,32}")


class UserExists(ValueError):
    pass


def schema_sql():
    allowed = ", ".join(f"'{department}'" for department in sorted(DEPARTMENTS))
    return f"""
    CREATE TABLE IF NOT EXISTS users (
        id BIGSERIAL PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        department TEXT NOT NULL CHECK (department IN ({allowed})),
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """


def normalize_username(username):
    username = username.strip().lower()
    if not USERNAME_PATTERN.fullmatch(username):
        raise ValueError("kullanıcı adı 3-32 karakter olmalı: harf, rakam, nokta, tire, alt çizgi")
    return username


def ensure_schema(conn):
    conn.execute(schema_sql())


def create_user(conn, username, password, department):
    username = normalize_username(username)
    if department not in DEPARTMENTS:
        raise ValueError(f"bilinmeyen departman: '{department}'")
    password_hash = hash_password(password)
    try:
        row = conn.execute(
            "INSERT INTO users (username, password_hash, department) VALUES (%s, %s, %s) RETURNING id",
            (username, password_hash, department),
        ).fetchone()
    except psycopg.errors.UniqueViolation as error:
        raise UserExists(f"bu kullanıcı adı zaten var: '{username}'") from error
    return row[0]


USER_COLUMNS = "id, username, password_hash, department, is_active"


def _to_user(row):
    if row is None:
        return None
    return {"id": row[0], "username": row[1], "password_hash": row[2], "department": row[3], "is_active": row[4]}


def get_user(conn, username):
    row = conn.execute(
        f"SELECT {USER_COLUMNS} FROM users WHERE username = %s", (username.strip().lower(),)
    ).fetchone()
    return _to_user(row)


def get_user_by_id(conn, user_id):
    row = conn.execute(f"SELECT {USER_COLUMNS} FROM users WHERE id = %s", (user_id,)).fetchone()
    return _to_user(row)