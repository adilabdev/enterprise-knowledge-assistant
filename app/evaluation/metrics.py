import re
from dataclasses import dataclass, field

import yaml

from app.retrieval.search import allowed_departments

RANKED_TYPES = ("answerable", "boundary")


def normalize(text):
    text = text.replace("İ", "i")
    return re.sub(r"\s+", " ", text).strip().casefold()


def load_facts(path):
    with open(path, encoding="utf-8") as file:
        data = yaml.safe_load(file)
    return {fact["id"]: fact["text"] for fact in data["facts"]}


def load_questions(path):
    with open(path, encoding="utf-8") as file:
        return yaml.safe_load(file)


@dataclass
class QuestionResult:
    id: str
    type: str
    user_department: str
    doc_rank: int | None
    fact_rank: int | None
    leaks: list = field(default_factory=list)
    top_doc: str | None = None
    top_score: float | None = None


def fact_text(facts, fact_id):
    if fact_id not in facts:
        raise KeyError(f"bilinmeyen fact id: {fact_id}")
    return normalize(facts[fact_id])


def first_rank_of_fact(norm_hits, needle):
    for rank, text in enumerate(norm_hits, start=1):
        if needle in text:
            return rank
    return None


def evaluate_question(question, hits, facts):
    norm_hits = [normalize(hit.text) for hit in hits]

    expected_docs = set(question.get("expected_docs", []))
    doc_rank = None
    for rank, hit in enumerate(hits, start=1):
        if hit.doc_id in expected_docs:
            doc_rank = rank
            break

    fact_ranks = [
        first_rank_of_fact(norm_hits, fact_text(facts, fact_id))
        for fact_id in question.get("expected_fact_ids", [])
    ]
    if fact_ranks and None not in fact_ranks:
        fact_rank = max(fact_ranks)
    else:
        fact_rank = None

    allowed = set(allowed_departments(question["user_department"]))
    forbidden_docs = set(question.get("forbidden_docs", []))
    forbidden_facts = {
        fact_id: fact_text(facts, fact_id) for fact_id in question.get("forbidden_fact_ids", [])
    }
    leaks = []
    for hit, text in zip(hits, norm_hits):
        if hit.department not in allowed:
            leaks.append(f"department:{hit.department}:{hit.doc_id}")
        if hit.doc_id in forbidden_docs:
            leaks.append(f"doc:{hit.doc_id}")
        for fact_id, needle in forbidden_facts.items():
            if needle in text:
                leaks.append(f"fact:{fact_id}")

    return QuestionResult(
        id=question["id"],
        type=question["type"],
        user_department=question["user_department"],
        doc_rank=doc_rank,
        fact_rank=fact_rank,
        leaks=sorted(set(leaks)),
        top_doc=hits[0].doc_id if hits else None,
        top_score=hits[0].score if hits else None,
    )


def hit_rate(ranks, k):
    if not ranks:
        return 0.0
    return sum(1 for rank in ranks if rank is not None and rank <= k) / len(ranks)


def mean_reciprocal_rank(ranks):
    if not ranks:
        return 0.0
    return sum(1 / rank for rank in ranks if rank is not None) / len(ranks)


def summarize(results, ks=(1, 3, 5, 10)):
    summary = {"by_type": {}, "leaks": [], "no_answer": []}
    for question_type in RANKED_TYPES:
        group = [r for r in results if r.type == question_type]
        doc_ranks = [r.doc_rank for r in group]
        fact_ranks = [r.fact_rank for r in group]
        summary["by_type"][question_type] = {
            "count": len(group),
            "doc_hit": {k: hit_rate(doc_ranks, k) for k in ks},
            "fact_hit": {k: hit_rate(fact_ranks, k) for k in ks},
            "fact_mrr": mean_reciprocal_rank(fact_ranks),
        }
    summary["leaks"] = [(r.id, r.leaks) for r in results if r.leaks]
    summary["no_answer"] = [(r.id, r.top_doc, r.top_score) for r in results if r.type == "no_answer"]
    return summary


def missing_facts(chunk_texts, facts):
    haystack = [normalize(text) for text in chunk_texts]
    return sorted(
        fact_id
        for fact_id, text in facts.items()
        if not any(normalize(text) in chunk for chunk in haystack)
    )
    
    
REFUSAL_TYPES = ("no_answer", "forbidden")


def best_threshold(positives, negatives):
    if not positives or not negatives:
        return None
    scores = sorted(set(positives + negatives))
    candidates = [scores[0] - 1e-9, scores[-1] + 1e-9]
    candidates += [(low + high) / 2 for low, high in zip(scores, scores[1:])]
    best = None
    for threshold in candidates:
        accepted = sum(1 for score in positives if score >= threshold)
        rejected = sum(1 for score in negatives if score < threshold)
        accuracy = (accepted + rejected) / (len(positives) + len(negatives))
        if best is None or accuracy > best["accuracy"]:
            best = {
                "threshold": threshold,
                "accuracy": accuracy,
                "answerable_kept": accepted / len(positives),
                "refused_rejected": rejected / len(negatives),
            }
    return best


def refusal_analysis(results):
    positives = [r.top_score for r in results if r.type in RANKED_TYPES and r.top_score is not None]
    negatives = [r.top_score for r in results if r.type in REFUSAL_TYPES and r.top_score is not None]
    return {
        "positives": sorted(positives),
        "negatives": sorted(negatives),
        "best": best_threshold(positives, negatives),
    }