from app.ingestion.markdown_parser import parse_markdown
from synthetic.generate_docs import generate


def test_parse_small_markdown(tmp_path):
    md = tmp_path / "ornek.md"
    md.write_text(
        "# Başlık\n\nGiriş cümlesi.\n\n## Bölüm A\n\nBirinci.\nİkinci.\n\n## Bölüm B\n\nÜçüncü.\n",
        encoding="utf-8",
    )
    doc = parse_markdown(md)
    assert doc.doc_id == "ornek"
    assert doc.file_type == "md"
    assert [s.heading for s in doc.sections] == ["Başlık", "Bölüm A", "Bölüm B"]
    assert doc.sections[1].text == "Birinci.\nİkinci."
    assert all(s.page is None for s in doc.sections)


def test_every_generated_document_keeps_its_text(tmp_path):
    generate(out_dir=tmp_path)
    for md in tmp_path.glob("*.md"):
        doc = parse_markdown(md)
        parsed = " ".join(s.text for s in doc.sections)
        for line in md.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                assert line.strip() in parsed, md.name