import re

import yaml

from synthetic import filler
from synthetic.generate_docs import ROOT


def all_filler_texts():
    texts = []
    for pool in filler.PARAGRAPHS.values():
        texts += pool
    for table in (filler.INTRO, filler.CLOSING):
        for sections in table.values():
            for _heading, templates in sections:
                texts += templates
    return texts


def test_filler_contains_no_digits():
    for text in all_filler_texts():
        assert not re.search(r"\d", text), text


def test_filler_does_not_contain_eval_answer_keywords():
    questions = yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))
    keywords = {
        alternative.lower()
        for q in questions
        for keyword in q.get("answer_keywords", [])
        for alternative in ([keyword] if isinstance(keyword, str) else keyword)
        if not alternative.isdigit()
    }
    for text in all_filler_texts():
        for keyword in keywords:
            assert keyword not in text.lower(), (keyword, text)


def test_filler_is_deterministic():
    a = filler.filler_paragraph("İzin Politikası", "Yıllık İzin", "before")
    b = filler.filler_paragraph("İzin Politikası", "Yıllık İzin", "before")
    assert a == b


def test_filler_varies_between_documents():
    titles = [f"Doküman {chr(65 + n)}" for n in range(12)]
    variants = {filler.filler_paragraph(t, "Giriş", "before") for t in titles}
    assert len(variants) > 1


def test_filler_follows_document_language():
    english = filler.filler_paragraph("Handbook", "Leave", "before", language="en")
    assert english in filler.PARAGRAPHS["en"]
    assert english not in filler.PARAGRAPHS["tr"]