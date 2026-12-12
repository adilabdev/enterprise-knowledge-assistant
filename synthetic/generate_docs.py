"""Sentetik doküman üretici.

Girdi : synthetic/facts.yaml  (şirket gerçekleri)
Çıktı : data/documents/<doc_id>.md  ve  data/documents/manifest.json
Dokümanlar gerçeklerden üretilir; böylece "doğru cevap" her zaman bilinir.
"""
import json
from pathlib import Path
from synthetic.filler import closing_sections, filler_paragraph, intro_sections

import yaml

ROOT = Path(__file__).resolve().parent.parent
FACTS_FILE = ROOT / "synthetic" / "facts.yaml"
OUT_DIR = ROOT / "data" / "documents"

DEPARTMENT_NAMES = {"genel": "Genel", "ik": "İK", "bt": "BT", "finans": "Finans"}
INTRO = {
    "tr": "Bu doküman {department} departmanı kapsamındadır.",
    "en": "This document applies to the {department} department.",
}
DEPARTMENT_LABELS = {
    "tr": DEPARTMENT_NAMES,
    "en": {"genel": "General", "ik": "HR", "bt": "IT", "finans": "Finance"},
}

def load_data(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate(data: dict) -> None:
    seen = set()
    used_docs = set()
    for fact in data["facts"]:
        if fact["id"] in seen:
            raise ValueError(f"Tekrar eden gerçek numarası: {fact['id']}")
        seen.add(fact["id"])
        if fact["doc"] not in data["documents"]:
            raise ValueError(f"{fact['id']}: tanımsız doküman '{fact['doc']}'")
        used_docs.add(fact["doc"])
    for doc_id, doc in data["documents"].items():
        if doc["department"] not in DEPARTMENT_NAMES:
            raise ValueError(f"{doc_id}: bilinmeyen departman '{doc['department']}'")
        if doc_id not in used_docs:
            raise ValueError(f"{doc_id}: hiç gerçeği yok")
        if doc.get("language", "tr") not in INTRO:
            raise ValueError(f"{doc_id}: bilinmeyen dil '{doc['language']}'")


def render_document(doc: dict, facts: list[dict]) -> str:
    sections: dict[str, list[str]] = {}
    for fact in facts:
        sections.setdefault(fact["section"], []).append(fact["text"])

    language = doc.get("language", "tr")
    department = DEPARTMENT_LABELS[language][doc["department"]]
    lines = [
        f"# {doc['title']}",
        "",
        INTRO[language].format(department=department),
        "",
    ]
    language = doc.get("language", "tr")
    title = doc["title"]
    for heading, text in intro_sections(title, language):
        lines += [f"## {heading}", "", text, ""]
    for heading, texts in sections.items():
        lines += [f"## {heading}", "", filler_paragraph(title, heading, "before", language), ""]
        for text in texts:
            lines += [text, ""]
        lines += [filler_paragraph(title, heading, "after", language), ""]
    for heading, text in closing_sections(title, language):
        lines += [f"## {heading}", "", text, ""]
    return "\n".join(lines)


def generate(facts_file: Path = FACTS_FILE, out_dir: Path = OUT_DIR) -> list[dict]:
    data = load_data(facts_file)
    validate(data)

    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.md"):  # silinen doküman eski dosya olarak kalmasın
        old.unlink()

    manifest = []
    for doc_id, doc in data["documents"].items():
        doc_facts = [f for f in data["facts"] if f["doc"] == doc_id]
        path = out_dir / f"{doc_id}.md"
        path.write_text(render_document(doc, doc_facts), encoding="utf-8")
        manifest.append(
            {
                "doc_id": doc_id,
                "file": path.name,
                "title": doc["title"],
                "department": doc["department"],
                "language": doc.get("language", "tr"),
                "external_llm_ok": doc["external_llm_ok"],
                "fact_ids": [f["id"] for f in doc_facts],
            }
        )

    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    result = generate()
    print(f"{len(result)} doküman üretildi: {OUT_DIR}")