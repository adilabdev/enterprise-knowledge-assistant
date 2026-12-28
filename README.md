# Enterprise Knowledge Assistant

A RAG assistant that answers questions about company documents and cites its sources. It is built step by step as a learning project, from design to production, with department-based access control.

> Status: work in progress. Synthetic data, document processing (parsing, cleaning, chunking) and the Qdrant indexer are in place; hybrid search is next.

## Goals

- Answer employee questions from internal documents (Turkish and English) and show which document and section each answer came from.
- Show users only the documents their department is allowed to see.
- Keep sensitive documents on a local model; only documents marked as safe may be sent to an external LLM.
- Measure quality automatically with a test set instead of by feel.

## How it works

```mermaid
flowchart LR
    UI["Streamlit UI"] -->|"login, then question with token"| API["FastAPI API"]
    API -->|"user and department"| PG[("PostgreSQL")]
    API -->|"embed question"| EMB["BGE-M3"]
    API -->|"hybrid search with department filter"| QD[("Qdrant")]
    API -->|"rerank top candidates"| RR["bge-reranker-v2-m3"]
    API -->|"prompt with numbered sources"| LLM["Ollama gemma3:4b"]
    API -->|"answer with citations, or refusal"| UI
```

Every answer passes two gates before the user sees it:

```mermaid
flowchart TD
    Q["Question"] --> S["Hybrid search, department filter inside Qdrant"]
    S --> R["Rerank top 5"]
    R --> G{"Top score at least 0.2?"}
    G -- no --> X1["Refuse: low relevance"]
    G -- yes --> L["Local LLM with numbered sources"]
    L --> C{"Valid citation in the answer?"}
    C -- no --> X2["Refuse: no valid citation"]
    C -- yes --> A["Answer with citations"]
```


## Quickstart (Windows PowerShell)

Requirements: Windows 10 or 11, Python 3.12, Git, Docker Desktop, [Ollama](https://ollama.com), about 15 GB of free disk space and 16 GB of RAM.

**1. Get the code and install the dependencies**

```
git clone https://github.com/adilabdev/enterprise-knowledge-assistant.git
cd enterprise-knowledge-assistant
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt -r requirements-ml.txt -r requirements-ui.txt
```

Installing the CPU build of PyTorch first avoids downloading the much larger CUDA build. If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` and try again.

**2. Create the `.env` file** (it is ignored by Git and must never be committed)

```
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open `.env`, set `POSTGRES_PASSWORD` to a password of your choice, and paste the printed value after `JWT_SECRET=`. The server refuses to start without a JWT secret of at least 32 characters.

**3. Install the language model**

```
ollama pull gemma3:4b
```

**4. Start the databases**

```
docker compose up -d postgres qdrant
```

**5. Generate and index the synthetic documents**

```
python -m synthetic.generate_docs
python -m tools.index_corpus
```

The first run downloads BGE-M3 (about 3 GB) and takes a while on a CPU.

**6. Create a user** (the department is one of `genel`, `ik`, `bt`, `finans`; the password needs at least 10 characters)

```
python -m tools.create_user ayse ik
```

**7. Start the API and the chat UI**

Either run everything in Docker (the first start downloads the models into a volume, about 6 GB, and can take 15 minutes):

```
docker compose up -d --build
```

or run the API directly on your machine (models load in 1 to 2 minutes):

```
python -m uvicorn app.main:app --port 8000
```

Wait until the log shows `Application startup complete`, then start the UI in a second terminal.

Every new terminal needs the virtual environment again: run `.\.venv\Scripts\Activate.ps1` first:

```
python -m streamlit run ui/app.py
```

Open http://localhost:8501 and log in with the user from step 6. Try "Yıllık izin kaç gün?" as an `ik` user, then a salary question to see the refusal.

**8. Check that everything works**

```
curl.exe -s http://127.0.0.1:8000/health/ready
python -m pytest -q
```

### Daily use

- Start: open Docker Desktop and Ollama, then `docker compose up -d` and `python -m streamlit run ui/app.py`.
- Stop: `docker compose stop`. Your data stays in the Docker volumes.
- Reset everything, including users and the index: `docker compose down -v` (this also deletes the downloaded models; see Running with Docker).

### Common problems

| Symptom | Cause and fix |
| --- | --- |
| Server exits at startup with a JWT error | `JWT_SECRET` in `.env` is empty or shorter than 32 characters |
| `Server disconnected` right after starting the API | The models are still loading; wait for `Application startup complete` |
| Readiness check reports the language model as unavailable | Ollama is not running, or `gemma3:4b` was not pulled |
| Login returns 401 | Wrong username or password, or the user is inactive |
| Login returns 429 | Too many failed attempts; wait for the `Retry-After` time |
| Port already in use | Another program uses 8000, 5433 or 6333; stop it or change the port |


## Planned stack

FastAPI, PostgreSQL, Qdrant (hybrid dense and sparse search), BGE-M3 embeddings, bge-reranker-v2-m3, Ollama or an API for the LLM, Streamlit for the UI. No LangChain: the pipeline is written by hand to understand every step.

## Roadmap

| Phase | Topic | Status |
| --- | --- | --- |
| 0 | Synthetic data + evaluation questions | Done (46 facts, 18 documents, 50 evaluation questions) |
| 1 | Project skeleton, Docker Compose, health checks, CI | Done |
| 2 | Document processing (parsers, cleaning, metadata, chunking) | Done |
| 3 | Embeddings and indexing | Done |
| 4 | Retrieval (hybrid search) | Done (dense + sparse search with RRF fusion; department filter applied inside Qdrant; automated evaluation comes in Phase 7) |
| 5 | Reranking | Done (bge-reranker-v2-m3 over top 5 hybrid candidates; CPU latency is about 2 s per candidate, to be optimized in Phase 8) |
| 6 | Answer generation with citations | Done (local Ollama with gemma3:4b; 0.95 correct with citation on 41 answerable questions, 9 of 9 refusals; known gaps below) |
| 7 | Automatic evaluation | Done (50-question tuning set plus 16-question held-out set, results saved as JSON, minimum-score gate; held-out result 0.80 shows the tuning-set score is optimistic) |
| 8 | API and UI | Done (FastAPI /ask with models loaded once, Streamlit chat UI, readiness check; about 16 to 20 s per answer on CPU, a hardware limit documented below) |
| 9 | Security and testing | Done (bcrypt-hashed passwords, signed tokens, department read from the database for the logged-in user, login attempt limiting, database tests run in CI against PostgreSQL; known gaps listed under Authentication) |
| 10 | Deployment | Done for local use (Dockerfile and Compose stack with API, PostgreSQL and Qdrant; Ollama stays on the host; not intended for public hosting, see Running with Docker) |
| 11 | Monitoring | Planned |

## Project structure

```
app/
  ingestion/  parsers, cleaning, metadata, chunking
  retrieval/  embedders and the Qdrant indexer
    auth/       password hashing, users table, login, tokens, login throttle
  api/, main.py, config.py, service.py
synthetic/    fictional company facts, document generator, template filler
eval/         evaluation questions (tuning set and held-out set)
tools/        local helper scripts (index corpus, ask, evaluate answers, create users, API smoke test)
tests/        automated tests
docs/         scope and technical decisions
ui/           Streamlit chat client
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

The tests need no Docker, no model and no running Qdrant: database checks are replaced with fakes, and the indexer is tested with an in-memory Qdrant and a fake embedder.

## Local ML setup (optional, needed to index with the real model)

Heavy dependencies live in `requirements-ml.txt` and are not installed in CI.

```
pip install -r requirements-ml.txt
docker compose up -d qdrant
python -m synthetic.generate_docs
python -m tools.index_corpus
```

The first run downloads BGE-M3 (about 3 GB). It runs on CPU at roughly 0.7 s per chunk, so a GPU is not needed at this scale. The Qdrant dashboard is at http://127.0.0.1:6333/dashboard.

## Synthetic data

All data is fictional. The company facts live in `synthetic/facts.yaml`. Documents are generated from those facts, so the correct answer to any test question is always known. Template filler text (no numbers, no real names) is added around the facts so that documents look more like real policies.

```
python -m synthetic.generate_docs
python synthetic/export_formats.py
```

The first command writes Markdown documents and a `manifest.json` to `data/documents/`. Each manifest entry records the document's department, language and whether it may be sent to an external LLM. The second command exports DOCX and PDF copies to `data/formats/`. To change a document, edit the fact and run the generator again.

## Document processing

- Parsers for Markdown, DOCX and PDF produce structured sections (heading, text, page number).
- PDF cleaning removes repeated page headers and page numbers (the first page is kept intact so the title survives) and conservatively joins broken lines.
- The ingestion pipeline attaches department, language and `external_llm_ok` from the manifest. Documents without metadata are rejected (fail closed).
- Chunking is paragraph and sentence based, with a one-sentence overlap for PDF; short PDF chunks are merged and long unpunctuated text is split. Every chunk carries the metadata of its document.
- `data/wild/` is an optional, Git-ignored local folder used to stress-test the parsers with real-world PDFs. It is never committed.

## Indexing

Chunks are embedded with BGE-M3 (dense and sparse vectors) and written to Qdrant with a payload that holds the department, language and `external_llm_ok` flag. Point IDs are derived from chunk IDs, and re-indexing a document replaces its old chunks, so running the indexer twice never creates duplicates.
Search is hybrid: dense and sparse results are fused with Reciprocal Rank Fusion. The department filter (the user's own department plus the open `genel` department) is applied inside Qdrant, never after retrieval, so forbidden chunks are never fetched.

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
- The BGE-M3 model is cached under `C:\Users\<you>\.cache\huggingface` (about 5 GB).


## Retrieval evaluation

`python -m tools.eval_retrieval` runs all questions in `eval/questions.yaml` against the real index and reports hit@k and MRR (by question type) and permission leakage. It exits with code 1 if any forbidden content is returned.

Baseline (synthetic corpus, 118 chunks, 50 questions): answerable fact hit@1 0.92, hit@3 1.0; boundary 1.0; leakage 0. These numbers come from a small, easy synthetic set and are a regression baseline, not a quality claim. RRF scores cannot separate unanswerable questions (a no-answer question scored 1.0), so a reranker score is needed for refusals (Phase 5).

With the cross-encoder reranker (`python -m tools.eval_retrieval --rerank --candidates 5`, BAAI/bge-reranker-v2-m3 over the top 5 hybrid candidates) answerable fact hit@1 rises to 1.0 (the three cross-lingual misses are fixed) and leakage stays 0. Reranker scores separate unrelated questions well (8 of 9 should-refuse questions score 0.052 or lower, all answerable questions score 0.373 or higher), but a near-miss question (foreign-travel meal allowance when only the domestic allowance is documented) scores 0.995, so refusals also need the answer-generation step (Phase 6). On a CPU-only machine reranking adds seconds per query.

## Answer evaluation

Setup: top 5 reranked chunks, at most 3 sources in the prompt, refuse if the best reranker score is below 0.2, temperature 0, local Ollama.

| Model | Correct + cited | Wrong | False refusal | Correct refusals |
|---|---|---|---|---|
| gemma3:4b | 0.95 | 0.05 | 0.00 | 9 / 9 |
| qwen2.5:3b | about 0.6 | high | 0.07 to 0.20 | 8 / 9 |

gemma3:4b is the default. qwen2.5:3b writes broken refusal sentences and is very sensitive to prompt wording, so it was dropped.

Known limitations:
- Q-002 and Q-007 (boundary values such as "5 years inclusive" and "10,000 TL and above") are answered wrongly. This is a real model error, not an evaluation artifact.
- Refusing a near-miss question (Q-050: the document only covers domestic travel, the question asks about international travel) worked in the latest run but is not guaranteed. An earlier prompt version answered it wrongly.
- The 0.95 figure includes three answer-keyword corrections (Q-020, Q-029, Q-033) made after reviewing results, where the answers were correct but worded differently. The raw score before those corrections was 0.88.
- The 50 evaluation questions were also used to tune the prompt and the 0.2 threshold, so the score is optimistic. A held-out question set is still needed.
- Latency is about 16 seconds per answer on CPU (reranker about 10 s, search about 4 s, LLM about 7 s). To be optimized in Phase 8.
### Held-out set

`eval/heldout.yaml` has 16 questions that were written after the prompt and thresholds were tuned, and nothing was tuned on them afterwards. With gemma3:4b: 0.80 correct on 10 answerable questions, 6 of 6 refusals, no hallucinations. Two failures:
- H-003 is refused because the question says "şifre" while the document says "parola". The reranker score stays below the 0.2 threshold (vocabulary gap).
- H-009 is an English question that gets a correct answer in Turkish, so the language rule is violated.

Results of each run can be saved with `--output` (see `eval/results/`) and compared later. `--min-correct` makes the command fail if the correct-answer rate drops below a limit. Real-document ("wild") results must not be saved there, because the answers can contain copyrighted text.



## Running the assistant

Requirements: Docker (Qdrant), Ollama with the `gemma3:4b` model, and an indexed corpus (`python -m tools.index_corpus`).

```
docker compose up -d qdrant
python -m uvicorn app.main:app --port 8000
```

Wait for the log line `hazır` (models take 1 to 2 minutes to load). Then open `http://127.0.0.1:8000/docs`, or start the chat UI in a second terminal:

```
pip install -r requirements-ui.txt
python -m streamlit run ui/app.py
```

Users must log in first (see Authentication below). Create a user with `python -m tools.create_user <username> <department>` before starting the UI.

### Running with Docker

The whole stack (API, PostgreSQL, Qdrant) starts with one command. Ollama stays on the host machine, so install it and pull `gemma3:4b` first.

```
docker compose up -d
```

- The API image is built from the `Dockerfile` (CPU-only PyTorch). The first build takes 10 to 20 minutes.
- The first start downloads BGE-M3 and the reranker (about 6 GB) into the `models` volume. After that the API runs with `HF_HUB_OFFLINE=1`; if you delete the volume (`docker compose down -v`), remove that line once so the models can be downloaded again.
- The API reaches Ollama through `host.docker.internal:11434`. Create users and index documents from the host (`python -m tools.create_user`, `python -m tools.index_corpus`), because those tools read your local `.env`.
- Ports are bound to `127.0.0.1` only. `.env`, `data/` and tests are excluded from the image by `.dockerignore`, and the app runs as a non-root user.
- This is a local, single-machine setup. It is not meant to be exposed to the internet: there is no HTTPS and the models need several GB of RAM.

## Performance notes

Measured on a laptop with 16 GB RAM, a 4 GB GTX 1050 Ti and an HDD:
- gemma3:4b only partly fits in VRAM and generates about 4 to 6 tokens per second, which is CPU speed. qwen2.5:3b fits fully and reaches about 30 tokens per second, but its answer quality is much lower.
- Lowering `num_ctx` from 4096 to 2048 did not improve speed (same answers, same 0.95 score). The limit is model size, not context size. `LLM_NUM_CTX` and `LLM_MODEL` can be changed through environment variables.
- A full answer takes about 16 to 20 seconds (search about 4 s, reranker on CPU, LLM about 8 to 10 s). Loading the models at startup takes 1 to 2 minutes.
- Per-stage timings are logged by the API for each request (department, durations, outcome; the question text is not logged).

## Authentication

- Users live in the PostgreSQL table `users` (hashed passwords with bcrypt, per-user department, `is_active` flag). Create one with `python -m tools.create_user <username> <department>`; the password is asked interactively.
- `POST /auth/login` returns a signed token (HS256, 60 minutes). `POST /ask` requires `Authorization: Bearer <token>`.
- The department is read from the database for the user in the token on every request. The client cannot choose or override it, and the token contains only the user id.
- Set `JWT_SECRET` (at least 32 random characters) in `.env`; the server refuses to start without it. Never commit it.
- Failed logins return the same message for unknown users, wrong passwords and inactive accounts, and a dummy hash is checked for unknown users to keep response times similar.

Login attempts are limited to 5 failures per 15 minutes for each combination of client IP and username (HTTP 429 with a `Retry-After` header). The counters are kept in memory, so they reset when the server restarts and are not shared between processes. Behind a reverse proxy the client IP would be the proxy's address, which would need extra handling.

Known gaps:
- A token cannot be revoked before it expires (60 minutes). Deactivating a user (`is_active = FALSE`) does take effect immediately, because the user is looked up on every request.
- No HTTPS: the API is meant for localhost. Over plain HTTP, passwords and tokens travel unencrypted, so a real deployment needs TLS in front of it (Phase 10).
- No self-registration, password reset or admin interface; users are created from the command line.
- Login limiting is per process and in memory (see above).

## Continuous integration

GitHub Actions runs the test suite on every push against a PostgreSQL 17 service. In CI the database tests fail instead of being skipped when PostgreSQL is unreachable (`REQUIRE_DB=1`); locally they are skipped when the database is not running. The suite does not need Qdrant, Ollama or the ML models; tests that touch them use fakes.