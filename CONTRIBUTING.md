# Contributing

Thanks for your interest in AI Research WorkSpace. This guide covers how to set up, test, and submit changes.

## Before you start

- Read [AGENTS.md](AGENTS.md). It is the source of truth for the stack, dependency policy, and code style.
- The stack is locked: FastAPI + Postgres/`pgvector` backend, Vite + React + TypeScript frontend. Don't propose alternatives without a stated reason.
- **Default to writing it yourself.** Reach for a library only when the alternative would be non-trivial, error-prone, or a reinvention of a standard. Every dependency is a liability.

## Development setup

The quickest path is the Quickstart in [README.md](README.md) (`./scripts/start.sh` or `docker compose up -d --build`).

To run a component directly on your host:

- Backend: [backend/README.md](backend/README.md)
- Frontend: [frontend/README.md](frontend/README.md)

## Before opening a pull request

Run the same checks CI runs.

Backend (from `backend/`):

```bash
uv sync
uv run ruff check .
uv run pytest -m "not integration"
```

Frontend (from `frontend/`):

```bash
pnpm install
pnpm lint
pnpm build
```

## Guidelines

- **Small, focused changes.** One concern per pull request.
- **Test what you change.** The fast suite (`pytest -m "not integration"`) must stay green and hit no network and no database.
- **Integration tests** must be marked `@pytest.mark.integration` and may require live API keys.
- **No new dependencies without justification.** Explain in the PR what the dependency does that can't be written in under ~30 lines.
- **Don't break the grounding contract.** The prompt and citation validation are the product; changes to answers must keep them citable and fail-closed.
- **Match existing conventions.** Small, obvious functions; no premature abstraction; comments explain *why*, not *what*.

## Reporting bugs and requesting features

Use the issue templates. For security issues, see [SECURITY.md](SECURITY.md) instead of opening a public issue.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
