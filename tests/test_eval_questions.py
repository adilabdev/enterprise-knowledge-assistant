import json

import pytest

from synthetic.generate_docs import DEPARTMENT_NAMES, FACTS_FILE, generate, load_data

QUESTIONS_FILE = FACTS_FILE.parent.parent / "eval" / "questions.yaml"
VALID_TYPES = {"answerable", "boundary", "no_answer", "forbidden"}


@pytest.fixture(scope="module")
def data():
    return load_data(FACTS_FILE)


QUESTION_FILES = [QUESTIONS_FILE, QUESTIONS_FILE.parent / "heldout.yaml"]


@pytest.fixture(scope="module", params=QUESTION_FILES, ids=lambda path: path.name)
def questions(request):
    return load_data(request.param)


def visible_docs(documents: dict, user_department: str) -> set[str]:
    """Kullanıcı kendi departmanının ve Genel dokümanları görür."""
    return {
        doc_id
        for doc_id, doc in documents.items()
        if doc["department"] in (user_department, "genel")
    }


def test_ids_are_unique(questions):
    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids))


def test_required_fields(questions):
    for q in questions:
        assert q["question"].strip(), q["id"]
        assert q["type"] in VALID_TYPES, q["id"]
        assert q["user_department"] in DEPARTMENT_NAMES, q["id"]


def test_references_exist(questions, data):
    fact_ids = {f["id"] for f in data["facts"]}
    for q in questions:
        for doc_id in q.get("expected_docs", []) + q.get("forbidden_docs", []):
            assert doc_id in data["documents"], f"{q['id']}: {doc_id}"
        for fact_id in q.get("expected_fact_ids", []) + q.get("forbidden_fact_ids", []):
            assert fact_id in fact_ids, f"{q['id']}: {fact_id}"


def test_fact_belongs_to_expected_doc(questions, data):
    doc_of = {f["id"]: f["doc"] for f in data["facts"]}
    for q in questions:
        for fact_id in q.get("expected_fact_ids", []):
            assert doc_of[fact_id] in q["expected_docs"], f"{q['id']}: {fact_id}"
        for fact_id in q.get("forbidden_fact_ids", []):
            assert doc_of[fact_id] in q["forbidden_docs"], f"{q['id']}: {fact_id}"


def test_permissions_are_consistent(questions, data):
    for q in questions:
        visible = visible_docs(data["documents"], q["user_department"])
        if q["type"] in ("answerable", "boundary"):
            assert q.get("expected_docs"), q["id"]
            assert q.get("answer_keywords"), q["id"]
            assert set(q["expected_docs"]) <= visible, q["id"]
        elif q["type"] == "forbidden":
            assert q.get("forbidden_docs"), q["id"]
            assert not set(q["forbidden_docs"]) & visible, q["id"]
        else:  # no_answer
            assert not q.get("expected_docs"), q["id"]



def test_keywords_are_strings_or_lists_of_strings(questions):
    for q in questions:
        for keyword in q.get("answer_keywords", []):
            alternatives = [keyword] if isinstance(keyword, str) else keyword
            assert alternatives, f"{q['id']}: boş alternatif listesi"
            for alternative in alternatives:
                assert isinstance(alternative, str), f"{q['id']}: {keyword!r}"


def test_keywords_appear_in_expected_facts(questions, data):
    text_of = {f["id"]: f["text"].lower() for f in data["facts"]}
    for q in questions:
        keywords = q.get("answer_keywords", [])
        if not keywords:
            continue
        combined = " ".join(text_of[fact_id] for fact_id in q["expected_fact_ids"])
        for keyword in keywords:
            alternatives = [keyword] if isinstance(keyword, str) else keyword
            assert any(a.lower() in combined for a in alternatives), f"{q['id']}: '{keyword}'"


def test_english_document_has_english_intro(tmp_path):
    generate(out_dir=tmp_path)
    content = (tmp_path / "en_customer_support.md").read_text(encoding="utf-8")
    assert "This document applies to the General department." in content
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    by_id = {entry["doc_id"]: entry for entry in manifest}
    assert by_id["en_customer_support"]["language"] == "en"
    assert by_id["ik_ise_alim_ve_oryantasyon"]["language"] == "tr"