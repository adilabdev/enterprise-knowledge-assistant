import argparse
import sys

from app.config import settings
from app.evaluation.metrics import (
    evaluate_question,
    load_facts,
    load_questions,
    missing_facts,
    refusal_analysis,
    summarize,
)
from app.retrieval.client import QdrantUnavailable, connect
from app.retrieval.embedder import BGEM3Embedder
from app.retrieval.reranker import BGEReranker, rerank
from app.retrieval.search import search

QUESTIONS = "eval/questions.yaml"
FACTS = "synthetic/facts.yaml"
LIMIT = 10


def fmt(value):
    return "-" if value is None else str(value)


def all_chunk_texts(client, collection):
    texts = []
    offset = None
    while True:
        points, offset = client.scroll(collection, limit=100, offset=offset, with_payload=["text"], with_vectors=False)
        texts.extend(point.payload["text"] for point in points)
        if offset is None:
            return texts


def print_summary(summary):
    for question_type, stats in summary["by_type"].items():
        print(f"{question_type} ({stats['count']} soru)")
        print("  doc  hit@k:", {k: round(v, 2) for k, v in stats["doc_hit"].items()})
        print("  fact hit@k:", {k: round(v, 2) for k, v in stats["fact_hit"].items()})
        print(f"  fact MRR: {stats['fact_mrr']:.3f}")


def print_refusal(analysis):
    print("\nilk sonuç skoru: cevaplanabilir sorular (küçükten büyüğe)")
    print(" ", [round(score, 3) for score in analysis["positives"]])
    print("ilk sonuç skoru: reddedilmesi gereken sorular (no_answer + forbidden)")
    print(" ", [round(score, 3) for score in analysis["negatives"]])
    best = analysis["best"]
    if best:
        print(
            f"en iyi eşik {best['threshold']:.3f}: doğruluk {best['accuracy']:.2f}, "
            f"cevaplanabilir korunan {best['answerable_kept']:.2f}, "
            f"reddedilen {best['refused_rejected']:.2f}  (aynı 50 soruda seçildi, genelleme kanıtı değil)"
        )


def main(collection, use_rerank, candidates):
    try:
        client = connect(settings.qdrant_url)
    except QdrantUnavailable as error:
        sys.exit(str(error))

    facts = load_facts(FACTS)
    questions = load_questions(QUESTIONS)
    absent = missing_facts(all_chunk_texts(client, collection), facts)
    if absent:
        print(f"UYARI: bu olgular indekste hiçbir chunk'ta birebir geçmiyor (ölçüm hatası olabilir): {absent}")
    mode = f"hibrit + reranker ({candidates} aday)" if use_rerank else "yalnızca hibrit (RRF)"
    print(f"{len(questions)} soru, mod: {mode}. model yükleniyor...", flush=True)
    embedder = BGEM3Embedder()
    reranker = BGEReranker() if use_rerank else None

    results = []
    print(f"{'id':7} {'tür':11} {'dept':7} {'doc':>4} {'fact':>5} {'skor':>6}  sızıntı")
    for question in questions:
        fetch = candidates if use_rerank else LIMIT
        hits = search(client, collection, embedder, question["question"], question["user_department"], limit=fetch)
        if use_rerank:
            hits = rerank(reranker, question["question"], hits, top_n=LIMIT)
        result = evaluate_question(question, hits, facts)
        results.append(result)
        leak = ",".join(result.leaks) if result.leaks else ""
        score = "-" if result.top_score is None else f"{result.top_score:.3f}"
        print(f"{result.id:7} {result.type:11} {result.user_department:7} {fmt(result.doc_rank):>4} {fmt(result.fact_rank):>5} {score:>6}  {leak}")

    print()
    print_summary(summarize(results))
    print_refusal(refusal_analysis(results))
    leaks = summarize(results)["leaks"]
    print()
    if leaks:
        print(f"SIZINTI VAR: {leaks}")
        sys.exit(1)
    print("sızıntı: 0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collection", default="documents")
    parser.add_argument("--rerank", action="store_true", help="hibrit sonuçları reranker ile yeniden sırala")
    parser.add_argument("--candidates", type=int, default=20, help="reranker'a verilecek aday sayısı")
    arguments = parser.parse_args()
    main(arguments.collection, arguments.rerank, arguments.candidates)