from app.ingestion.cleaning import join_broken_lines, reflow_pdf, remove_repeated_headers
from app.ingestion.models import ParsedDocument, Section


def make_doc(pages):
    sections = [Section(heading="", text="\n".join(lines), page=n) for n, lines in enumerate(pages, start=1)]
    return ParsedDocument(doc_id="ornek", file_type="pdf", sections=sections)


def header(n):
    return ["BASLIK", "Doküman No", "X-1", "Sayfa No", str(n)]


def test_removes_repeated_header_and_page_number():
    doc = make_doc([header(n) + [f"Gövde {n} bir.", f"Gövde {n} iki."] for n in (1, 2, 3, 4)])
    cleaned = remove_repeated_headers(doc, zone=6)
    assert cleaned.sections[0].text == doc.sections[0].text
    for section in cleaned.sections[1:]:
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
    doc = make_doc([header(n) + [f"metin {n}"] for n in (1, 2, 3)])
    cleaned = remove_repeated_headers(doc, zone=6)
    assert cleaned.doc_id == "ornek"
    assert cleaned.file_type == "pdf"
    assert [s.page for s in cleaned.sections] == [1, 2, 3]


def test_join_broken_lines_keeps_new_sentences_and_headings():
    text = "Cümle bitti.\nyeni satır\nBAŞLIK\nDevam"
    assert join_broken_lines(text) == "Cümle bitti.\nyeni satır\nBAŞLIK\nDevam"


def test_reflow_only_touches_pdf():
    md = ParsedDocument(doc_id="a", file_type="md", sections=[Section(heading="h", text="uzun\ndevam")])
    assert reflow_pdf(md) == md
    pdf = ParsedDocument(doc_id="a", file_type="pdf", sections=[Section(heading="", text="uzun\ndevam", page=1)])
    assert reflow_pdf(pdf).sections[0].text == "uzun devam"
    
def test_first_page_keeps_its_title():
    doc = make_doc([["SÜRDÜRÜLEBİLİRLİK POLİTİKASI"]] + [header(n) + ["metin"] for n in (2, 3, 4)])
    cleaned = remove_repeated_headers(doc, zone=6)
    assert cleaned.sections[0].text == "SÜRDÜRÜLEBİLİRLİK POLİTİKASI"


def test_pages_that_become_empty_are_dropped():
    doc = make_doc([header(1) + ["metin"], header(2), header(3), header(4)])
    cleaned = remove_repeated_headers(doc, zone=6)
    assert [s.page for s in cleaned.sections] == [1]
    
def test_join_broken_lines_joins_lowercase_continuation():
    assert join_broken_lines("Bu bir uzun\ncümlenin devamı.") == "Bu bir uzun cümlenin devamı."