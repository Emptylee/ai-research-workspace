# AI Research WorkSpace

A self-hosted RAG workspace for your own documents. Upload files, ask questions in plain language, and get answers grounded in your sources with inline citations back to the passages they came from.

It runs entirely on your machine with Docker Compose. The only external accounts you need are LLM and embedding API keys.

## How it works

1. You upload a document (PDF, Markdown, or plain text).
2. The backend extracts the text, splits it into chunks, and stores embeddings in Postgres via `pgvector`.
3. When you ask a question, retrieval runs two searches in parallel — semantic (vector) and keyword (Postgres full-text) — fuses the ranked lists with Reciprocal Rank Fusion, and optionally reorders the top candidates with a local cross-encoder reranker.
4. An LLM agent answers using only the retrieved passages and attaches a citation to each claim.

## Highlights

- **Answers you can verify, not just read.** Every claim carries an inline `[n]` marker that resolves to a citation with the exact source excerpt, and — because that citation points at a retrieved passage — the filing's ticker, form, fiscal year, and page. A response contains no unsourced text.
- **Fail-closed grounding verification.** Before an answer is streamed or saved, [grounding/validator.py](backend/app/grounding/validator.py) checks that every `[n]` matches a citation, that each cited chunk was actually retrieved during that turn, and that every excerpt is copied verbatim from the source — then asks an LLM judge whether each claim is genuinely supported by its passage. Anything that fails surfaces as an error, never as a quietly wrong answer. When the corpus cannot support a question, the agent returns `insufficient_evidence` instead of guessing.
- **Hybrid retrieval fused with RRF.** Semantic (`pgvector`) and keyword (Postgres full-text) search run in parallel on separate connections and are merged with Reciprocal Rank Fusion, with the keyword terms distilled by a small LLM. See [retrieval/README.md](backend/app/retrieval/README.md).
- **Agentic retrieval under a citation allowlist.** A [PydanticAI](https://ai.pydantic.dev/) agent drives four tools — `search_filings`, `read_chunks`, `read_chunk`, `read_surrounding_chunks` — with filters for ticker, form, and fiscal year. Every passage it touches is registered for the turn, and only registered chunks may be cited.
- **Local cross-encoder reranking, off by default.** Hybrid search hands a candidate pool to a self-hosted [TEI](https://github.com/huggingface/text-embeddings-inference) service running `BAAI/bge-reranker-v2-m3`, which re-scores and reorders it before the agent sees it. The model runs on your machine and no query text leaves it. Enable with one env var (`RERANK_ENABLED=true`); see [retrieval/README.md](backend/app/retrieval/README.md#reranking-optional).
- **Retrieval evaluation built in.** [backend/scripts/eval_rerank.py](backend/scripts/eval_rerank.py) runs a bundled corpus and ground-truth questions through retrieval, scores `recall@1`, `recall@k`, and `MRR`, and prints a before/after table — so retrieval changes are justified with numbers instead of vibes. On the bundled set, reranking lifts `recall@1` from 0.83 to 1.00 and `MRR` from 0.90 to 1.00. The harness doubles as a template for evaluating any future retrieval change.
- **Streamed, staged UX.** The backend streams each turn over SSE and reports the pipeline as it runs (`analyzing → verifying citations → streaming`); uploads are ingested in the background with stage/status tracking, and threads, messages, and citations are persisted.
- **Self-hosted and provider-agnostic.** The app, database, and reranker are all local containers under Docker Compose. Only the chat LLM and embeddings call out to an API, and both are OpenAI-compatible — point them at DeepSeek, SiliconFlow, or your own endpoint.

## Quickstart

Requirements: [Docker](https://docs.docker.com/get-docker/) (Docker Desktop or OrbStack) and `curl`.

```bash
cp .env.example .env
# edit .env and set DEEPSEEK_API_KEY and EMBEDDING_API_KEY
./scripts/start.sh
```

`start.sh` checks that Docker is running, creates `.env` from `.env.example` if needed, builds and starts the services, and waits for the backend health check.

Or run Compose directly:

```bash
cp .env.example .env
docker compose up -d --build
```

Then open:

- Frontend: <http://localhost:5173>
- Backend health: <http://localhost:8000/health>
- API docs: <http://localhost:8000/docs>

## Optional: turn on local reranking

Reranking is off by default. Start the reranker service, then flip the switch in `.env`:

```bash
docker compose --profile rerank up -d rerank   # pulls the TEI image and downloads BAAI/bge-reranker-v2-m3 (~2.3GB) on first run
# set RERANK_ENABLED=true in .env, then restart the backend
```

To check whether it actually helps, run the bundled evaluation and compare the before/after table:

```bash
cd backend && uv run python -m scripts.eval_rerank
```

## Configuration

All configuration lives in `.env` at the repository root — see [.env.example](.env.example). The backend reads it through a single settings module ([backend/app/config.py](backend/app/config.py)); the frontend reads `VITE_API_BASE_URL` through [frontend/src/lib/env.ts](frontend/src/lib/env.ts).

| Variable | Purpose |
| --- | --- |
| `DEEPSEEK_API_KEY` | Chat + keyword-extraction LLM (required) |
| `EMBEDDING_API_KEY` | Embedding provider key (required) |
| `POSTGRES_*` | Local Postgres credentials and port |
| `VITE_API_BASE_URL` | URL the browser uses to reach the backend |
| `ALLOWED_ORIGINS` | CORS allow-list for the backend |
| `RERANK_*` | Optional local cross-encoder reranking — off by default (`RERANK_ENABLED=false`) |

## Repo layout

```text
AI-research-workspace/
├── AGENTS.md          # conventions for coding agents
├── README.md          # this file
├── data/              # local upload storage (contents gitignored)
├── backend/           # FastAPI service (see backend/README.md)
├── frontend/          # React SPA (see frontend/README.md)
├── scripts/start.sh   # one-command local startup
└── docker-compose.yml
```

## Development

The default workflow is Docker Compose: edit files on the host and rebuild/restart the affected service. To run the backend or frontend directly on your host without Docker, see [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

To deploy on Railway, run the same two services (backend + frontend) plus a Postgres database with the `pgvector` extension, and mount a volume at `LOCAL_UPLOAD_DIR` so uploaded files survive redeploys. Reranking is optional there too — add a TEI service and point `RERANK_BASE_URL` at it.

## License

MIT — see [LICENSE](LICENSE).
