from app.ingestion.pdf_parser import parse_pdf
from synthetic.export_formats import export
from synthetic.generate_docs import generate


def normalize(text):
    return " ".join(text.split())


def test_pdf_parser_keeps_text_and_page_numbers(tmp_path):
    src = tmp_path / "documents"
    out = tmp_path / "formats"
    generate(out_dir=src)
    export(src_dir=src, out_dir=out)
    for md in src.glob("*.md"):
        doc = parse_pdf(out / "pdf" / f"{md.stem}.pdf")
        assert doc.file_type == "pdf"
        assert doc.sections[0].page == 1
        pdf_text = normalize(" ".join(s.text for s in doc.sections))
        for line in md.read_text(encoding="utf-8").splitlines():
            line = line.lstrip("#").strip()
            if line:
                assert normalize(line) in pdf_text, md.name