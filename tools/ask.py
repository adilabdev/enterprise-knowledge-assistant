import argparse
import sys
import time

from app.config import settings
from app.generation.answer import MAX_SOURCES, REFUSE_BELOW, answer_question
from app.generation.llm import LLMUnavailable, OllamaLLM
from app.retrieval.client import QdrantUnavailable, connect
from app.retrieval.embedder import BGEM3Embedder
from app.retrieval.reranker import BGEReranker, rerank
from app.retrieval.search import allowed_departments, search


def main(user_department, model, candidates, collection):
    allowed_departments(user_department)
    try:
        client = connect(settings.qdrant_url)
    except QdrantUnavailable as error:
        sys.exit(str(error))

    print("modeller yükleniyor (ilk seferde birkaç dakika sürebilir)...", flush=True)
    embedder = BGEM3Embedder()
    reranker = BGEReranker()
    llm = OllamaLLM(model=model)
    print(f"hazır. departman: {user_department}, model: {model}. Boş satır = çıkış.")

    while True:
        query = input("\nsoru> ").strip()
        if not query:
            break
        started = time.perf_counter()
        hits = search(client, collection, embedder, query, user_department, limit=candidates)
        hits = rerank(reranker, query, hits, top_n=candidates)
        try:
            answer = answer_question(query, hits, llm, REFUSE_BELOW, MAX_SOURCES)
        except LLMUnavailable as error:
            print(f"LLM hatası: {error}")
            continue
        elapsed = time.perf_counter() - started

        print(f"\n{answer.text}")
        for citation in answer.citations:
            print(f"  [{citation.number}] {citation.doc_id} / {citation.heading}")
        score = f"{answer.top_score:.3f}" if answer.top_score is not None else "-"
        print(f"  (durum: {answer.reason}, en iyi skor: {score}, {elapsed:.1f} sn)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("department", help="genel, ik, bt veya finans")
    parser.add_argument("--model", default="gemma3:4b")
    parser.add_argument("--candidates", type=int, default=5)
    parser.add_argument("--collection", default="documents")
    arguments = parser.parse_args()
    main(arguments.department, arguments.model, arguments.candidates, arguments.collection)