import argparse
import dataclasses
import datetime
import json
import os
import sys

from app.config import settings
from app.evaluation.answers import run_questions, summarize_answers
from app.evaluation.hitcache import HitCache
from app.evaluation.metrics import load_questions
from app.generation.answer import MAX_SOURCES, REFUSE_BELOW
from app.generation.llm import LLMUnavailable, OllamaLLM
from app.retrieval.client import QdrantUnavailable, connect
from app.retrieval.search import search

QUESTIONS = "eval/questions.yaml"
CACHE_PATH = "data/eval_cache/hits.json"


class Retriever:
    def __init__(self, collection, candidates, cache):
        self.collection = collection
        self.candidates = candidates
        self.cache = cache
        self.client = None
        self.embedder = None
        self.reranker = None

    def load_models(self):
        from app.retrieval.embedder import BGEM3Embedder
        from app.retrieval.reranker import BGEReranker

        try:
            self.client = connect(settings.qdrant_url)
        except QdrantUnavailable as error:
            sys.exit(str(error))
        print("arama modelleri yükleniyor (önbellekte olmayan sorular için)...", flush=True)
        self.embedder = BGEM3Embedder()
        self.reranker = BGEReranker()

    def __call__(self, question):
        cached = self.cache.get(question, self.candidates)
        if cached is not None:
            return cached
        from app.retrieval.reranker import rerank

        if self.embedder is None:
            self.load_models()
        hits = search(self.client, self.collection, self.embedder, question["question"],
                      question["user_department"], limit=self.candidates)
        hits = rerank(self.reranker, question["question"], hits, top_n=self.candidates)
        self.cache.put(question, self.candidates, hits)
        return hits


def save_report(path, model, questions_path, candidates, refuse_below, summary, results):
    report = {
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "model": model,
        "questions": questions_path,
        "candidates": candidates,
        "refuse_below": refuse_below,
        "summary": summary,
        "results": [dataclasses.asdict(result) for result in results],
    }
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

def print_result(result):
    print(f"{result.id:7} {result.type:11} {result.verdict:16} {result.reason:18} {result.seconds:6.1f} sn", flush=True)


def main(model, limit, candidates, refuse_below, collection, questions_path, output, min_correct, num_ctx):    
    questions = load_questions(questions_path)
    if limit:
        questions = questions[:limit]
    retriever = Retriever(collection, candidates, HitCache(CACHE_PATH))
    llm = OllamaLLM(model=model, num_ctx = num_ctx)
    print(f"{len(questions)} soru, model: {model}, aday: {candidates}, eşik: {refuse_below}")
    print(f"{'id':7} {'tür':11} {'sonuç':16} {'neden':18} {'süre':>6}")
    try:
        results = run_questions(questions, retriever, llm, refuse_below, MAX_SOURCES, on_result=print_result)
    except LLMUnavailable as error:
        sys.exit(str(error))

    summary = summarize_answers(results)
    if output:
        save_report(output, model, questions_path, candidates, refuse_below, summary, results)
    print()
    print(f"cevaplanabilir/sınır sorular ({summary['answerable_total']}):")
    print(f"  doğru cevap + doğru atıf: {summary['correct']:.2f}")
    print(f"  yanlış cevap: {summary['wrong_answer']:.2f}  yanlış atıf: {summary['wrong_citation']:.2f}  haksız ret: {summary['false_refusal']:.2f}")
    print(f"reddedilmesi gereken sorular ({summary['refuse_total']}):")
    print(f"  doğru ret: {summary['correct_refusal']:.2f}  uydurma cevap: {summary['hallucinations']}")
    llm_times = [r.seconds for r in results if r.reason not in ("low_relevance", "no_results")]
    if llm_times:
        print(f"LLM çağrısı olan sorularda ortalama süre: {sum(llm_times) / len(llm_times):.1f} sn")

    failures = [r for r in results if r.verdict not in ("correct", "correct_refusal")]
    if failures:
        print("\nhatalı cevaplar:")
        for result in failures:
            print(f"- {result.id} [{result.verdict}] {result.text[:200]!r}")
    
    if min_correct is not None and summary["correct"] < min_correct:
        sys.exit(f"doğru cevap oranı {summary['correct']:.2f}, alt sınır {min_correct:.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--limit", type=int, default=0, help="yalnızca ilk N soru (0 = hepsi)")
    parser.add_argument("--candidates", type=int, default=5)
    parser.add_argument("--refuse-below", type=float, default=REFUSE_BELOW)
    parser.add_argument("--collection", default="documents")
    parser.add_argument("--questions", default=QUESTIONS)
    parser.add_argument("--output", default=None, help="sonuçları JSON olarak kaydet")
    parser.add_argument("--min-correct", type=float, default=None, help="doğru oran bunun altındaysa hata ver")
    parser.add_argument("--num-ctx", type=int, default=4096)
    arguments = parser.parse_args()
    main(arguments.model, arguments.limit, arguments.candidates, arguments.refuse_below,
         arguments.collection, arguments.questions, arguments.output, arguments.min_correct, arguments.num_ctx)