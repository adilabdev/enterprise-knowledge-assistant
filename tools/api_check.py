import argparse
import getpass
import sys

import httpx

BASE_URL = "http://127.0.0.1:8000"


def main(username, question, forged_department):
    password = getpass.getpass("Parola: ")
    login = httpx.post(f"{BASE_URL}/auth/login", json={"username": username, "password": password}, timeout=30)
    if login.status_code != 200:
        sys.exit(f"giriş başarısız: {login.status_code} {login.text}")
    session = login.json()
    print(f"giriş başarılı: kullanıcı={session['username']}, departman={session['department']}")

    body = {"question": question}
    if forged_department:
        body["department"] = forged_department
        print(f"(isteğe sahte departman eklendi: {forged_department})")
    response = httpx.post(
        f"{BASE_URL}/ask",
        json=body,
        headers={"Authorization": f"Bearer {session['access_token']}"},
        timeout=180,
    )
    print(response.status_code)
    print(response.text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("question")
    parser.add_argument("--forge-department", default=None)
    arguments = parser.parse_args()
    main(arguments.username, arguments.question, arguments.forge_department)