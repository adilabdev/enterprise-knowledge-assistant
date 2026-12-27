import pytest
from fastapi.testclient import TestClient

from app.api import auth as auth_module
from app.auth.tokens import create_token, read_token
from app.config import settings
from app.generation.answer import Answer, Citation
from app.generation.llm import LLMUnavailable
from app.main import app
from app.auth.throttle import LoginThrottle

SECRET = "t" * 40
USER = {"id": 7, "username": "ali", "password_hash": "x", "department": "ik", "is_active": True}

client = TestClient(app)


class FakeConnection:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class StubService:
    def __init__(self, answer=None, error=None):
        self.answer = answer
        self.error = error
        self.calls = []

    def ask(self, question, department):
        self.calls.append((question, department))
        if self.error:
            raise self.error
        return self.answer


@pytest.fixture(autouse=True)
def configure(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", SECRET)
    monkeypatch.setattr(auth_module, "throttle", LoginThrottle())
    monkeypatch.setattr(auth_module, "connect", lambda: FakeConnection())
    monkeypatch.setattr(auth_module, "get_user_by_id", lambda conn, user_id: USER if user_id == 7 else None)
    yield
    app.state.service = None


@pytest.fixture
def use_service():
    def install(service):
        app.state.service = service
        return service

    return install


def auth_headers(user_id=7):
    return {"Authorization": f"Bearer {create_token(user_id, SECRET)}"}


def ask(body, headers=None):
    return client.post("/ask", json=body, headers=headers if headers is not None else auth_headers())


def test_ask_returns_answer_with_citations(use_service):
    answer = Answer("Yıllık izin 20 iş günüdür [1].", False, "answered",
                    [Citation(1, "ik#000", "ik_izin", "Yıllık İzin", None)], 0.98)
    service = use_service(StubService(answer))
    response = ask({"question": "izin kaç gün?"})
    assert response.status_code == 200
    body = response.json()
    assert body["citations"] == [{"number": 1, "doc_id": "ik_izin", "heading": "Yıllık İzin", "page": None}]
    assert "chunk_id" not in body["citations"][0]
    assert service.calls == [("izin kaç gün?", "ik")]


def test_client_cannot_choose_its_department(use_service):
    service = use_service(StubService(Answer("Cevap [1].", False, "answered", [], 0.9)))
    response = ask({"question": "maaş bandı nedir?", "department": "finans"})
    assert response.status_code == 200
    assert service.calls == [("maaş bandı nedir?", "ik")]


def test_ask_without_token_is_401(use_service):
    service = use_service(StubService())
    response = ask({"question": "soru"}, headers={})
    assert response.status_code == 401
    assert service.calls == []


def test_ask_with_garbage_token_is_401(use_service):
    service = use_service(StubService())
    response = ask({"question": "soru"}, headers={"Authorization": "Bearer bozuk.token.degeri"})
    assert response.status_code == 401
    assert service.calls == []


def test_token_of_unknown_user_is_401(use_service):
    use_service(StubService())
    assert ask({"question": "soru"}, headers=auth_headers(user_id=99)).status_code == 401


def test_token_of_inactive_user_is_401(use_service, monkeypatch):
    use_service(StubService())
    monkeypatch.setattr(auth_module, "get_user_by_id", lambda conn, user_id: {**USER, "is_active": False})
    assert ask({"question": "soru"}).status_code == 401


def test_value_error_from_service_is_400(use_service):
    use_service(StubService(error=ValueError("bilinmeyen departman: 'x'")))
    assert ask({"question": "soru"}).status_code == 400


def test_llm_down_is_503(use_service):
    use_service(StubService(error=LLMUnavailable("Ollama kapalı")))
    assert ask({"question": "soru"}).status_code == 503


def test_service_not_loaded_is_503(use_service):
    use_service(None)
    assert ask({"question": "soru"}).status_code == 503


def test_empty_question_is_422(use_service):
    use_service(StubService())
    assert ask({"question": ""}).status_code == 422


def test_login_returns_a_token_for_the_user(monkeypatch):
    monkeypatch.setattr(auth_module, "authenticate", lambda conn, username, password: USER)
    response = client.post("/auth/login", json={"username": "ali", "password": "güçlü-parola-123"})
    assert response.status_code == 200
    body = response.json()
    assert body["department"] == "ik" and body["token_type"] == "bearer"
    assert read_token(body["access_token"], SECRET) == 7


def test_login_with_wrong_credentials_is_401(monkeypatch):
    monkeypatch.setattr(auth_module, "authenticate", lambda conn, username, password: None)
    response = client.post("/auth/login", json={"username": "ali", "password": "yanlış"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Kullanıcı adı veya parola hatalı"
    
def test_login_is_blocked_after_repeated_failures(monkeypatch):
    attempts = []

    def failing_authenticate(conn, username, password):
        attempts.append(username)
        return None

    monkeypatch.setattr(auth_module, "authenticate", failing_authenticate)
    body = {"username": "ali", "password": "yanlış"}
    for _ in range(5):
        assert client.post("/auth/login", json=body).status_code == 401
    response = client.post("/auth/login", json=body)
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert len(attempts) == 5


def test_successful_login_resets_the_failure_counter(monkeypatch):
    results = [None, None, None, None, USER, None, None, None, None]

    def scripted_authenticate(conn, username, password):
        return results.pop(0)

    monkeypatch.setattr(auth_module, "authenticate", scripted_authenticate)
    body = {"username": "ali", "password": "x"}
    statuses = [client.post("/auth/login", json=body).status_code for _ in range(9)]
    assert statuses == [401, 401, 401, 401, 200, 401, 401, 401, 401]