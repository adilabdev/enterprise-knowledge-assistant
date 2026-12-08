import json

import pytest

from synthetic.generate_docs import FACTS_FILE, generate, load_data, validate


def test_every_fact_text_appears_in_its_document(tmp_path):
    manifest = generate(out_dir=tmp_path)
    facts = {f["id"]: f for f in load_data(FACTS_FILE)["facts"]}
    for entry in manifest:
        content = (tmp_path / entry["file"]).read_text(encoding="utf-8")
        for fact_id in entry["fact_ids"]:
            assert facts[fact_id]["text"] in content


def test_manifest_keeps_permissions(tmp_path):
    generate(out_dir=tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    by_id = {entry["doc_id"]: entry for entry in manifest}
    assert by_id["finans_maas_bantlari"]["department"] == "finans"
    assert by_id["finans_maas_bantlari"]["external_llm_ok"] is False
    assert by_id["sirket_hakkinda"]["external_llm_ok"] is True


def test_validate_rejects_unknown_document():
    data = {
        "documents": {},
        "facts": [{"id": "F-1", "doc": "yok", "section": "x", "text": "y"}],
    }
    with pytest.raises(ValueError):
        validate(data)