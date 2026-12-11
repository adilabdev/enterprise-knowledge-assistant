from docx import Document

from synthetic.export_formats import export
from synthetic.generate_docs import generate


def test_export_creates_docx_and_pdf_for_every_document(tmp_path):
    src = tmp_path / "documents"
    out = tmp_path / "formats"
    generate(out_dir=src)
    count = export(src_dir=src, out_dir=out)
    assert count == len(list(src.glob("*.md")))
    assert len(list((out / "docx").glob("*.docx"))) == count
    assert len(list((out / "pdf").glob("*.pdf"))) == count


def test_docx_keeps_all_text_of_markdown(tmp_path):
    src = tmp_path / "documents"
    out = tmp_path / "formats"
    generate(out_dir=src)
    export(src_dir=src, out_dir=out)
    for md_file in src.glob("*.md"):
        expected = [
            line.lstrip("#").strip()
            for line in md_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        document = Document(out / "docx" / f"{md_file.stem}.docx")
        actual = [p.text for p in document.paragraphs]
        assert actual == expected, md_file.name