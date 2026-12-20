import uuid

from qdrant_client import models

DENSE = "dense"
SPARSE = "sparse"
ID_NAMESPACE = uuid.UUID("6f1c2f4e-5a0b-4c53-9d3e-0a1b2c3d4e5f")


def point_id(chunk_id):
    return str(uuid.uuid5(ID_NAMESPACE, chunk_id))


def embedding_text(chunk):
    if chunk.heading:
        return f"{chunk.heading}\n{chunk.text}"
    return chunk.text


PAYLOAD_INDEXES = {
    "department": models.PayloadSchemaType.KEYWORD,
    "doc_id": models.PayloadSchemaType.KEYWORD,
}


def ensure_collection(client, name, dense_dim):
    if not client.collection_exists(name):
        client.create_collection(
            collection_name=name,
            vectors_config={DENSE: models.VectorParams(size=dense_dim, distance=models.Distance.COSINE)},
            sparse_vectors_config={SPARSE: models.SparseVectorParams()},
        )
    existing = client.get_collection(name).payload_schema or {}
    for field, schema in PAYLOAD_INDEXES.items():
        if field not in existing:
            client.create_payload_index(name, field, schema)
            

def delete_documents(client, name, doc_ids):
    client.delete(
        collection_name=name,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[models.FieldCondition(key="doc_id", match=models.MatchAny(any=list(doc_ids)))]
            )
        ),
    )


def to_point(chunk, embedded):
    return models.PointStruct(
        id=point_id(chunk.chunk_id),
        vector={
            DENSE: embedded.dense,
            SPARSE: models.SparseVector(indices=embedded.sparse_indices, values=embedded.sparse_values),
        },
        payload={
            "chunk_id": chunk.chunk_id,
            "doc_id": chunk.doc_id,
            "text": chunk.text,
            "heading": chunk.heading,
            "page": chunk.page,
            "file_type": chunk.file_type,
            "department": chunk.department,
            "external_llm_ok": chunk.external_llm_ok,
            "language": chunk.language,
        },
    )


def index_chunks(client, name, chunks, embedder, batch_size=16):
    ensure_collection(client, name, embedder.dense_dim)
    delete_documents(client, name, {c.doc_id for c in chunks})
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        vectors = embedder.embed([embedding_text(c) for c in batch])
        client.upsert(
            collection_name=name,
            points=[to_point(c, v) for c, v in zip(batch, vectors)],
        )
    return len(chunks)


def count_by_department(client, name, departments=("genel", "ik", "bt", "finans")):
    counts = {}
    for department in departments:
        condition = models.FieldCondition(key="department", match=models.MatchValue(value=department))
        counts[department] = client.count(name, count_filter=models.Filter(must=[condition])).count
    return counts