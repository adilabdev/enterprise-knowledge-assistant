from app.ingestion.cleaning import remove_repeated_headers
from app.ingestion.models import ParsedDocument, Section


def make_doc(pages):
    sections = [Section(heading="", text="\n".join(lines), page=n) for n, lines in enumerate(pages, start=1)]
    return ParsedDocument(doc_id="ornek", file_type="pdf", sections=sections)


def header(n):
    return ["BASLIK", "Doküman No", "X-1", "Sayfa No", str(n)]


def test_removes_repeated_header_and_page_number():
    doc = make_doc([header(n) + [f"Gövde {n} bir.", f"Gövde {n} iki."] for n in (1, 2, 3, 4)])
    cleaned = remove_repeated_headers(doc, zone=6)
    for section in cleaned.sections:
        assert section.text == f"Gövde {section.page} bir.\nGövde {section.page} iki."


def test_keeps_repeated_lines_outside_the_header_zone():
    body = ["a", "b", "c", "d", "•", "metin"]
    doc = make_doc([["Üst"] + body for _ in range(4)])
    cleaned = remove_repeated_headers(doc, zone=2)
    assert all("•" in s.text.split("\n") for s in cleaned.sections)


def test_short_documents_are_not_touched():
    doc = make_doc([header(1) + ["bir"], header(2) + ["iki"]])
    assert remove_repeated_headers(doc, zone=6) == doc


def test_keeps_page_numbers_and_ids():
    doc = make_doc([header(n) + ["metin"] for n in (1, 2, 3)])
    cleaned = remove_repeated_headers(doc, zone=6)
    assert cleaned.doc_id == "ornek"
    assert cleaned.file_type == "pdf"
    assert [s.page for s in cleaned.sections] == [1, 2, 3]