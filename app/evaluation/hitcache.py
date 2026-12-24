import json
from dataclasses import asdict
from pathlib import Path

from app.retrieval.search import Hit


class HitCache:
    def __init__(self, path):
        self.path = Path(path)
        self.data = {}
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))

    def key(self, question, candidates):
        return {
            "question": question["question"],
            "user_department": question["user_department"],
            "candidates": candidates,
        }

    def get(self, question, candidates):
        entry = self.data.get(question["id"])
        if entry is None or entry["key"] != self.key(question, candidates):
            return None
        return [Hit(**hit) for hit in entry["hits"]]

    def put(self, question, candidates, hits):
        self.data[question["id"]] = {
            "key": self.key(question, candidates),
            "hits": [asdict(hit) for hit in hits],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")