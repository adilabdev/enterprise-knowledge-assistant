import pytest
from fastapi.testclient import TestClient

from app.generation.answer import Answer, Citation
from app.generation.llm import LLMUnavailable
from app.main import app

client = TestClient(app)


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


@pytest.fixture
def use_service():
    def install(service):
        app.state.service = service
        return service

    yield install
    app.state.service = None


def test_ask_returns_answer_with_citations(use_service):
    answer = Answer("Yıllık izin 20 iş günüdür [1].", False, "answered",
                    [Citation(1, "ik#000", "ik_izin", "Yıllık İzin", None)], 0.98)
    service = use_service(StubService(answer))
    response = client.post("/ask", json={"question": "izin kaç gün?", "department": "ik"})
    assert response.status_code == 200
    body = response.json()
    assert body["citations"] == [{"number": 1, "doc_id": "ik_izin", "heading": "Yıllık İzin", "page": None}]
    assert "chunk_id" not in body["citations"][0]
    assert service.calls == [("izin kaç gün?", "ik")]


def test_unknown_department_is_400(use_service):
    use_service(StubService(error=ValueError("bilinmeyen departman: 'x'")))
    response = client.post("/ask", json={"question": "soru", "department": "x"})
    assert response.status_code == 400


def test_llm_down_is_503(use_service):
    use_service(StubService(error=LLMUnavailable("Ollama kapalı")))
    response = client.post("/ask", json={"question": "soru", "department": "ik"})
    assert response.status_code == 503


def test_service_not_loaded_is_503(use_service):
    use_service(None)
    response = client.post("/ask", json={"question": "soru", "department": "ik"})
    assert response.status_code == 503


def test_empty_question_is_422(use_service):
    use_service(StubService())
    response = client.post("/ask", json={"question": "", "department": "ik"})
    assert response.status_code == 422