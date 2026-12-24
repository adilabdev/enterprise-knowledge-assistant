import json

import httpx
import pytest

from app.generation.answer import answer_question, is_refusal, parse_citations
from app.generation.llm import FakeLLM, LLMUnavailable, OllamaLLM
from app.generation.prompt import REFUSAL, build_messages
from app.retrieval.search import Hit


def make_hit(doc_id, text, score=0.9, heading="Başlık"):
    return Hit(
        chunk_id=f"{doc_id}#000", doc_id=doc_id, text=text, heading=heading, page=None,
        department="genel", external_llm_ok=False, language="tr", score=score,
    )


def test_low_relevance_refuses_without_calling_the_llm():
    llm = FakeLLM()
    answer = answer_question("soru", [make_hit("a", "x", score=0.05)], llm)
    assert answer.refused and answer.reason == "low_relevance"
    assert answer.text == REFUSAL
    assert llm.calls == []


def test_no_hits_refuses_without_calling_the_llm():
    llm = FakeLLM()
    answer = answer_question("soru", [], llm)
    assert answer.refused and answer.reason == "no_results"
    assert llm.calls == []


def test_answer_with_valid_citation_returns_the_cited_source():
    llm = FakeLLM("Yıllık izin 20 iş günüdür [1].")
    answer = answer_question("soru", [make_hit("ik_izin", "Yıllık izin 20 gün.", heading="Yıllık İzin")], llm)
    assert not answer.refused and answer.reason == "answered"
    assert [c.doc_id for c in answer.citations] == ["ik_izin"]
    assert answer.citations[0].heading == "Yıllık İzin"


def test_model_refusal_sentence_is_recognised_even_with_extra_whitespace():
    llm = FakeLLM("  " + REFUSAL.replace(" ", "  ") + "\n")
    answer = answer_question("soru", [make_hit("a", "x")], llm)
    assert answer.refused and answer.reason == "model_refused"


def test_answer_without_any_valid_citation_is_refused():
    llm = FakeLLM("Yıllık izin 20 iş günüdür.")
    answer = answer_question("soru", [make_hit("a", "x")], llm)
    assert answer.refused and answer.reason == "no_valid_citation"


def test_citation_numbers_outside_the_sources_are_dropped():
    sources = [make_hit("a", "x"), make_hit("b", "y")]
    citations = parse_citations("Bilgi [2] ve uydurma [7] ve [0].", sources)
    assert [c.number for c in citations] == [2]
    assert citations[0].doc_id == "b"


def test_only_top_sources_above_the_threshold_go_into_the_prompt():
    hits = [
        make_hit("a", "birinci", 0.9),
        make_hit("b", "ikinci", 0.5),
        make_hit("c", "düşük skorlu", 0.1),
        make_hit("d", "dördüncü", 0.8),
    ]
    llm = FakeLLM("Cevap [1].")
    answer_question("soru", hits, llm, max_sources=3)
    prompt = llm.calls[0][1]["content"]
    assert "birinci" in prompt and "ikinci" in prompt
    assert "düşük skorlu" not in prompt
    assert "dördüncü" not in prompt


def test_build_messages_numbers_the_sources_and_includes_the_question():
    messages = build_messages("Kaç gün?", [make_hit("a", "metin bir"), make_hit("b", "metin iki")])
    assert messages[0]["role"] == "system" and messages[1]["role"] == "user"
    content = messages[1]["content"]
    assert "[1] (a / Başlık)" in content and "[2] (b / Başlık)" in content
    assert content.endswith("SORU: Kaç gün?")


def test_system_prompt_contains_the_refusal_sentence_and_the_near_miss_rule():
    system = build_messages("s", [make_hit("a", "x")])[0]["content"]
    assert REFUSAL in system
    assert "farklı bir durum" in system


def test_is_refusal():
    assert is_refusal(REFUSAL)
    assert not is_refusal("Yıllık izin 20 gündür [1].")


def make_ollama(handler):
    return OllamaLLM(client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_ollama_sends_deterministic_non_streaming_request_and_returns_content():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": " Merhaba [1] \n"}})

    llm = make_ollama(handler)
    assert llm.chat([{"role": "user", "content": "x"}]) == "Merhaba [1]"
    assert seen["url"].endswith("/api/chat")
    assert seen["body"]["stream"] is False
    assert seen["body"]["options"]["temperature"] == 0


def test_ollama_connection_error_becomes_a_clear_error():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMUnavailable) as error:
        make_ollama(handler).chat([{"role": "user", "content": "x"}])
    assert "ollama serve" in str(error.value)


def test_ollama_http_error_becomes_a_clear_error():
    def handler(request):
        return httpx.Response(500, text="model crashed")

    with pytest.raises(LLMUnavailable) as error:
        make_ollama(handler).chat([{"role": "user", "content": "x"}])
    assert "500" in str(error.value)