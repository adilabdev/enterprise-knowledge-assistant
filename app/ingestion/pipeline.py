from pathlib import Path

from app.ingestion.cleaning import reflow_pdf, remove_repeated_headers
from app.ingestion.docx_parser import parse_docx
from app.ingestion.markdown_parser import parse_markdown
from app.ingestion.pdf_parser import parse_pdf
from app.ingestion.metadata import attach_metadata, has_metadata, load_manifest

PARSERS = {".md": parse_markdown, ".docx": parse_docx, ".pdf": parse_pdf}


def load_document(path):
    path = Path(path)
    parser = PARSERS.get(path.suffix.lower())
    if parser is None:
        raise ValueError(f"Desteklenmeyen dosya türü: {path.suffix} ({path.name})")
    doc = parser(path)
    if doc.file_type == "pdf":
        doc = reflow_pdf(remove_repeated_headers(doc))
    return doc


def load_folder(folder):
    documents = []
    skipped = []
    for path in sorted(Path(folder).iterdir()):
        if path.is_file() and path.suffix.lower() in PARSERS:
            documents.append(load_document(path))
        elif path.is_file():
            skipped.append(path.name)
    return documents, skipped

def load_corpus(folder, manifest_path):
    manifest = load_manifest(manifest_path)
    documents, skipped = load_folder(folder)
    accepted = []
    rejected = []
    for doc in documents:
        doc = attach_metadata(doc, manifest)
        if has_metadata(doc):
            accepted.append(doc)
        else:
            rejected.append(doc.doc_id)
    return accepted, rejected, skipped