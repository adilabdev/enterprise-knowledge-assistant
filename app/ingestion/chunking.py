import re

from app.ingestion.metadata import has_metadata
from app.ingestion.models import Chunk

MAX_CHARS = 800
MIN_CHARS = 100
OVERLAP = {"pdf": 1, "md": 0, "docx": 0}
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text):
    return [s for s in SENTENCE_SPLIT.split(text.strip()) if s]


def split_long(unit, max_chars):
    if len(unit) <= max_chars:
        return [unit]
    pieces = []
    current = ""
    for word in unit.split():
        if current and len(current) + 1 + len(word) > max_chars:
            pieces.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        pieces.append(current)
    return pieces


def to_units(text, file_type, max_chars):
    if file_type == "pdf":
        units = split_sentences(text.replace("\n", " "))
        return [piece for unit in units for piece in split_long(unit, max_chars)]
    units = []
    for paragraph in text.split("\n"):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= max_chars:
            units.append(paragraph)
        else:
            units += split_sentences(paragraph)
    return [piece for unit in units for piece in split_long(unit, max_chars)]


def pack(units, max_chars, overlap, sep):
    chunks = []
    current = []
    for unit in units:
        if current and len(sep.join(current + [unit])) > max_chars:
            chunks.append(sep.join(current))
            kept = current[-overlap:] if overlap else []
            if kept and len(sep.join(kept + [unit])) > max_chars:
                kept = []
            current = kept
        current.append(unit)
    if current:
        chunks.append(sep.join(current))
    return chunks


def merge_short(pieces, min_chars, sep):
    merged = []
    carry = ""
    for text, heading, page in pieces:
        if carry:
            text = carry + sep + text
            carry = ""
        if len(text) < min_chars:
            carry = text
            last = (heading, page)
            continue
        merged.append((text, heading, page))
    if carry:
        if merged:
            text, heading, page = merged[-1]
            merged[-1] = (text + sep + carry, heading, page)
        else:
            merged.append((carry, *last))
    return merged


def chunk_document(doc, max_chars=MAX_CHARS, min_chars=MIN_CHARS):
    if not has_metadata(doc):
        raise ValueError(f"{doc.doc_id}: metadata yok, parçalanamaz")
    overlap = OVERLAP[doc.file_type]
    sep = " " if doc.file_type == "pdf" else "\n"
    pieces = []
    for section in doc.sections:
        units = to_units(section.text, doc.file_type, max_chars)
        for text in pack(units, max_chars, overlap, sep):
            pieces.append((text, section.heading, section.page))
    if doc.file_type == "pdf":
        pieces = merge_short(pieces, min_chars, sep)
    return [
        Chunk(
            chunk_id=f"{doc.doc_id}#{number:03d}",
            doc_id=doc.doc_id,
            text=text,
            heading=heading,
            page=page,
            file_type=doc.file_type,
            department=doc.department,
            external_llm_ok=doc.external_llm_ok,
            language=doc.language,
        )
        for number, (text, heading, page) in enumerate(pieces)
    ]


def chunk_corpus(documents, max_chars=MAX_CHARS, min_chars=MIN_CHARS):
    chunks = []
    for doc in documents:
        chunks += chunk_document(doc, max_chars, min_chars)
    return chunks