# Dependency Map

`requirements.txt` is a full frozen snapshot of the runtime environment. Only a fraction of those
packages are actually imported by *our* code; the rest are dependencies-of-our-dependencies,
pulled in automatically by pip. This doc draws that line explicitly: every package below is placed
either in **"directly used"** (with the exact files that import it, verified by grepping the
source tree — not guessed) or **"transitive"** (pulled in by one of the packages we actually
chose, never imported by us directly).

> Note: the dev-only tooling used while building this (pytest, fakeredis, httpx, locust, etc.)
> isn't part of `requirements.txt` or this map — this repo ships the application itself, not its
> test suite or load-test script.

## Directly used packages

Verified via `grep -rl "^\s*(import|from) <pkg>" app run.py`.

| Package | Version | Used in | Used for |
|---|---|---|---|
| `fastapi` | 0.140.0 | `app/main.py`, `app/deps.py`, `app/api/*.py`, `app/services/rate_limiter.py` | Web framework — routes, dependency injection, `HTTPException` |
| `uvicorn` | 0.51.0 | `run.py` | ASGI server (also invoked directly via CLI: `uvicorn app.main:app`) |
| `pydantic` | (via fastapi) | `app/core/models.py` | Request/response schema validation (`QueryRequest`, `QueryResponse`) |
| `pydantic-settings` | 2.14.2 | `app/config.py` | Typed env-var configuration (`Settings` class) |
| `structlog` | 26.1.0 | `app/core/logging_config.py` | Structured JSON logging setup |
| `starlette` | (via fastapi) | `app/core/logging_config.py` | `RequestIDMiddleware` base class |
| `redis` | 8.0.1 | `app/main.py`, `app/services/cache_orchestrator.py`, `app/services/coalescer.py`, `app/services/rate_limiter.py`, `app/services/stats_service.py`, `app/services/ttl_pruner.py` | L1 exact-match cache, coalescing lock, rate limiting, live stats |
| `chromadb` | 1.5.9 | `app/adapters/vector_store/chroma_store.py` | Local/embedded vector store adapter |
| `qdrant_client` | 1.18.0 | `app/adapters/vector_store/qdrant_store.py` | Qdrant vector store adapter |
| `pinecone` | 9.1.0 | `app/adapters/vector_store/pinecone_store.py` | Pinecone vector store adapter |
| `psycopg` | 3.3.4 | `app/adapters/vector_store/pgvector_store.py` | Postgres driver for the pgvector adapter |
| `psycopg_pool` | 3.3.1 | `app/adapters/vector_store/pgvector_store.py` | Async connection pool for pgvector |
| `pgvector` | 0.5.0 | `app/adapters/vector_store/pgvector_store.py` | pgvector's psycopg type adapter (`register_vector_async`) |
| `sentence_transformers` | 5.6.1 | `app/adapters/embeddings/local_embeddings.py` | Local embedding model (`all-MiniLM-L6-v2`) |
| `openai` | 2.48.0 | `app/adapters/embeddings/openai_embeddings.py`, `app/adapters/llm/openai_llm.py` | OpenAI embeddings + chat completions (also used for OpenRouter via `base_url`) |
| `anthropic` | 0.120.0 | `app/adapters/llm/anthropic_llm.py` | Claude chat completions |
| `tenacity` | 9.1.4 | `app/core/resilience.py` | Retry with exponential backoff around LLM/embedding calls |
| `prometheus_client` | 0.26.0 | `app/metrics/prometheus_metrics.py` | Custom business metrics (`Counter`, `Histogram`) |
| `prometheus_fastapi_instrumentator` | 8.1.0 | `app/main.py` | Auto HTTP-level metrics + `/metrics` endpoint |

## Declared but not directly imported

- **`ruff`** — a CLI tool, not a library. Run via `ruff check .` locally and in
  `.github/workflows/ci.yml`, never imported in code.

## Transitive dependencies (grouped by what pulls them in)

The rest of `requirements.txt` exists because one of the packages above depends on it. This is a
one-level breakdown (immediate dependencies only) via `pip show <pkg>`:

| We chose | Which pulls in |
|---|---|
| `fastapi` | `starlette`, `pydantic`, `typing-inspection`, `annotated-doc` |
| `uvicorn[standard]` | `click`, `h11`, `watchfiles`, `websockets`, `httptools`, `python-dotenv`, `colorama` |
| `pydantic-settings` | `pydantic`, `python-dotenv`, `typing-inspection` |
| `chromadb` | `grpcio`, `httpx`, `numpy`, `onnxruntime`, `opentelemetry-{api,sdk,exporter-otlp-proto-grpc}`, `kubernetes`, `mmh3`, `orjson`, `pybase64`, `pypika`, `rich`, `typer`, `tokenizers`, `bcrypt`, `jsonschema`, `build` |
| `qdrant-client` | `grpcio`, `httpx`, `numpy`, `portalocker` (→ `pywin32` on Windows), `protobuf`, `urllib3` |
| `pinecone` | `httpx`, `msgspec`, `orjson` |
| `psycopg[binary,pool]` | `psycopg-binary`, `psycopg-pool`, `tzdata` |
| `sentence-transformers` | `torch`, `transformers`, `scikit-learn`, `scipy`, `numpy`, `huggingface-hub`, `tqdm` |
| `openai` | `anyio`, `distro`, `httpx`, `jiter`, `pydantic`, `sniffio` |
| `anthropic` | `anyio`, `distro`, `docstring-parser`, `httpx`, `jiter`, `pydantic`, `sniffio` |
| `prometheus-fastapi-instrumentator` | `prometheus-client`, `starlette` |

Notable multi-level chains worth knowing about explicitly:

- `sentence-transformers` → `transformers` → `tokenizers`, `huggingface-hub` — this is the heaviest
  branch in the tree (PyTorch itself is the single largest install).
- `chromadb` → `kubernetes` — Chroma's client supports connecting to Kubernetes-deployed distributed
  Chroma instances. We only use `chromadb.PersistentClient` (local/embedded), so this code path never
  runs; it's just present because pip installs a package's full declared dependency set, not only the
  parts your code happens to exercise.
- `chromadb` → `onnxruntime` — used by Chroma's optional built-in embedding functions. We don't use
  those either (we call `sentence-transformers` ourselves), so this is also unused at runtime.

## Why this split matters

If you're skimming this project: the **"directly used"** table is the real signal — it's the exact
set of libraries this codebase's logic depends on, and where. The **transitive** table exists so
nothing in `requirements.txt` is a mystery, but none of those packages were a deliberate choice on
their own — they came along for the ride with the ~19 that were.
