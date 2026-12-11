from pathlib import Path

from pypdf import PdfReader

from app.ingestion.models import ParsedDocument, Section


def parse_pdf(path):
    path = Path(path)
    reader = PdfReader(path)
    sections = []
    for number, page in enumerate(reader.pages, start=1):
        raw_lines = (page.extract_text() or "").splitlines()
        text = "\n".join(line.strip() for line in raw_lines if line.strip())
        if text:
            sections.append(Section(heading="", text=text, page=number))
    return ParsedDocument(doc_id=path.stem, file_type="pdf", sections=sections)