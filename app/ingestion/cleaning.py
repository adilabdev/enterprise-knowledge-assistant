import math
import re
from dataclasses import replace

from app.ingestion.models import ParsedDocument, Section

MIN_PAGES = 3
SENTENCE_END = (".", ":", ";", "?", "!")

def remove_repeated_headers(doc, zone=10, min_ratio=0.5):
    if len(doc.sections) < MIN_PAGES:
        return doc
    limit = math.ceil(len(doc.sections) * min_ratio)
    counter = {}
    for section in doc.sections:
        for line in set(section.text.split("\n")[:zone]):
            counter[line] = counter.get(line, 0) + 1
    repeated = {line for line, n in counter.items() if n >= limit}

    cleaned = []
    for position, section in enumerate(doc.sections):
        if position == 0:
            cleaned.append(section)
            continue
        lines = section.text.split("\n")
        kept = []
        previous_removed = False
        for index, line in enumerate(lines):
            in_zone = index < zone
            is_repeated = in_zone and line in repeated
            is_page_number = in_zone and previous_removed and re.fullmatch(r"\d+", line)
            if is_repeated or is_page_number:
                previous_removed = True
            else:
                kept.append(line)
                previous_removed = False
        text = "\n".join(kept)
        if text.strip():
            cleaned.append(replace(section, text=text))
    return ParsedDocument(doc_id=doc.doc_id, file_type=doc.file_type, sections=cleaned)
def join_broken_lines(text):
    paragraphs = []
    for line in text.split("\n"):
        continues = paragraphs and not paragraphs[-1].endswith(SENTENCE_END) and line[:1].islower()
        if continues:
            paragraphs[-1] += " " + line
        else:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def reflow_pdf(doc):
    if doc.file_type != "pdf":
        return doc
    sections = [replace(section, text=join_broken_lines(section.text)) for section in doc.sections]
    return ParsedDocument(doc_id=doc.doc_id, file_type=doc.file_type, sections=sections)