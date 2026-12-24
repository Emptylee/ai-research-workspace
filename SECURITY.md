# Security Policy

## Scope

AI Research WorkSpace is a self-hosted, single-user document-QA app. **Authentication is intentionally disabled** — the backend resolves every request to a fixed demo identity. Run it on a trusted network or behind your own auth proxy; do not expose it directly to the public internet.

Secrets (`DEEPSEEK_API_KEY`, `EMBEDDING_API_KEY`, database credentials) are read from the environment via `app.config.settings`. Never commit a populated `.env`.

## Supported versions

Only the latest `main` is supported. Fixes are made on `main`.

## Reporting a vulnerability

Please **do not** open a public issue for undisclosed vulnerabilities. Instead, report privately:

1. Go to the repository's **Security** tab and use **Report a vulnerability** (GitHub private vulnerability reporting).
2. Include: what you found, steps to reproduce, the affected component, and the impact.
3. If you cannot use GitHub private reporting, contact a maintainer directly and ask for a private channel.

We aim to acknowledge reports promptly and will coordinate a fix and disclosure timeline with you.

## Out of scope

- Missing authentication / authorization — this is a documented design decision, not a vulnerability (see **Scope** above).
- Vulnerabilities that require an already-compromised host or credentials.
- Issues in third-party dependencies (report those upstream).
