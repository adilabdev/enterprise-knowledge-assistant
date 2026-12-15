# Enterprise Knowledge Assistant

A RAG assistant that answers questions about company documents and cites its sources. It is built step by step as a learning project, from design to production, with department-based access control.

> Status: work in progress. The synthetic data pipeline and the evaluation question set are ready; document processing and retrieval are next.

## Goals

- Answer employee questions from internal documents (Turkish and English) and show which document and section each answer came from.
- Show users only the documents their department is allowed to see.
- Keep sensitive documents on a local model; only documents marked as safe may be sent to an external LLM.
- Measure quality automatically with a test set instead of by feel.

## Planned stack

FastAPI, PostgreSQL, Qdrant (hybrid dense and sparse search), BGE-M3 embeddings, bge-reranker-v2-m3, Ollama or an API for the LLM, Streamlit for the UI. No LangChain: the pipeline is written by hand to understand every step.

## Roadmap

| Phase | Topic | Status |
| --- | --- | --- |
| 0 | Synthetic data + evaluation questions | Done (46 facts, 18 documents, 50 evaluation questions) |
| 1 | Project skeleton, Docker Compose, health checks, CI | Done |
| 2 | - Document parsers: Markdown, DOCX, PDF (structured sections with page numbers)
- PDF cleaning: repeated header and page-number removal, conservative line reflow
- Ingestion pipeline with manifest metadata (department, language, external_llm_ok); documents without metadata are rejected (fail closed)
- Chunking: paragraph/sentence based, 1-sentence overlap for PDF, short PDF chunks merged, metadata carried to every chunk |
| 3 | Embeddings and indexing | Planned ->
- Embedding spike: BGE-M3 (FlagEmbedding) runs on CPU, ~0.7 s per chunk; GPU not needed at this scale
- Heavy ML dependencies live in requirements-ml.txt (local only, not installed in CI)|
| 4 | Retrieval (hybrid search) | Planned |
| 5 | Reranking | Planned |
| 6 | Answer generation with citations | Planned |
| 7 | Automatic evaluation | Planned |
| 8 | API and UI | Planned |
| 9 | Security and testing | Planned |
| 10 | Deployment | Planned |
| 11 | Monitoring | Planned |

## Project structure

```
app/          application code (api, ingestion, retrieval, generation)
synthetic/    fictional company facts and the document generator
eval/         evaluation questions
tests/        automated tests
docs/         scope and technical decisions
data/         generated documents (not tracked by Git)
```

## Setup (Windows PowerShell, from the project folder)

Requirements: Python 3.12, Git, Docker Desktop.

```
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d
docker compose ps
pytest -q
uvicorn app.main:app --reload
```

Change the password in `.env` before starting. Then open http://127.0.0.1:8000/health, /health/ready and /docs.

The tests do not need Docker: database checks are replaced with fakes.

## Synthetic data

All data is fictional. The company facts live in `synthetic/facts.yaml`. Documents are generated from those facts, so the correct answer to any test question is always known.

```
python synthetic/generate_docs.py
```

This writes Markdown documents and a `manifest.json` to `data/documents/`. Each manifest entry records the document's department and whether it may be sent to an external LLM. To change a document, edit the fact and run the generator again.

## Evaluation set

`eval/questions.yaml` holds the questions used to measure the system. Each question has a type:

| Type | Meaning |
| --- | --- |
| `answerable` | The answer exists and the user may see it |
| `boundary` | The answer depends on an edge value (for example exactly 5 years of service) |
| `no_answer` | The documents do not contain the answer; the system should say so |
| `forbidden` | The answer exists but belongs to another department; nothing may leak |

`tests/test_eval_questions.py` checks that the question file is consistent with the facts and the access rules.

## Troubleshooting

- If `Activate.ps1` is blocked, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- Low disk space on `C:`: before the first `docker compose up`, move Docker's disk image to another drive (Docker Desktop > Settings > Resources > Advanced > Disk image location).