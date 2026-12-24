# Backend

FastAPI service for AI Research WorkSpace. Python 3.12+, managed with [uv](https://docs.astral.sh/uv/).

It handles document ingestion, hybrid retrieval (`pgvector` + Postgres full-text, fused with RRF), and the cited-answer agent.

## Setup

From `backend/`:

```bash
cp .env.example .env   # fill in DATABASE_URL and provider keys
uv sync
```

A local Postgres with the `pgvector` extension is required. The easiest way is the Compose service from the repo root:

```bash
docker compose up -d postgres   # listens on localhost:5432
```

## Run

```bash
uv run uvicorn app.main:app --reload
```

- API: <http://127.0.0.1:8000>
- Health: <http://127.0.0.1:8000/health>
- Docs: <http://127.0.0.1:8000/docs>

Inside the Docker image, schema migrations run automatically on startup ([entrypoint.sh](entrypoint.sh) runs `alembic upgrade head` before `uvicorn`). When running on the host, apply them yourself:

```bash
uv run alembic upgrade head
```

## Day-to-day

| Task | Command |
| --- | --- |
| Install / update deps | `uv sync` |
| Add a dependency | `uv add <package>` |
| Lint | `uv run ruff check .` |
| Tests | `uv run pytest` |
| Skip integration tests | `uv run pytest -m "not integration"` |
| Migrations | `uv run alembic upgrade head` |

Test configuration (including `pythonpath`) lives in [pyproject.toml](pyproject.toml), so `uv run pytest` resolves the `app` package from this directory.

## Configuration

Env vars are read from `.env` through `app.config.settings` — never call `os.getenv` in app code. See [../.env.example](../.env.example) for the full list.
