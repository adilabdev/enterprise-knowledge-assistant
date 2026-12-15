import time

from app.ingestion.chunking import chunk_corpus
from app.ingestion.pipeline import load_corpus


def main():
    documents, _, _ = load_corpus("data/documents", "data/documents/manifest.json")
    texts = [c.text for c in chunk_corpus(documents)]
    print(f"{len(texts)} parça var")

    start = time.perf_counter()
    from FlagEmbedding import BGEM3FlagModel

    model = BGEM3FlagModel("BAAI/bge-m3", use_fp16=False)
    print(f"model yükleme: {time.perf_counter() - start:.1f} sn")

    sample = texts[:64]
    start = time.perf_counter()
    out = model.encode(sample, batch_size=8, max_length=512, return_dense=True, return_sparse=True)
    elapsed = time.perf_counter() - start

    per_chunk = elapsed / len(sample)
    print(f"{len(sample)} parça: {elapsed:.1f} sn ({per_chunk:.2f} sn/parça)")
    print(f"tüm {len(texts)} parça için tahmin: {per_chunk * len(texts) / 60:.1f} dk")
    print("dense şekli:", out["dense_vecs"].shape)
    first = out["lexical_weights"][0]
    print("sparse token sayısı (ilk parça):", len(first))
    print("sparse örnek:", list(first.items())[:3])


if __name__ == "__main__":
    main()