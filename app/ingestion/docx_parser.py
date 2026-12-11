from pathlib import Path

from docx import Document

from app.ingestion.models import ParsedDocument, Section


def parse_docx(path):
    path = Path(path)
    document = Document(path)
    sections = []
    heading = ""
    body = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if paragraph.style.name.startswith("Heading"):
            if body:
                sections.append(Section(heading=heading, text="\n".join(body)))
            heading = text
            body = []
        elif text:
            body.append(text)
    if body:
        sections.append(Section(heading=heading, text="\n".join(body)))
    return ParsedDocument(doc_id=path.stem, file_type="docx", sections=sections)