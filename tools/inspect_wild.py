import sys
from pathlib import Path

from app.ingestion.cleaning import reflow_pdf, remove_repeated_headers
from app.ingestion.pdf_parser import parse_pdf


def count_lines(doc):
    return sum(len(section.text.split("\n")) for section in doc.sections)


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/wild")
    for path in sorted(folder.glob("*.pdf")):
        raw = parse_pdf(path)
        cleaned = reflow_pdf(remove_repeated_headers(raw))
        print(f"{len(raw.sections):2d} sayfa | {count_lines(raw):4d} -> {count_lines(cleaned):4d} satır | {path.name[:50]}")