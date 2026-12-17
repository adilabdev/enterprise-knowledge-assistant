from dataclasses import dataclass

from qdrant_client import models

from app.ingestion.metadata import DEPARTMENTS
from app.retrieval.indexer import DENSE, SPARSE

OPEN_DEPARTMENT = "genel"


@dataclass
class Hit:
    chunk_id: str
    doc_id: str
    text: str
    heading: str
    page: int | None
    department: str
    external_llm_ok: bool
    language: str
    score: float


def allowed_departments(user_department):
    if user_department not in DEPARTMENTS:
        raise ValueError(f"bilinmeyen departman: '{user_department}'")
    return sorted({user_department, OPEN_DEPARTMENT})


def department_filter(user_department):
    allowed = allowed_departments(user_department)
    condition = models.FieldCondition(key="department", match=models.MatchAny(any=allowed))
    return models.Filter(must=[condition])


def search(client, collection, embedder, query, user_department, limit=10, prefetch_limit=50):
    access = department_filter(user_department)
    embedded = embedder.embed([query])[0]

    prefetches = [models.Prefetch(query=embedded.dense, using=DENSE, filter=access, limit=prefetch_limit)]
    if embedded.sparse_indices:
        sparse_query = models.SparseVector(indices=embedded.sparse_indices, values=embedded.sparse_values)
        prefetches.append(models.Prefetch(query=sparse_query, using=SPARSE, filter=access, limit=prefetch_limit))

    response = client.query_points(
        collection_name=collection,
        prefetch=prefetches,
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        query_filter=access,
        limit=limit,
        with_payload=True,
    )
    return [
        Hit(
            chunk_id=point.payload["chunk_id"],
            doc_id=point.payload["doc_id"],
            text=point.payload["text"],
            heading=point.payload["heading"],
            page=point.payload["page"],
            department=point.payload["department"],
            external_llm_ok=point.payload["external_llm_ok"],
            language=point.payload["language"],
            score=point.score,
        )
        for point in response.points
    ]