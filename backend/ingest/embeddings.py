"""OpenAI embedding generation for document chunks."""

from __future__ import annotations

from collections.abc import Callable

from openai import OpenAI

from app.config import settings

EMBED_BATCH_SIZE = 100


def _client() -> OpenAI:
    return OpenAI(api_key=settings.embedding_api_key, base_url=settings.embedding_base_url)


def embed_texts(
    texts: list[str],
    *,
    batch_size: int = EMBED_BATCH_SIZE,
    on_batch_done: Callable[[int, int], None] | None = None,
) -> list[list[float]]:
    if not texts:
        return []

    expected_dims = settings.embedding_dimensions
    vectors: list[list[float]] = []

    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        response = _client().embeddings.create(
            input=batch,
            model=settings.embedding_model,
        )
        ordered = sorted(response.data, key=lambda item: item.index)
        for item in ordered:
            embedding = item.embedding
            if len(embedding) != expected_dims:
                raise ValueError(
                    f"Expected embedding dimension {expected_dims}, got {len(embedding)}"
                )
            vectors.append(embedding)
        if on_batch_done is not None:
            on_batch_done(min(start + batch_size, len(texts)), len(texts))

    return vectors
