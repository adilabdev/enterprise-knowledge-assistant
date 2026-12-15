import json

import pytest

from app.ingestion.cleaning import reflow_pdf, remove_repeated_headers
from app.ingestion.metadata import attach_metadata, has_metadata, load_manifest
from app.ingestion.models import ParsedDocument, Section
from app.ingestion.pipeline import load_corpus
from synthetic.generate_docs import generate


def make_doc(doc_id="ornek", file_type="pdf", pages=3):
    sections = [Section(heading="", text=f"metin {n}", page=n) for n in range(1, pages + 1)]
    return ParsedDocument(doc_id=doc_id, file_type=file_type, sections=sections)


def test_attach_metadata_copies_fields_from_manifest():
    manifest = {"ornek": {"doc_id": "ornek", "department": "bt", "external_llm_ok": False, "language": "en"}}
    doc = attach_metadata(make_doc(), manifest)
    assert (doc.department, doc.external_llm_ok, doc.language) == ("bt", False, "en")


def test_language_defaults_to_turkish():
    manifest = {"ornek": {"doc_id": "ornek", "department": "genel", "external_llm_ok": True}}
    assert attach_metadata(make_doc(), manifest).language == "tr"


def test_unknown_department_is_rejected():
    manifest = {"ornek": {"doc_id": "ornek", "department": "satis", "external_llm_ok": True}}
    with pytest.raises(ValueError):
        attach_metadata(make_doc(), manifest)


def test_document_without_manifest_entry_has_no_metadata():
    doc = attach_metadata(make_doc(), {})
    assert doc.department is None
    assert not has_metadata(doc)


def test_cleaning_keeps_metadata():
    manifest = {"ornek": {"doc_id": "ornek", "department": "finans", "external_llm_ok": False}}
    doc = attach_metadata(make_doc(pages=4), manifest)
    cleaned = reflow_pdf(remove_repeated_headers(doc))
    assert cleaned.department == "finans"
    assert cleaned.external_llm_ok is False


def test_load_corpus_rejects_files_missing_from_manifest(tmp_path):
    src = tmp_path / "documents"
    generate(out_dir=src)
    manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    removed = manifest.pop(0)["doc_id"]
    (src / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    accepted, rejected, skipped = load_corpus(src, src / "manifest.json")
    assert rejected == [removed]
    assert removed not in [d.doc_id for d in accepted]
    assert all(has_metadata(d) for d in accepted)
    assert skipped == ["manifest.json"]