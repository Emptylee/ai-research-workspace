"""Chat thread and message persistence."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select

from app.auth.dependencies import CurrentUser
from app.chat.messages import (
    DEFAULT_THREAD_TITLE,
    row_to_ui_message,
    title_from_user_message,
    ui_message_to_insert,
)
from app.database.models import (
    ChatMessage,
    ChatThread,
    MessageCitation,
    MessageRole,
    User,
)
from app.database.session import get_session
from app.schemas.chat import (
    CitationPart,
    CitationPayload,
    ThreadResponse,
    UIMessage,
)


@dataclass(frozen=True, slots=True)
class ThreadRow:
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    document_id: uuid.UUID | None = None


def ensure_local_user(user: CurrentUser) -> None:
    with get_session() as session:
        existing = session.get(User, user.id)
        if existing is None:
            session.add(User(id=user.id, email=user.email))
        else:
            existing.email = user.email
        session.commit()


def require_thread_access_local(
    thread_id: uuid.UUID,
    user: CurrentUser,
) -> ThreadRow:
    with get_session() as session:
        thread = session.get(ChatThread, thread_id)
        if thread is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Thread not found",
            )
        if thread.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden",
            )
        return ThreadRow(
            id=thread.id,
            user_id=thread.user_id,
            title=thread.title,
            document_id=thread.document_id,
        )


def list_threads_local(user: CurrentUser) -> list[ThreadResponse]:
    with get_session() as session:
        threads = session.scalars(
            select(ChatThread)
            .where(ChatThread.user_id == user.id)
            .order_by(ChatThread.updated_at.desc())
        ).all()
        return [
            ThreadResponse(
                id=thread.id,
                title=thread.title,
                created_at=thread.created_at,
                updated_at=thread.updated_at,
            )
            for thread in threads
        ]


def create_thread_local(
    user: CurrentUser,
    *,
    title: str | None = None,
    document_id: uuid.UUID | None = None,
) -> ThreadResponse:
    ensure_local_user(user)
    with get_session() as session:
        thread = ChatThread(
            id=uuid.uuid4(),
            user_id=user.id,
            title=title or DEFAULT_THREAD_TITLE,
            document_id=document_id,
        )
        session.add(thread)
        session.commit()
        session.refresh(thread)
        return ThreadResponse(
            id=thread.id,
            title=thread.title,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
        )


def delete_thread_local(thread_id: uuid.UUID) -> None:
    with get_session() as session:
        thread = session.get(ChatThread, thread_id)
        if thread is not None:
            session.delete(thread)
            session.commit()


def load_messages_local(thread_id: uuid.UUID) -> list[UIMessage]:
    with get_session() as session:
        messages = session.scalars(
            select(ChatMessage)
            .where(ChatMessage.thread_id == thread_id)
            .order_by(ChatMessage.sequence)
        ).all()
        result = [row_to_ui_message(
            {
                "id": str(message.id),
                "role": message.role.value,
                "content": message.content,
                "parts": message.parts,
                "sequence": message.sequence,
            }
        ) for message in messages]

        assistant_ids = [
            message.id for message in result if message.role == "assistant" and message.id
        ]
        if not assistant_ids:
            return result

        citation_rows = session.scalars(
            select(MessageCitation)
            .where(MessageCitation.message_id.in_([uuid.UUID(value) for value in assistant_ids]))
            .order_by(MessageCitation.citation_index)
        ).all()
        citations_by_message: dict[str, list[MessageCitation]] = {}
        for citation in citation_rows:
            citations_by_message.setdefault(str(citation.message_id), []).append(citation)

        hydrated: list[UIMessage] = []
        for message in result:
            if message.role != "assistant" or message.id is None:
                hydrated.append(message)
                continue
            citations = citations_by_message.get(message.id, [])
            if not citations:
                hydrated.append(message)
                continue
            parts = list(message.parts)
            for citation in citations:
                if any(
                    isinstance(part, CitationPart)
                    and part.data.chunk_id == citation.chunk_id
                    for part in parts
                ):
                    continue
                parts.append(
                    CitationPart(
                        id=str(citation.chunk_id),
                        data=CitationPayload(
                            citation_index=citation.citation_index,
                            chunk_id=citation.chunk_id,
                            excerpt=citation.excerpt,
                            ticker=citation.ticker,
                            company_name=citation.company_name,
                            form=citation.form,
                            filing_date=citation.filing_date,
                            page=citation.page,
                            section=citation.section,
                        ),
                    )
                )
            hydrated.append(UIMessage(id=message.id, role=message.role, parts=parts))
        return hydrated


def append_grounded_turn_local(
    *,
    thread_id: uuid.UUID,
    user_message: UIMessage,
    assistant_message: UIMessage,
    thread_title: str,
) -> None:
    with get_session() as session:
        thread = session.get(ChatThread, thread_id)
        if thread is None:
            raise HTTPException(status_code=404, detail="Thread not found")

        last_sequence = session.scalar(
            select(ChatMessage.sequence)
            .where(ChatMessage.thread_id == thread_id)
            .order_by(ChatMessage.sequence.desc())
            .limit(1)
        )
        next_sequence = 0 if last_sequence is None else int(last_sequence) + 1

        user_row = ui_message_to_insert(
            user_message,
            thread_id=thread_id,
            sequence=next_sequence,
        )
        assistant_id = (
            uuid.UUID(assistant_message.id)
            if assistant_message.id
            else uuid.uuid4()
        )
        assistant_row = ui_message_to_insert(
            assistant_message,
            thread_id=thread_id,
            sequence=next_sequence + 1,
            message_id=assistant_id,
        )
        session.add(
            ChatMessage(
                id=uuid.UUID(str(user_row["id"])),
                thread_id=thread_id,
                role=MessageRole(user_row["role"]),
                content=user_row["content"],
                parts=user_row["parts"],
                sequence=user_row["sequence"],
            )
        )
        session.add(
            ChatMessage(
                id=assistant_id,
                thread_id=thread_id,
                role=MessageRole(assistant_row["role"]),
                content=assistant_row["content"],
                parts=assistant_row["parts"],
                sequence=assistant_row["sequence"],
            )
        )

        for citation in _citation_rows_from_message(assistant_message):
            session.add(
                MessageCitation(
                    id=uuid.UUID(str(citation["id"])),
                    message_id=uuid.UUID(str(citation["message_id"])),
                    chunk_id=citation["chunk_id"],
                    citation_index=citation["citation_index"],
                    excerpt=citation["excerpt"],
                    ticker=citation["ticker"],
                    company_name=citation["company_name"],
                    form=citation["form"],
                    filing_date=date.fromisoformat(citation["filing_date"]),
                    page=citation["page"],
                    section=citation["section"],
                )
            )

        if thread_title == DEFAULT_THREAD_TITLE:
            thread.title = title_from_user_message(user_message)
        thread.updated_at = datetime.now(UTC)
        session.commit()


def _citation_rows_from_message(
    assistant_message: UIMessage,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    message_id = assistant_message.id
    if message_id is None:
        return rows

    for part in assistant_message.parts:
        if not isinstance(part, CitationPart):
            continue
        data: CitationPayload = part.data
        rows.append(
            {
                "id": str(uuid.uuid4()),
                "message_id": message_id,
                "chunk_id": str(data.chunk_id),
                "citation_index": data.citation_index,
                "excerpt": data.excerpt,
                "ticker": data.ticker,
                "company_name": data.company_name,
                "form": data.form,
                "filing_date": data.filing_date.isoformat(),
                "page": data.page,
                "section": data.section,
            }
        )
    return rows
