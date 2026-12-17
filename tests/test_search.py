import pytest
import yaml
from qdrant_client import QdrantClient

from app.ingestion.chunking import chunk_corpus
from app.ingestion.models import Chunk
from app.ingestion.pipeline import load_corpus
from app.retrieval.embedder import FakeEmbedder
from app.retrieval.indexer import index_chunks
from app.retrieval.search import allowed_departments, search
from synthetic.generate_docs import ROOT, generate

NAME = "test_search"


def make_chunk(doc_id, text, department, number=0):
    return Chunk(
        chunk_id=f"{doc_id}#{number:03d}",
        doc_id=doc_id,
        text=text,
        heading="Başlık",
        page=None,
        file_type="md",
        department=department,
        external_llm_ok=False,
        language="tr",
    )


@pytest.fixture
def client():
    return QdrantClient(":memory:")


def test_allowed_departments_are_own_plus_open():
    assert allowed_departments("ik") == ["genel", "ik"]
    assert allowed_departments("genel") == ["genel"]


def test_unknown_department_is_rejected():
    with pytest.raises(ValueError):
        allowed_departments("satis")


def test_search_finds_the_matching_chunk_first(client):
    chunks = [
        make_chunk("izin", "yıllık izin süresi yirmi iş günüdür", "genel"),
        make_chunk("vpn", "vpn bağlantısı için parola gerekir", "genel"),
    ]
    embedder = FakeEmbedder()
    index_chunks(client, NAME, chunks, embedder)
    hits = search(client, NAME, embedder, "yıllık izin süresi", "ik")
    assert hits[0].doc_id == "izin"


def test_forbidden_department_is_never_returned_even_if_it_is_the_best_match(client):
    chunks = [
        make_chunk("maas", "maaş bandı kıdemli yazılımcı tablosu", "finans"),
        make_chunk("genel", "şirket genel duyurusu", "genel"),
    ]
    embedder = FakeEmbedder()
    index_chunks(client, NAME, chunks, embedder)
    hits = search(client, NAME, embedder, "maaş bandı kıdemli yazılımcı tablosu", "bt")
    assert [h.doc_id for h in hits] == ["genel"]


def test_open_department_is_visible_to_everyone(client):
    index_chunks(client, NAME, [make_chunk("duyuru", "şirket duyurusu", "genel")], FakeEmbedder())
    for department in ("genel", "ik", "bt", "finans"):
        hits = search(client, NAME, FakeEmbedder(), "şirket duyurusu", department)
        assert [h.doc_id for h in hits] == ["duyuru"]


def test_limit_and_order(client):
    chunks = [make_chunk(f"d{n}", f"ortak kelime {'ek ' * n}", "genel") for n in range(8)]
    index_chunks(client, NAME, chunks, FakeEmbedder())
    hits = search(client, NAME, FakeEmbedder(), "ortak kelime", "ik", limit=3)
    assert len(hits) == 3
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_hit_carries_citation_and_permission_data(client):
    index_chunks(client, NAME, [make_chunk("izin", "izin süresi", "ik")], FakeEmbedder())
    [hit] = search(client, NAME, FakeEmbedder(), "izin süresi", "ik")
    assert (hit.chunk_id, hit.heading, hit.department, hit.external_llm_ok) == ("izin#000", "Başlık", "ik", False)


def test_no_evaluation_question_leaks_other_departments(client, tmp_path):
    out = tmp_path / "documents"
    generate(out_dir=out)
    accepted, _, _ = load_corpus(out, out / "manifest.json")
    embedder = FakeEmbedder()
    index_chunks(client, NAME, chunk_corpus(accepted), embedder)
    questions = yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))
    for q in questions:
        allowed = set(allowed_departments(q["user_department"]))
        for hit in search(client, NAME, embedder, q["question"], q["user_department"], limit=20):
            assert hit.department in allowed, (q["id"], hit.doc_id)