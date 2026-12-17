import sys

from qdrant_client import QdrantClient

from app.config import settings
from app.retrieval.embedder import BGEM3Embedder
from app.retrieval.search import search


def main(user_department, collection="documents"):
    print("model yükleniyor (ilk seferde birkaç dakika sürebilir)...", flush=True)
    embedder = BGEM3Embedder()
    client = QdrantClient(url=settings.qdrant_url)
    print(f"hazır. departman: {user_department}. Boş satır = çıkış.")
    while True:
        query = input("\nsoru> ").strip()
        if not query:
            break
        hits = search(client, collection, embedder, query, user_department, limit=5)
        for rank, hit in enumerate(hits, start=1):
            preview = hit.text[:90].replace("\n", " ")
            print(f"{rank}. {hit.score:.3f} [{hit.department}] {hit.doc_id} / {hit.heading}: {preview}")


if __name__ == "__main__":
    main(*sys.argv[1:])