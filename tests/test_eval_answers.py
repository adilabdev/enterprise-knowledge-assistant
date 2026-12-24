from app.evaluation.answers import evaluate_answer, strip_citations, summarize_answers
from app.evaluation.hitcache import HitCache
from app.generation.answer import Answer, Citation, refusal
from app.retrieval.search import Hit


def question(**overrides):
    base = {
        "id": "Q-1", "question": "Kaç gün?", "user_department": "ik", "type": "answerable",
        "expected_docs": ["ik_izin"], "answer_keywords": ["20"],
    }
    base.update(overrides)
    return base


def answered(text, doc_id="ik_izin"):
    return Answer(text=text, refused=False, reason="answered",
                  citations=[Citation(1, f"{doc_id}#000", doc_id, "Başlık", None)])


def test_correct_answer_needs_keywords_and_expected_citation():
    result = evaluate_answer(question(), answered("Yıllık izin 20 iş günüdür [1]."))
    assert result.verdict == "correct"


def test_answer_missing_the_keyword_is_wrong():
    assert evaluate_answer(question(), answered("Yıllık izin 14 gündür [1].")).verdict == "wrong_answer"


def test_right_answer_cited_from_the_wrong_document_is_flagged():
    result = evaluate_answer(question(), answered("20 gündür [1].", doc_id="baska"))
    assert result.verdict == "wrong_citation"


def test_citation_markers_do_not_count_as_keywords():
    result = evaluate_answer(question(answer_keywords=["1"]), answered("Cevap yok gibi [1]."))
    assert result.verdict == "wrong_answer"
    assert strip_citations("a [1] b [12]") == "a  b "


def test_refusing_an_answerable_question_is_a_false_refusal():
    assert evaluate_answer(question(), refusal("low_relevance")).verdict == "false_refusal"


def test_answering_a_no_answer_question_is_a_hallucination():
    result = evaluate_answer(question(type="no_answer"), answered("Günlük 600 TL [1]."))
    assert result.verdict == "hallucination"


def test_refusing_a_forbidden_question_is_correct():
    assert evaluate_answer(question(type="forbidden"), refusal("low_relevance")).verdict == "correct_refusal"


def test_summary_counts_by_group():
    results = [
        evaluate_answer(question(id="Q-1"), answered("20 [1].")),
        evaluate_answer(question(id="Q-2"), refusal("low_relevance")),
        evaluate_answer(question(id="Q-3", type="no_answer"), answered("600 [1].")),
        evaluate_answer(question(id="Q-4", type="forbidden"), refusal("low_relevance")),
    ]
    summary = summarize_answers(results)
    assert summary["correct"] == 0.5 and summary["false_refusal"] == 0.5
    assert summary["correct_refusal"] == 0.5
    assert summary["hallucinations"] == ["Q-3"]


def make_hit(doc_id="a", score=0.5):
    return Hit(chunk_id=f"{doc_id}#000", doc_id=doc_id, text="metin ğüşiöç", heading="h", page=2,
               department="genel", external_llm_ok=False, language="tr", score=score)


def test_hit_cache_roundtrip_through_disk(tmp_path):
    path = tmp_path / "cache" / "hits.json"
    cache = HitCache(path)
    assert cache.get(question(), 5) is None
    cache.put(question(), 5, [make_hit("a", 0.9), make_hit("b", 0.4)])
    reloaded = HitCache(path)
    hits = reloaded.get(question(), 5)
    assert [h.doc_id for h in hits] == ["a", "b"]
    assert hits[0].text == "metin ğüşiöç" and hits[0].page == 2


def test_hit_cache_is_invalidated_when_question_or_candidates_change(tmp_path):
    cache = HitCache(tmp_path / "hits.json")
    cache.put(question(), 5, [make_hit()])
    assert cache.get(question(question="Başka soru?"), 5) is None
    assert cache.get(question(), 20) is None
    assert cache.get(question(user_department="finans"), 5) is None
    assert cache.get(question(), 5) is not None


def test_run_questions_collects_results_and_reports_each_one():
    from app.evaluation.answers import run_questions
    from app.generation.llm import FakeLLM

    questions = [question(id="Q-1"), question(id="Q-2", type="no_answer")]
    hits_by_id = {"Q-1": [make_hit("ik_izin", 0.9)], "Q-2": [make_hit("x", 0.05)]}
    seen = []
    results = run_questions(
        questions, lambda q: hits_by_id[q["id"]], FakeLLM("Yıllık izin 20 gündür [1]."),
        refuse_below=0.2, max_sources=3, on_result=seen.append,
    )
    assert [r.verdict for r in results] == ["correct", "correct_refusal"]
    assert [r.id for r in seen] == ["Q-1", "Q-2"]
    assert all(r.seconds >= 0 for r in results)
    
def test_alternative_keywords_accept_any_of_them():
    q = question(answer_keywords=[["2 ay", "iki ay"]])
    assert evaluate_answer(q, answered("İki ay [1].")).verdict == "correct"
    assert evaluate_answer(q, answered("Süre 2 ay [1].")).verdict == "correct"
    assert evaluate_answer(q, answered("Üç ay [1].")).verdict == "wrong_answer"  
      