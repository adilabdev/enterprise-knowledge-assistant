import pytest

from app import service as service_module
from app.generation.llm import FakeLLM
from app.retrieval.reranker import FakeReranker
from app.retrieval.search import Hit
from app.service import AssistantService


def make_hit(doc_id, text, score=0.5):
    return Hit(
        chunk_id=f"{doc_id}#000", doc_id=doc_id, text=text, heading="Yıllık İzin", page=None,
        department="genel", external_llm_ok=False, language="tr", score=score,
    )


@pytest.fixture
def make_service(monkeypatch):
    calls = []

    def fake_search(client, collection, embedder, query, department, limit=10, **kwargs):
        calls.append((query, department, limit))
        return [make_hit("ik_izin", "yıllık izin süresi 20 iş günüdür")]

    monkeypatch.setattr(service_module, "search", fake_search)

    def build(reply="Yıllık izin 20 iş günüdür [1]."):
        llm = FakeLLM(reply)
        return AssistantService(None, "documents", None, FakeReranker(), llm), llm, calls

    return build


def test_ask_runs_search_rerank_and_answer(make_service):
    service, llm, calls = make_service()
    answer = service.ask("yıllık izin süresi nedir", "ik")
    assert not answer.refused
    assert [c.doc_id for c in answer.citations] == ["ik_izin"]
    assert calls == [("yıllık izin süresi nedir", "ik", 5)]
    assert len(llm.calls) == 1


def test_ask_refuses_when_reranker_score_is_low(make_service):
    service, llm, _ = make_service()
    answer = service.ask("tamamen alakasız bambaşka konu xyz", "ik")
    assert answer.refused and answer.reason == "low_relevance"
    assert llm.calls == []