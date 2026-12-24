"""FastAPI routes for chat threads and stubbed streaming."""

from __future__ import annotations

import contextlib
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.documents import invalidate_document_list_cache
from app.auth.dependencies import CurrentUser, get_current_user
from app.chat.messages import extract_last_user_message
from app.chat.orchestrator import run_turn
from app.database.chats import (
    create_thread_local,
    delete_thread_local,
    list_threads_local,
    load_messages_local,
    require_thread_access_local,
)
from app.database.documents import get_chunk_context
from app.database.models import DocumentChunk, SourceDocument
from app.database.session import get_session
from app.retrieval.retriever import DocumentRetriever
from app.schemas.chat import (
    CitationContextChunk,
    CitationContextResponse,
    CitationContextTable,
    CreateThreadRequest,
    MessageHistoryResponse,
    StreamRequest,
    ThreadListResponse,
    ThreadResponse,
)

router = APIRouter(prefix="/chat", tags=["chat"])


def delete_local_document(document_id: uuid.UUID) -> None:
    with get_session() as session:
        document = session.get(SourceDocument, document_id)
        if document is not None:
            source_url = document.source_url
            if source_url.startswith("local://"):
                raw_path = source_url.removeprefix("local://")
                file_path = Path(raw_path)
                if file_path.is_file():
                    file_path.unlink()
                document_dir = file_path.parent
                if document_dir.exists():
                    with contextlib.suppress(OSError):
                        document_dir.rmdir()
            session.delete(document)
            session.commit()


def _chunk_role(
    chunk: DocumentChunk,
    anchor: DocumentChunk,
) -> Literal["previous", "anchor", "next"]:
    if chunk.id == anchor.id:
        return "anchor"
    if chunk.chunk_index < anchor.chunk_index:
        return "previous"
    return "next"


def citation_context_response(
    chunks: list[DocumentChunk],
    *,
    anchor_chunk_id: uuid.UUID,
) -> CitationContextResponse:
    anchor = next(chunk for chunk in chunks if chunk.id == anchor_chunk_id)
    document = anchor.document
    return CitationContextResponse(
        anchor_chunk_id=anchor.id,
        document_id=anchor.document_id,
        ticker=document.ticker,
        company_name=document.company_name,
        form=document.form,
        filing_date=document.filing_date,
        source_url=document.source_url,
        table=_table_context_from_chunk(anchor),
        chunks=[
            CitationContextChunk(
                chunk_id=chunk.id,
                chunk_index=chunk.chunk_index,
                role=_chunk_role(chunk, anchor),
                text=chunk.text,
                page=chunk.page,
                section=chunk.section,
            )
            for chunk in chunks
        ],
    )


def _table_context_from_chunk(chunk: DocumentChunk) -> CitationContextTable | None:
    metadata = chunk.chunk_metadata or {}
    if metadata.get("chunk_kind") != "table_row":
        return None
    table_data = metadata.get("table")
    if not isinstance(table_data, dict):
        return None
    return CitationContextTable(
        table_index=table_data["table_index"],
        title=table_data.get("title"),
        units=table_data.get("units"),
        markdown=table_data["markdown"],
        table_data=table_data,
    )


def load_citation_context(
    chunk_id: uuid.UUID,
    radius: int,
) -> CitationContextResponse | None:
    with get_session() as session:
        chunks = get_chunk_context(session, chunk_id, radius)
        if chunks is None:
            return None
        return citation_context_response(chunks, anchor_chunk_id=chunk_id)


@router.get("/threads")
async def get_threads(
    user: CurrentUser = Depends(get_current_user),
) -> ThreadListResponse:
    threads = await run_in_threadpool(list_threads_local, user)
    return ThreadListResponse(threads=threads)


@router.post("/threads")
async def post_thread(
    body: CreateThreadRequest,
    user: CurrentUser = Depends(get_current_user),
) -> ThreadResponse:
    return await run_in_threadpool(
        create_thread_local,
        user,
        title=body.title,
        document_id=body.document_id,
    )


@router.get("/threads/{thread_id}/messages")
async def get_thread_messages(
    thread_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
) -> MessageHistoryResponse:
    await run_in_threadpool(require_thread_access_local, thread_id, user)
    messages = await run_in_threadpool(load_messages_local, thread_id)
    return MessageHistoryResponse(messages=messages)


@router.get("/citations/{chunk_id}/context")
async def get_citation_context(
    chunk_id: uuid.UUID,
    radius: int = Query(default=1, ge=0, le=3),
    thread_id: uuid.UUID | None = Query(default=None, alias="threadId"),
    user: CurrentUser = Depends(get_current_user),
) -> CitationContextResponse:
    context = await run_in_threadpool(load_citation_context, chunk_id, radius)
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Citation chunk not found",
        )
    if thread_id is not None:
        thread = await run_in_threadpool(require_thread_access_local, thread_id, user)
        if thread.document_id is not None and context.document_id != thread.document_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Citation is outside this document",
            )
    return context


@router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_thread_route(
    thread_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
) -> None:
    thread = await run_in_threadpool(require_thread_access_local, thread_id, user)
    await run_in_threadpool(delete_thread_local, thread_id)
    if thread.document_id is not None:
        await run_in_threadpool(delete_local_document, thread.document_id)
    invalidate_document_list_cache()


@router.post("/stream")
async def post_stream(
    body: StreamRequest,
    user: CurrentUser = Depends(get_current_user),
) -> StreamingResponse:
    thread = await run_in_threadpool(require_thread_access_local, body.thread_id, user)
    user_message = extract_last_user_message(body.messages)

    retriever = DocumentRetriever()
    return StreamingResponse(
        run_turn(
            thread_id=body.thread_id,
            user=user,
            user_message=user_message,
            thread_title=thread.title,
            retriever=retriever,
            thread_document_id=thread.document_id,
            history_messages=body.messages,
        ),
        media_type="text/event-stream",
    )
