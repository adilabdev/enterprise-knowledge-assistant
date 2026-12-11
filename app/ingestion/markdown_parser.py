from pathlib import Path

from app.ingestion.models import ParsedDocument, Section


def parse_markdown(path):
    path = Path(path)
    sections = []
    heading = ""
    body = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("#"):
            if body:
                sections.append(Section(heading=heading, text="\n".join(body)))
            heading = line.lstrip("#").strip()
            body = []
        elif line:
            body.append(line)
    if body:
        sections.append(Section(heading=heading, text="\n".join(body)))
    return ParsedDocument(doc_id=path.stem, file_type="md", sections=sections)