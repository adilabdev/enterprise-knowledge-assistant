import pytest

from app.ingestion.chunking import chunk_corpus, chunk_document, merge_short, pack, split_long
from app.ingestion.metadata import attach_metadata
from app.ingestion.models import ParsedDocument, Section
from app.ingestion.pipeline import load_corpus
from synthetic.generate_docs import FACTS_FILE, generate, load_data

META = {"d": {"doc_id": "d", "department": "ik", "external_llm_ok": False, "language": "tr"}}


def make_doc(sections, file_type="md"):
    doc = ParsedDocument(doc_id="d", file_type=file_type, sections=sections)
    return attach_metadata(doc, META)


def sentences(n):
    return " ".join(f"Cümle numarası {i} burada yer alır." for i in range(n))


def test_short_section_becomes_one_chunk_with_context():
    doc = make_doc([Section("Yıllık İzin", "Kısa metin.", page=None)])
    [chunk] = chunk_document(doc)
    assert (chunk.text, chunk.heading, chunk.chunk_id) == ("Kısa metin.", "Yıllık İzin", "d#000")


def test_chunk_carries_metadata():
    doc = make_doc([Section("Başlık", "Metin.")])
    [chunk] = chunk_document(doc)
    assert (chunk.doc_id, chunk.department, chunk.external_llm_ok, chunk.language) == ("d", "ik", False, "tr")


def test_document_without_metadata_is_refused():
    doc = ParsedDocument(doc_id="x", file_type="md", sections=[Section("B", "Metin.")])
    with pytest.raises(ValueError):
        chunk_document(doc)


def test_markdown_paragraph_is_never_cut_if_it_fits():
    fact = "Bu bir gerçek cümledir. İkinci cümlesi de aynı gerçeğe aittir."
    text = "\n".join([sentences(10), fact, sentences(10)])
    doc = make_doc([Section("B", text)])
    chunks = chunk_document(doc, max_chars=300)
    assert any(fact in c.text for c in chunks)


def test_long_section_is_split_and_nothing_is_lost():
    text = sentences(40)
    doc = make_doc([Section("B", text)], file_type="pdf")
    chunks = chunk_document(doc, max_chars=200)
    assert len(chunks) > 1
    joined = " ".join(c.text for c in chunks)
    for i in range(40):
        assert f"Cümle numarası {i} burada" in joined


def test_pdf_chunks_overlap_by_one_sentence():
    doc = make_doc([Section("", sentences(12), page=3)], file_type="pdf")
    first, second = chunk_document(doc, max_chars=200)[:2]
    last_sentence_of_first = first.text.split(". ")[-1].rstrip(".") + "."
    assert last_sentence_of_first in second.text
    assert first.page == second.page == 3


def test_markdown_chunks_do_not_overlap():
    paragraphs = "\n".join(f"Paragraf {i}. " + sentences(3) for i in range(6))
    doc = make_doc([Section("B", paragraphs)])
    chunks = chunk_document(doc, max_chars=150)
    lines = [line for c in chunks for line in c.text.split("\n")]
    assert len(chunks) > 1
    assert len(lines) == 6 == len(set(lines))


def test_overlap_zero_does_not_repeat_everything():
    assert pack(["a", "b", "c"], max_chars=3, overlap=0, sep=" ") == ["a b", "c"]


def test_chunk_ids_are_unique_across_sections():
    doc = make_doc([Section("A", sentences(30)), Section("B", sentences(30))], file_type="pdf")
    ids = [c.chunk_id for c in chunk_document(doc, max_chars=200)]
    assert len(ids) == len(set(ids))


def test_every_synthetic_fact_survives_chunking_whole(tmp_path):
    out = tmp_path / "documents"
    generate(out_dir=out)
    accepted, rejected, _ = load_corpus(out, out / "manifest.json")
    assert rejected == []
    chunks = chunk_corpus(accepted)
    data = load_data(FACTS_FILE)
    for fact in data["facts"]:
        texts = [c.text for c in chunks if c.doc_id == fact["doc"]]
        assert any(fact["text"] in t for t in texts), fact["id"]
        

def test_title_only_pdf_page_is_merged_into_next_chunk():
    doc = make_doc(
        [Section("", "KAPAK BAŞLIĞI", page=1), Section("", sentences(8), page=2)],
        file_type="pdf",
    )
    chunks = chunk_document(doc, max_chars=800, min_chars=100)
    assert len(chunks) == 1
    assert chunks[0].text.startswith("KAPAK BAŞLIĞI Cümle numarası 0")
    assert chunks[0].page == 2


def test_short_last_chunk_is_merged_into_previous():
    pieces = [("u" * 200, "", 1), ("kısa kuyruk", "", 1)]
    merged = merge_short(pieces, min_chars=100, sep=" ")
    assert len(merged) == 1
    assert merged[0][0].endswith("kısa kuyruk")


def test_markdown_short_sections_are_not_merged():
    doc = make_doc([Section("Amaç", "Kısa."), Section("Kapsam", "Bu da kısa.")])
    assert [c.heading for c in chunk_document(doc)] == ["Amaç", "Kapsam"]


def test_unpunctuated_long_text_is_split_at_word_boundaries():
    text = " ".join(f"kelime{i}" for i in range(400))
    pieces = split_long(text, max_chars=200)
    assert len(pieces) > 1
    assert all(len(p) <= 200 for p in pieces)
    assert " ".join(pieces) == text


def test_no_pdf_chunk_exceeds_max_chars_even_without_punctuation():
    text = " ".join(f"kelime{i}" for i in range(400))
    doc = make_doc([Section("", text, page=1)], file_type="pdf")
    assert all(len(c.text) <= 200 + 100 for c in chunk_document(doc, max_chars=200))


def test_overlap_is_dropped_when_it_would_exceed_max_chars():
    units = ["a" * 150, "b" * 150, "c" * 150]
    chunks = pack(units, max_chars=200, overlap=1, sep=" ")
    assert chunks == units
    assert all(len(c) <= 200 for c in chunks)