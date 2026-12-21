import re
from dataclasses import replace


def passage_text(hit):
    return f"{hit.heading}\n{hit.text}"


class BGEReranker:
    def __init__(self, model_name="BAAI/bge-reranker-v2-m3", batch_size=8):
        from FlagEmbedding import FlagReranker

        self.model = FlagReranker(model_name, use_fp16=False)
        self.batch_size = batch_size

    def score(self, query, passages):
        pairs = [[query, passage] for passage in passages]
        scores = self.model.compute_score(pairs, batch_size=self.batch_size, normalize=True)
        if not isinstance(scores, list):
            scores = [scores]
        return [float(value) for value in scores]


class FakeReranker:
    def score(self, query, passages):
        words = {word for word in re.findall(r"\w+", query.casefold()) if len(word) >= 3}
        if not words:
            return [0.0 for _ in passages]
        scores = []
        for passage in passages:
            text = passage.casefold()
            scores.append(sum(1 for word in words if word in text) / len(words))
        return scores


def rerank(reranker, query, hits, top_n=None):
    if not hits:
        return []
    scores = reranker.score(query, [passage_text(hit) for hit in hits])
    if len(scores) != len(hits):
        raise ValueError(f"reranker {len(scores)} skor döndürdü, {len(hits)} bekleniyordu")
    scored = [replace(hit, score=score) for hit, score in zip(hits, scores)]
    scored.sort(key=lambda hit: hit.score, reverse=True)
    return scored[:top_n] if top_n else scored