import sys
import time

from app.config import settings
from app.ingestion.chunking import chunk_corpus
from app.ingestion.pipeline import load_corpus
from app.retrieval.client import QdrantUnavailable, connect
from app.retrieval.embedder import BGEM3Embedder
from app.retrieval.indexer import count_by_department, index_chunks


def main(folder="data/documents", manifest="data/documents/manifest.json", collection="documents"):
    try:
        client = connect(settings.qdrant_url)
    except QdrantUnavailable as error:
        sys.exit(str(error))

    accepted, rejected, _ = load_corpus(folder, manifest)
    if rejected:
        print("metadata yok, indekslenmedi:", rejected)
    chunks = chunk_corpus(accepted)
    print(f"{len(accepted)} doküman, {len(chunks)} parça")

    print("model yükleniyor (ilk seferde birkaç dakika sürebilir, Ctrl+C yapma)...", flush=True)
    start = time.perf_counter()
    embedder = BGEM3Embedder()
    print(f"model hazır: {time.perf_counter() - start:.1f} sn")

    start = time.perf_counter()
    index_chunks(client, collection, chunks, embedder)
    print(f"indeksleme: {time.perf_counter() - start:.1f} sn")

    print("koleksiyondaki nokta sayısı:", client.count(collection).count)
    print("departmana göre:", count_by_department(client, collection))


if __name__ == "__main__":
    main(*sys.argv[1:])