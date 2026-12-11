from app.ingestion.docx_parser import parse_docx
from app.ingestion.markdown_parser import parse_markdown
from synthetic.export_formats import export
from synthetic.generate_docs import generate


def test_docx_parser_matches_markdown_parser(tmp_path):
    src = tmp_path / "documents"
    out = tmp_path / "formats"
    generate(out_dir=src)
    export(src_dir=src, out_dir=out)
    for md in src.glob("*.md"):
        from_md = parse_markdown(md)
        from_docx = parse_docx(out / "docx" / f"{md.stem}.docx")
        assert from_docx.doc_id == from_md.doc_id
        assert from_docx.file_type == "docx"
        assert from_docx.sections == from_md.sections, md.name