import sys
from dataclasses import replace

from app.ingestion.chunking import chunk_document
from app.ingestion.pipeline import load_folder


def main(folder="data/wild"):
    documents, _ = load_folder(folder)
    for doc in documents:
        # SAHTE metadata: yalnızca bu ölçüm aracı için, pipeline'a asla girmez.
        doc = replace(doc, department="genel", external_llm_ok=False, language="tr")
        chunks = chunk_document(doc)
        lengths = [len(c.text) for c in chunks]
        short = sum(1 for n in lengths if n < 100)
        print(f"{doc.doc_id[:34]:34} parça={len(chunks):3} en kısa={min(lengths):4} en uzun={max(lengths):4} kısa(<100)={short}")


if __name__ == "__main__":
    main(*sys.argv[1:])