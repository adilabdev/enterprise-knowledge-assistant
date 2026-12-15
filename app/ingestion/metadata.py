import json
from dataclasses import replace
from pathlib import Path

DEPARTMENTS = {"genel", "ik", "bt", "finans"}


def load_manifest(path):
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    return {entry["doc_id"]: entry for entry in entries}


def attach_metadata(doc, manifest):
    entry = manifest.get(doc.doc_id)
    if entry is None:
        return doc
    if entry["department"] not in DEPARTMENTS:
        raise ValueError(f"{doc.doc_id}: bilinmeyen departman '{entry['department']}'")
    return replace(
        doc,
        department=entry["department"],
        external_llm_ok=entry["external_llm_ok"],
        language=entry.get("language", "tr"),
    )


def has_metadata(doc):
    return doc.department is not None and doc.external_llm_ok is not None