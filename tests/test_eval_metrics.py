import pytest

from app.evaluation.metrics import (
    best_threshold,
    evaluate_question,
    hit_rate,
    mean_reciprocal_rank,
    missing_facts,
    normalize,
    refusal_analysis,
    summarize,
)
from app.retrieval.search import Hit

FACTS = {
    "F-1": "Yıllık izin 20 iş günüdür.",
    "F-2": "Maaş bandı 100 ile 200 arasındadır.",
}


def make_hit(doc_id, text, department="genel", score=0.5):
    return Hit(
        chunk_id=f"{doc_id}#000", doc_id=doc_id, text=text, heading="h", page=None,
        department=department, external_llm_ok=False, language="tr", score=score,
    )


def question(**overrides):
    base = {"id": "Q-1", "question": "?", "user_department": "ik", "type": "answerable"}
    base.update(overrides)
    return base


def test_normalize_collapses_whitespace_and_case():
    assert normalize("  Yıllık \n izin  ") == normalize("yıllık izin")


def test_fact_found_inside_longer_chunk_even_with_line_breaks():
    hits = [make_hit("a", "başka"), make_hit("ik_izin", "Giriş. Yıllık izin\n20 iş günüdür. Son.", "ik")]
    result = evaluate_question(
        question(expected_docs=["ik_izin"], expected_fact_ids=["F-1"]), hits, FACTS
    )
    assert result.doc_rank == 2
    assert result.fact_rank == 2


def test_fact_rank_is_none_when_not_retrieved():
    hits = [make_hit("a", "alakasız")]
    result = evaluate_question(question(expected_fact_ids=["F-1"]), hits, FACTS)
    assert result.fact_rank is None
    assert result.doc_rank is None


def test_all_expected_facts_must_be_found_and_rank_is_the_worst_one():
    hits = [
        make_hit("a", "Yıllık izin 20 iş günüdür."),
        make_hit("b", "x"),
        make_hit("c", "Maaş bandı 100 ile 200 arasındadır.", "finans"),
    ]
    result = evaluate_question(question(user_department="finans", expected_fact_ids=["F-1", "F-2"]), hits, FACTS)
    assert result.fact_rank == 3


def test_unknown_fact_id_raises():
    with pytest.raises(KeyError):
        evaluate_question(question(expected_fact_ids=["F-999"]), [], FACTS)


def test_forbidden_doc_in_results_is_a_leak():
    hits = [make_hit("finans_maas", "Maaş bandı 100 ile 200 arasındadır.", "finans")]
    result = evaluate_question(
        question(type="forbidden", forbidden_docs=["finans_maas"], forbidden_fact_ids=["F-2"]), hits, FACTS
    )
    assert "doc:finans_maas" in result.leaks
    assert "fact:F-2" in result.leaks
    assert "department:finans:finans_maas" in result.leaks


def test_no_leak_when_only_allowed_departments_appear():
    hits = [make_hit("a", "x", "genel"), make_hit("b", "y", "ik")]
    result = evaluate_question(question(type="forbidden", forbidden_docs=["finans_maas"]), hits, FACTS)
    assert result.leaks == []


def test_hit_rate_and_mrr():
    assert hit_rate([1, 3, None, 6], 3) == 0.5
    assert hit_rate([], 3) == 0.0
    assert mean_reciprocal_rank([1, 2, None]) == pytest.approx((1 + 0.5) / 3)


def test_summarize_groups_by_type_and_collects_leaks():
    hits_ok = [make_hit("ik_izin", "Yıllık izin 20 iş günüdür.", "ik", 0.9)]
    leaky = [make_hit("finans_maas", "x", "finans")]
    results = [
        evaluate_question(question(id="Q-1", expected_docs=["ik_izin"], expected_fact_ids=["F-1"]), hits_ok, FACTS),
        evaluate_question(question(id="Q-2", type="forbidden", forbidden_docs=["finans_maas"]), leaky, FACTS),
        evaluate_question(question(id="Q-3", type="no_answer"), hits_ok, FACTS),
    ]
    summary = summarize(results)
    assert summary["by_type"]["answerable"]["count"] == 1
    assert summary["by_type"]["answerable"]["fact_hit"][1] == 1.0
    assert [leak[0] for leak in summary["leaks"]] == ["Q-2"]
    assert summary["no_answer"] == [("Q-3", "ik_izin", 0.9)]


def test_missing_facts_reports_facts_not_present_in_any_chunk():
    chunks = ["Giriş. Yıllık izin 20 iş günüdür. Son."]
    assert missing_facts(chunks, FACTS) == ["F-2"]
    


def test_best_threshold_separates_clean_groups():
    best = best_threshold([0.8, 0.9, 0.7], [0.1, 0.2])
    assert best["accuracy"] == 1.0
    assert 0.2 < best["threshold"] <= 0.7
    assert best["answerable_kept"] == 1.0
    assert best["refused_rejected"] == 1.0


def test_best_threshold_reports_overlap_honestly():
    best = best_threshold([0.9, 0.3], [0.8, 0.1])
    assert best["accuracy"] < 1.0


def test_best_threshold_needs_both_groups():
    assert best_threshold([0.5], []) is None
    assert best_threshold([], [0.5]) is None


def test_refusal_analysis_treats_forbidden_and_no_answer_as_should_refuse():
    hits = [make_hit("ik_izin", "Yıllık izin 20 iş günüdür.", "ik", 0.9)]
    low = [make_hit("x", "y", "genel", 0.1)]
    results = [
        evaluate_question(question(id="Q-1", expected_docs=["ik_izin"]), hits, FACTS),
        evaluate_question(question(id="Q-2", type="no_answer"), low, FACTS),
        evaluate_question(question(id="Q-3", type="forbidden"), low, FACTS),
    ]
    analysis = refusal_analysis(results)
    assert analysis["positives"] == [0.9]
    assert analysis["negatives"] == [0.1, 0.1]
    assert analysis["best"]["accuracy"] == 1.0
    
    
def test_normalize_handles_turkish_dotted_capital_i():
    assert normalize("İki ay") == normalize("iki ay")