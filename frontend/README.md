# Frontend

React SPA (Vite + TypeScript) for AI Research WorkSpace — the chat UI, thread sidebar, streamed answers, and citation viewer.

## Setup

From `frontend/`:

```bash
cp .env.example .env
pnpm install
```

`pnpm` only — the lockfile is `pnpm-lock.yaml`. Do not use `npm install` or `yarn`.

## Run

```bash
pnpm dev      # Vite dev server on http://localhost:5173
pnpm build    # type-check (tsc -b) + production build to dist/
pnpm preview  # serve the production build locally
pnpm lint     # ESLint
```

The app talks to the backend at `VITE_API_BASE_URL` (default `http://localhost:8000`), read once through [src/lib/env.ts](src/lib/env.ts).

## Stack notes

- **Tailwind CSS** for styling; global theme tokens live in [src/index.css](src/index.css).
- **shadcn/ui** primitives under [src/components/ui/](src/components/ui) — add more with `pnpm dlx shadcn@latest add <name>`.
- **React Router** for routing; `@/*` is an alias for `src/*`.
- Markdown answers render with `react-markdown` + `shiki`.

## Testing

There is no frontend test suite by design. Correctness is verified in the browser plus `pnpm build` (type-check) and `pnpm lint`.

## Conventions

See [AGENTS.md](AGENTS.md) for frontend-specific rules (dependency policy, styling, env access).
