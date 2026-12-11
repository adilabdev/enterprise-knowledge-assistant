import math
import re
from dataclasses import replace

from app.ingestion.models import ParsedDocument, Section

MIN_PAGES = 3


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
    for section in doc.sections:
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
        cleaned.append(replace(section, text="\n".join(kept)))
    return ParsedDocument(doc_id=doc.doc_id, file_type=doc.file_type, sections=cleaned)