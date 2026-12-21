import pytest

from app.retrieval.reranker import FakeReranker, passage_text, rerank
from app.retrieval.search import Hit


def make_hit(doc_id, text, score=0.1):
    return Hit(
        chunk_id=f"{doc_id}#000", doc_id=doc_id, text=text, heading="Başlık", page=None,
        department="genel", external_llm_ok=False, language="tr", score=score,
    )


class FixedReranker:
    def __init__(self, scores):
        self.scores = scores

    def score(self, query, passages):
        return self.scores


def test_rerank_sorts_by_new_score_and_replaces_the_score():
    hits = [make_hit("a", "x", 0.9), make_hit("b", "y", 0.5), make_hit("c", "z", 0.1)]
    ranked = rerank(FixedReranker([0.2, 0.8, 0.5]), "soru", hits)
    assert [hit.doc_id for hit in ranked] == ["b", "c", "a"]
    assert [hit.score for hit in ranked] == [0.8, 0.5, 0.2]


def test_rerank_does_not_mutate_the_input_hits():
    hits = [make_hit("a", "x", 0.9), make_hit("b", "y", 0.5)]
    rerank(FixedReranker([0.1, 0.9]), "soru", hits)
    assert [hit.score for hit in hits] == [0.9, 0.5]


def test_rerank_ties_keep_the_original_fusion_order():
    hits = [make_hit("a", "x"), make_hit("b", "y"), make_hit("c", "z")]
    ranked = rerank(FixedReranker([0.5, 0.5, 0.5]), "soru", hits)
    assert [hit.doc_id for hit in ranked] == ["a", "b", "c"]


def test_rerank_top_n_cuts_the_list():
    hits = [make_hit("a", "x"), make_hit("b", "y"), make_hit("c", "z")]
    ranked = rerank(FixedReranker([0.1, 0.9, 0.5]), "soru", hits, top_n=2)
    assert [hit.doc_id for hit in ranked] == ["b", "c"]


def test_rerank_of_nothing_is_empty():
    assert rerank(FixedReranker([]), "soru", []) == []


def test_rerank_fails_loudly_when_score_count_is_wrong():
    with pytest.raises(ValueError):
        rerank(FixedReranker([0.5]), "soru", [make_hit("a", "x"), make_hit("b", "y")])


def test_passage_text_contains_heading_and_text():
    assert passage_text(make_hit("a", "gövde")) == "Başlık\ngövde"


def test_fake_reranker_prefers_passages_with_the_query_words():
    scores = FakeReranker().score("yıllık izin süresi", ["yıllık izin süresi 20 gün", "ofis saatleri"])
    assert scores[0] > scores[1]