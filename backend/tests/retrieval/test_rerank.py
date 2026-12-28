from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock, patch
from uuid import UUID

import httpx
import pytest

from app.config import settings
from app.database.models import DocumentChunk, SourceDocument
from app.retrieval.rerank import rerank_passages
from app.retrieval.retriever import DocumentRetriever
from app.retrieval.types import RankedChunkHit
from scripts.eval_rerank import _recall_at_k, _reciprocal_rank

ID_A = UUID("00000000-0000-0000-0000-000000000001")
ID_B = UUID("00000000-0000-0000-0000-000000000002")
ID_C = UUID("00000000-0000-0000-0000-000000000003")
DOC_ID = UUID("00000000-0000-0000-0000-000000000100")


def _document() -> SourceDocument:
    return SourceDocument(
        id=DOC_ID,
        ticker="AAPL",
        cik="0000320193",
        company_name="Apple Inc.",
        form="10-K",
        filing_date=date(2024, 10, 31),
        fiscal_year=2024,
        accession_number="0000320193-24-000123",
        primary_document="aapl-10k.htm",
        source_url="https://example.com/aapl",
    )


def _chunk(chunk_id: UUID, *, chunk_index: int, text: str) -> DocumentChunk:
    document = _document()
    return DocumentChunk(
        id=chunk_id,
        document_id=document.id,
        chunk_index=chunk_index,
        page="42",
        section="Item 1",
        text=text,
        chunk_metadata={},
        document=document,
    )


@patch("app.retrieval.rerank.httpx.post")
def test_rerank_passages_orders_by_score(mock_post: MagicMock) -> None:
    response = MagicMock()
    response.json.return_value = [
        {"index": 0, "score": 0.2},
        {"index": 1, "score": 0.9},
        {"index": 2, "score": 0.5},
    ]
    mock_post.return_value = response

    order = rerank_passages("query", ["a", "b", "c"])

    assert order == [1, 2, 0]
    response.raise_for_status.assert_called_once()
    _, kwargs = mock_post.call_args
    assert kwargs["json"] == {"query": "query", "texts": ["a", "b", "c"]}


@patch("app.retrieval.rerank.httpx.post")
def test_rerank_passages_skips_empty_input(mock_post: MagicMock) -> None:
    assert rerank_passages("query", []) == []
    mock_post.assert_not_called()


@patch("app.retrieval.rerank.httpx.post")
def test_rerank_passages_raises_when_service_unavailable(
    mock_post: MagicMock,
) -> None:
    mock_post.side_effect = httpx.ConnectError("connection refused")

    with pytest.raises(httpx.ConnectError):
        rerank_passages("query", ["a"])


@patch("app.retrieval.retriever.get_surrounding_chunks")
@patch("app.retrieval.retriever.get_chunks_by_ids")
@patch("app.retrieval.retriever.rerank_passages")
@patch("app.retrieval.retriever.full_text_search")
@patch("app.retrieval.retriever.semantic_search")
@patch("app.retrieval.retriever.extract_fts_keywords")
@patch("app.retrieval.retriever.embed_query")
def test_retriever_reranks_candidates_when_enabled(
    mock_embed_query: MagicMock,
    mock_extract_fts_keywords: MagicMock,
    mock_semantic_search: MagicMock,
    mock_full_text_search: MagicMock,
    mock_rerank_passages: MagicMock,
    mock_get_chunks_by_ids: MagicMock,
    mock_get_surrounding_chunks: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "rerank_enabled", True)
    monkeypatch.setattr(settings, "rerank_candidate_k", 3)

    mock_embed_query.return_value = [0.1] * 3
    mock_extract_fts_keywords.return_value = "revenue mix"
    mock_semantic_search.return_value = [
        RankedChunkHit(chunk_id=ID_A, rank=1, score=0.9),
        RankedChunkHit(chunk_id=ID_B, rank=2, score=0.8),
    ]
    mock_full_text_search.return_value = [
        RankedChunkHit(chunk_id=ID_B, rank=1, score=0.7),
        RankedChunkHit(chunk_id=ID_C, rank=2, score=0.6),
    ]
    # RRF order is [B, A, C]; rerank lifts C to the front.
    mock_rerank_passages.return_value = [2, 0, 1]
    mock_get_chunks_by_ids.return_value = {
        ID_A: _chunk(ID_A, chunk_index=1, text="alpha"),
        ID_B: _chunk(ID_B, chunk_index=2, text="beta"),
        ID_C: _chunk(ID_C, chunk_index=3, text="gamma"),
    }
    mock_get_surrounding_chunks.return_value = []

    passages = DocumentRetriever().search(
        "revenue mix",
        top_k=1,
        candidate_k=50,
        session=MagicMock(),
    )

    assert [p.chunk_id for p in passages] == [ID_C]
    mock_rerank_passages.assert_called_once_with("revenue mix", ["beta", "alpha", "gamma"])
    reranked_ids = mock_get_chunks_by_ids.call_args.args[1]
    assert reranked_ids == [ID_B, ID_A, ID_C]


@patch("app.retrieval.retriever.get_surrounding_chunks")
@patch("app.retrieval.retriever.get_chunks_by_ids")
@patch("app.retrieval.retriever.rerank_passages")
@patch("app.retrieval.retriever.full_text_search")
@patch("app.retrieval.retriever.semantic_search")
@patch("app.retrieval.retriever.extract_fts_keywords")
@patch("app.retrieval.retriever.embed_query")
def test_retriever_skips_rerank_when_disabled(
    mock_embed_query: MagicMock,
    mock_extract_fts_keywords: MagicMock,
    mock_semantic_search: MagicMock,
    mock_full_text_search: MagicMock,
    mock_rerank_passages: MagicMock,
    mock_get_chunks_by_ids: MagicMock,
    mock_get_surrounding_chunks: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "rerank_enabled", False)

    mock_embed_query.return_value = [0.1] * 3
    mock_extract_fts_keywords.return_value = "revenue mix"
    mock_semantic_search.return_value = [
        RankedChunkHit(chunk_id=ID_A, rank=1, score=0.9),
        RankedChunkHit(chunk_id=ID_B, rank=2, score=0.8),
    ]
    mock_full_text_search.return_value = [
        RankedChunkHit(chunk_id=ID_B, rank=1, score=0.7),
        RankedChunkHit(chunk_id=ID_C, rank=2, score=0.6),
    ]
    mock_get_chunks_by_ids.return_value = {
        ID_B: _chunk(ID_B, chunk_index=2, text="beta"),
    }
    mock_get_surrounding_chunks.return_value = []

    passages = DocumentRetriever().search(
        "revenue mix",
        top_k=1,
        candidate_k=50,
        session=MagicMock(),
    )

    assert [p.chunk_id for p in passages] == [ID_B]
    mock_rerank_passages.assert_not_called()


def test_recall_at_k_counts_relevant_within_top_k() -> None:
    ranked = ["a", "b", "c", "d"]
    assert _recall_at_k(ranked, {"c", "d"}, 2) == 0.0
    assert _recall_at_k(ranked, {"c", "d"}, 3) == 0.5
    assert _recall_at_k(ranked, {"c", "d"}, 4) == 1.0
    assert _recall_at_k(ranked, set(), 4) == 0.0


def test_reciprocal_rank_rewards_higher_positions() -> None:
    assert _reciprocal_rank(["a", "b", "c"], {"b"}, 3) == 0.5
    assert _reciprocal_rank(["a", "b", "c"], {"c"}, 1) == 0.0
    assert _reciprocal_rank(["a", "b", "c"], {"a"}, 1) == 1.0
