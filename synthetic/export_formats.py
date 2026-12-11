"""data/documents/*.md dosyalarını DOCX ve PDF'e dönüştürür."""
import json
from pathlib import Path

from docx import Document
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "data" / "documents"
OUT_DIR = ROOT / "data" / "formats"

FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
]


def find_font():
    for path in FONT_CANDIDATES:
        if path.exists():
            return path
    raise FileNotFoundError("Türkçe karakter destekleyen bir TTF font bulunamadı")


def parse_markdown(text):
    """('h1'|'h2'|'p', metin) listesi döndürür."""
    blocks = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            blocks.append(("h2", line[3:]))
        elif line.startswith("# "):
            blocks.append(("h1", line[2:]))
        else:
            blocks.append(("p", line))
    return blocks


def write_docx(blocks, path):
    document = Document()
    for kind, text in blocks:
        if kind == "h1":
            document.add_heading(text, level=1)
        elif kind == "h2":
            document.add_heading(text, level=2)
        else:
            document.add_paragraph(text)
    document.save(path)


def write_pdf(blocks, path, font_path):
    pdfmetrics.registerFont(TTFont("Body", str(font_path)))
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName="Body")
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName="Body")
    body = ParagraphStyle("body", parent=styles["BodyText"], fontName="Body")
    style_of = {"h1": h1, "h2": h2, "p": body}
    story = []
    for kind, text in blocks:
        story.append(Paragraph(text, style_of[kind]))
        story.append(Spacer(1, 6))
    SimpleDocTemplate(str(path), pagesize=(595, 842)).build(story)


def export(src_dir=SRC_DIR, out_dir=OUT_DIR):
    manifest = json.loads((src_dir / "manifest.json").read_text(encoding="utf-8"))
    font_path = find_font()
    (out_dir / "docx").mkdir(parents=True, exist_ok=True)
    (out_dir / "pdf").mkdir(parents=True, exist_ok=True)
    for entry in manifest:
        doc_id = entry["doc_id"]
        text = (src_dir / f"{doc_id}.md").read_text(encoding="utf-8")
        blocks = parse_markdown(text)
        write_docx(blocks, out_dir / "docx" / f"{doc_id}.docx")
        write_pdf(blocks, out_dir / "pdf" / f"{doc_id}.pdf", font_path)
    return len(manifest)


if __name__ == "__main__":
    count = export()
    print(f"{count} doküman DOCX ve PDF olarak üretildi: {OUT_DIR}")