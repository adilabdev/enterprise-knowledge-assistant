import pytest

from app.ingestion.pipeline import load_document, load_folder
from synthetic.export_formats import export
from synthetic.generate_docs import generate


def build_corpus(tmp_path):
    src = tmp_path / "documents"
    out = tmp_path / "formats"
    generate(out_dir=src)
    export(src_dir=src, out_dir=out)
    return src, out


def test_load_document_picks_parser_by_extension(tmp_path):
    src, out = build_corpus(tmp_path)
    assert load_document(src / "ik_izin_politikasi.md").file_type == "md"
    assert load_document(out / "docx" / "ik_izin_politikasi.docx").file_type == "docx"
    assert load_document(out / "pdf" / "ik_izin_politikasi.pdf").file_type == "pdf"


def test_unsupported_extension_raises(tmp_path):
    other = tmp_path / "notlar.txt"
    other.write_text("merhaba", encoding="utf-8")
    with pytest.raises(ValueError):
        load_document(other)


def test_markdown_is_not_header_cleaned(tmp_path):
    md = tmp_path / "ornek.md"
    parts = ["# Başlık\n\nNot: önemli.\nİlk.\n"]
    parts += [f"## Bölüm {n}\n\nNot: önemli.\nİçerik {n}.\n" for n in range(1, 5)]
    md.write_text("\n".join(parts), encoding="utf-8")
    doc = load_document(md)
    assert all("Not: önemli." in section.text for section in doc.sections)


def test_load_folder_reports_skipped_files(tmp_path):
    (tmp_path / "a.md").write_text("# A\n\nmetin\n", encoding="utf-8")
    (tmp_path / "web.txt").write_text("menü", encoding="utf-8")
    documents, skipped = load_folder(tmp_path)
    assert [d.doc_id for d in documents] == ["a"]
    assert skipped == ["web.txt"]