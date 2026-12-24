# AI Research WorkSpace

A self-hosted RAG workspace for your own documents. Upload files, ask questions in plain language, and get answers grounded in your sources with inline citations back to the passages they came from.

It runs entirely on your machine with Docker Compose. The only external accounts you need are LLM and embedding API keys.

## How it works

1. You upload a document (PDF, Markdown, or plain text).
2. The backend extracts the text, splits it into chunks, and stores embeddings in Postgres via `pgvector`.
3. When you ask a question, retrieval runs two searches in parallel — semantic (vector) and keyword (Postgres full-text) — and fuses the ranked lists with Reciprocal Rank Fusion.
4. An LLM agent answers using only the retrieved passages and attaches a citation to each claim.

## Stack

| Layer | Choice |
| --- | --- |
| Backend | Python + FastAPI |
| Frontend | Vite + React SPA + TypeScript |
| Database | PostgreSQL + `pgvector` (local, via Docker) |
| Migrations | SQLAlchemy models + Alembic |
| Retrieval | `pgvector` semantic + Postgres full-text, fused with RRF |
| Chat LLM | DeepSeek (`deepseek-chat`) |
| Embeddings | SiliconFlow `BAAI/bge-m3` (1024-dim) |
| Auth | None — single local user (demo identity) |
| Serving | Caddy (frontend static files) + uvicorn (backend) |

> **Auth is intentionally disabled.** Every request is treated as the same local user. Do not expose this app to the public internet as-is.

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

## Configuration

All configuration lives in `.env` at the repository root — see [.env.example](.env.example). The backend reads it through a single settings module ([backend/app/config.py](backend/app/config.py)); the frontend reads `VITE_API_BASE_URL` through [frontend/src/lib/env.ts](frontend/src/lib/env.ts).

| Variable | Purpose |
| --- | --- |
| `DEEPSEEK_API_KEY` | Chat + keyword-extraction LLM (required) |
| `EMBEDDING_API_KEY` | Embedding provider key (required) |
| `POSTGRES_*` | Local Postgres credentials and port |
| `VITE_API_BASE_URL` | URL the browser uses to reach the backend |
| `ALLOWED_ORIGINS` | CORS allow-list for the backend |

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

To deploy on Railway, run the same two services (backend + frontend) plus a Postgres database with the `pgvector` extension, and mount a volume at `LOCAL_UPLOAD_DIR` so uploaded files survive redeploys.

## License

MIT — see [LICENSE](LICENSE).
