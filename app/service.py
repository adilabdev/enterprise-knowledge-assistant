import threading
import logging
import threading
import time

from app.config import settings
from app.generation.answer import MAX_SOURCES, REFUSE_BELOW, answer_question
from app.retrieval.reranker import rerank
from app.retrieval.search import search

logger = logging.getLogger(__name__)

class AssistantService:
    def __init__(self, client, collection, embedder, reranker, llm, candidates=5,
                 refuse_below=REFUSE_BELOW, max_sources=MAX_SOURCES):
        self.client = client
        self.collection = collection
        self.embedder = embedder
        self.reranker = reranker
        self.llm = llm
        self.candidates = candidates
        self.refuse_below = refuse_below
        self.max_sources = max_sources
        self._lock = threading.Lock()

    def ask(self, question, department):
        with self._lock:
            started = time.perf_counter()
            hits = search(self.client, self.collection, self.embedder, question,
                          department, limit=self.candidates)
            searched = time.perf_counter()
            hits = rerank(self.reranker, question, hits, top_n=self.candidates)
            reranked = time.perf_counter()
            answer = answer_question(question, hits, self.llm, self.refuse_below, self.max_sources)
            answered = time.perf_counter()
        logger.info(
            "ask department=%s search=%.1fs rerank=%.1fs answer=%.1fs reason=%s",
            department, searched - started, reranked - searched, answered - reranked, answer.reason,
        )
        return answer
        
        
def build_service():
    from app.generation.llm import OllamaLLM
    from app.retrieval.client import connect
    from app.retrieval.embedder import BGEM3Embedder
    from app.retrieval.reranker import BGEReranker

    client = connect(settings.qdrant_url)
    return AssistantService(
        client, settings.collection, BGEM3Embedder(), BGEReranker(),
        OllamaLLM(model=settings.llm_model, num_ctx=settings.llm_num_ctx, base_url=settings.ollama_url)
    )    