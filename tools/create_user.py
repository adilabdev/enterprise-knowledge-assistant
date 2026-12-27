import argparse
import getpass
import sys

import psycopg

from app.auth.users import create_user, ensure_schema
from app.db import connect


def main(username, department):
    password = getpass.getpass("Parola: ")
    if getpass.getpass("Parola (tekrar): ") != password:
        sys.exit("parolalar aynı değil")
    try:
        with connect() as conn:
            ensure_schema(conn)
            user_id = create_user(conn, username, password, department)
    except ValueError as error:
        sys.exit(str(error))
    except psycopg.OperationalError:
        sys.exit("PostgreSQL'e ulaşılamıyor. Dene: docker compose up -d postgres")
    print(f"kullanıcı oluşturuldu: id={user_id}, kullanıcı={username}, departman={department}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("department", help="genel, ik, bt veya finans")
    arguments = parser.parse_args()
    main(arguments.username, arguments.department)