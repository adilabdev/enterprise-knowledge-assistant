import threading

from app.generation.answer import MAX_SOURCES, REFUSE_BELOW, answer_question
from app.retrieval.reranker import rerank
from app.retrieval.search import search
from app.config import settings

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
            hits = search(self.client, self.collection, self.embedder, question,
                          department, limit=self.candidates)
            hits = rerank(self.reranker, question, hits, top_n=self.candidates)
            return answer_question(question, hits, self.llm, self.refuse_below, self.max_sources)
        
        
def build_service():
    from app.generation.llm import OllamaLLM
    from app.retrieval.client import connect
    from app.retrieval.embedder import BGEM3Embedder
    from app.retrieval.reranker import BGEReranker

    client = connect(settings.qdrant_url)
    return AssistantService(
        client, settings.collection, BGEM3Embedder(), BGEReranker(),
        OllamaLLM(model=settings.llm_model),
    )    