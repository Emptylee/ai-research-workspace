"""Cross-encoder reranking through a local text-embeddings-inference (TEI) service."""

from __future__ import annotations

import httpx

from app.config import settings

_TIMEOUT_SECONDS = 60.0


def rerank_passages(query: str, texts: list[str]) -> list[int]:
    """Order candidate ``texts`` most-relevant-first for ``query``.

    Returns indices into ``texts``. TEI serves a single model, so no model name
    is sent per request. A dead or unreachable service raises instead of falling
    back to the incoming order -- a silent fallback would hide a broken config.
    """
    if not texts:
        return []

    url = f"{settings.rerank_base_url.rstrip('/')}/rerank"
    response = httpx.post(
        url,
        json={"query": query, "texts": texts},
        timeout=_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    results = response.json()
    ranked = sorted(results, key=lambda item: item["score"], reverse=True)
    return [int(item["index"]) for item in ranked]
