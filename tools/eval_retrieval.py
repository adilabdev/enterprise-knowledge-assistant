import sys

from app.config import settings
from app.evaluation.metrics import evaluate_question, load_facts, load_questions, missing_facts, summarize
from app.retrieval.client import QdrantUnavailable, connect
from app.retrieval.embedder import BGEM3Embedder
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


def main(collection="documents"):
    try:
        client = connect(settings.qdrant_url)
    except QdrantUnavailable as error:
        sys.exit(str(error))

    facts = load_facts(FACTS)
    questions = load_questions(QUESTIONS)
    absent = missing_facts(all_chunk_texts(client, collection), facts)
    if absent:
        print(f"UYARI: bu olgular indekste hiçbir chunk'ta birebir geçmiyor (ölçüm hatası olabilir): {absent}")
    print(f"{len(questions)} soru. model yükleniyor...", flush=True)
    embedder = BGEM3Embedder()

    results = []
    print(f"{'id':7} {'tür':11} {'dept':7} {'doc':>4} {'fact':>5}  sızıntı")
    for question in questions:
        hits = search(client, collection, embedder, question["question"], question["user_department"], limit=LIMIT)
        result = evaluate_question(question, hits, facts)
        results.append(result)
        leak = ",".join(result.leaks) if result.leaks else ""
        print(f"{result.id:7} {result.type:11} {result.user_department:7} {fmt(result.doc_rank):>4} {fmt(result.fact_rank):>5}  {leak}")

    summary = summarize(results)
    print()
    for question_type, stats in summary["by_type"].items():
        print(f"{question_type} ({stats['count']} soru)")
        print("  doc  hit@k:", {k: round(v, 2) for k, v in stats["doc_hit"].items()})
        print("  fact hit@k:", {k: round(v, 2) for k, v in stats["fact_hit"].items()})
        print(f"  fact MRR: {stats['fact_mrr']:.3f}")
    print()
    for question_id, top_doc, top_score in summary["no_answer"]:
        print(f"no_answer {question_id}: ilk sonuç {top_doc} ({top_score:.3f}) - RRF ile eşik konamaz, bilgi amaçlı")
    print()
    if summary["leaks"]:
        print(f"SIZINTI VAR: {summary['leaks']}")
        sys.exit(1)
    print("sızıntı: 0")


if __name__ == "__main__":
    main(*sys.argv[1:])