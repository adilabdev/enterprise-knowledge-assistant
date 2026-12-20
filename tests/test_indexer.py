import pytest
from qdrant_client import QdrantClient, models

from app.ingestion.chunking import chunk_corpus
from app.ingestion.models import Chunk
from app.ingestion.pipeline import load_corpus
from app.retrieval.embedder import FakeEmbedder
from app.retrieval.indexer import count_by_department, ensure_collection, index_chunks, point_id
from synthetic.generate_docs import generate
from types import SimpleNamespace

NAME = "test_docs"


def make_chunk(doc_id="d1", number=0, text="Yıllık izin yirmi gündür.", department="ik"):
    return Chunk(
        chunk_id=f"{doc_id}#{number:03d}",
        doc_id=doc_id,
        text=text,
        heading="Yıllık İzin",
        page=None,
        file_type="md",
        department=department,
        external_llm_ok=False,
        language="tr",
    )


@pytest.fixture
def client():
    return QdrantClient(":memory:")


def stored(client):
    points, _ = client.scroll(NAME, limit=1000, with_payload=True)
    return points


def test_point_id_is_stable_and_unique():
    assert point_id("d1#000") == point_id("d1#000")
    assert point_id("d1#000") != point_id("d1#001")


def test_index_writes_one_point_per_chunk_with_payload(client):
    chunks = [make_chunk(number=0), make_chunk(number=1, department="finans")]
    assert index_chunks(client, NAME, chunks, FakeEmbedder()) == 2
    payloads = {p.payload["chunk_id"]: p.payload for p in stored(client)}
    assert set(payloads) == {"d1#000", "d1#001"}
    assert payloads["d1#001"]["department"] == "finans"
    assert payloads["d1#000"]["external_llm_ok"] is False
    assert payloads["d1#000"]["heading"] == "Yıllık İzin"


def test_indexing_twice_does_not_duplicate(client):
    chunks = [make_chunk(number=0), make_chunk(number=1)]
    index_chunks(client, NAME, chunks, FakeEmbedder())
    index_chunks(client, NAME, chunks, FakeEmbedder())
    assert len(stored(client)) == 2


def test_reindexing_a_shorter_document_removes_stale_chunks(client):
    index_chunks(client, NAME, [make_chunk(number=n) for n in range(3)], FakeEmbedder())
    index_chunks(client, NAME, [make_chunk(number=0)], FakeEmbedder())
    assert [p.payload["chunk_id"] for p in stored(client)] == ["d1#000"]


def test_reindexing_one_document_leaves_others_alone(client):
    index_chunks(client, NAME, [make_chunk("a"), make_chunk("b")], FakeEmbedder())
    index_chunks(client, NAME, [make_chunk("a")], FakeEmbedder())
    assert {p.payload["doc_id"] for p in stored(client)} == {"a", "b"}


def test_department_filter_inside_search_never_returns_forbidden_chunks(client):
    chunks = [
        make_chunk("ik_doc", text="izin süresi kaç gündür", department="ik"),
        make_chunk("fin_doc", text="izin süresi maaş bordrosu", department="finans"),
        make_chunk("genel_doc", text="izin süresi şirket duyurusu", department="genel"),
    ]
    embedder = FakeEmbedder()
    index_chunks(client, NAME, chunks, embedder)
    query = embedder.embed(["izin süresi"])[0]
    allowed = models.Filter(
        must=[models.FieldCondition(key="department", match=models.MatchAny(any=["ik", "genel"]))]
    )
    hits = client.query_points(NAME, query=query.dense, using="dense", query_filter=allowed, limit=10).points
    assert {h.payload["doc_id"] for h in hits} == {"ik_doc", "genel_doc"}


def test_whole_synthetic_corpus_can_be_indexed(client, tmp_path):
    out = tmp_path / "documents"
    generate(out_dir=out)
    accepted, rejected, _ = load_corpus(out, out / "manifest.json")
    chunks = chunk_corpus(accepted)
    assert index_chunks(client, NAME, chunks, FakeEmbedder()) == len(chunks)
    assert len(stored(client)) == len(chunks)


def test_count_by_department(client):
    chunks = [make_chunk("a", 0, department="ik"), make_chunk("a", 1, department="ik"), make_chunk("b", 0, department="bt")]
    index_chunks(client, NAME, chunks, FakeEmbedder())
    assert count_by_department(client, NAME) == {"genel": 0, "ik": 2, "bt": 1, "finans": 0}
    
    

class FakeClient:
    def __init__(self, exists, schema):
        self.exists = exists
        self.schema = schema
        self.created = []
        self.indexed = []

    def collection_exists(self, name):
        return self.exists

    def create_collection(self, **kwargs):
        self.created.append(kwargs["collection_name"])

    def get_collection(self, name):
        return SimpleNamespace(payload_schema=self.schema)

    def create_payload_index(self, name, field, schema):
        self.indexed.append(field)


def test_existing_collection_without_indexes_gets_the_missing_indexes():
    fake = FakeClient(exists=True, schema={})
    ensure_collection(fake, "documents", 1024)
    assert fake.created == []
    assert sorted(fake.indexed) == ["department", "doc_id"]


def test_existing_collection_with_all_indexes_is_left_alone():
    fake = FakeClient(exists=True, schema={"department": object(), "doc_id": object()})
    ensure_collection(fake, "documents", 1024)
    assert fake.created == [] and fake.indexed == []


def test_missing_collection_is_created_with_indexes():
    fake = FakeClient(exists=False, schema={})
    ensure_collection(fake, "documents", 1024)
    assert fake.created == ["documents"]
    assert sorted(fake.indexed) == ["department", "doc_id"]