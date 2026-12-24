from __future__ import annotations

import re
import time
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from docling.document_converter import DocumentConverter
from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import func, select

from app.auth.dependencies import (
    DEMO_USER_EMAIL,
    DEMO_USER_ID,
    CurrentUser,
)
from app.config import settings
from app.database.chats import create_thread_local, ensure_local_user
from app.database.models import (
    ChatThread,
    DocumentChunk,
    DocumentTask,
    SourceDocument,
)
from app.database.session import get_session
from ingest.embeddings import embed_texts

router = APIRouter(prefix="/documents", tags=["documents"])

_DOCUMENT_LIST_CACHE_TTL_SECONDS = 30
_document_list_cache: dict | None = None
_document_list_cache_expires_at = 0.0


def invalidate_document_list_cache() -> None:
    global _document_list_cache, _document_list_cache_expires_at
    _document_list_cache = None
    _document_list_cache_expires_at = 0.0


def _markdown_chunks(markdown: str, max_chars: int = 1800) -> list[str]:
    chunks: list[str] = []
    for section in re.split(r"(?m)(?=^#{1,6}\s)", markdown.strip()):
        section = section.strip()
        if not section:
            continue
        while len(section) > max_chars:
            split_at = section.rfind("\n\n", 0, max_chars)
            if split_at < max_chars // 2:
                split_at = section.rfind("\n", 0, max_chars)
            if split_at < max_chars // 2:
                split_at = max_chars
            chunks.append(section[:split_at].strip())
            section = section[split_at:].strip()
        if section:
            chunks.append(section)
    return [chunk for chunk in chunks if chunk]


def _decode_text(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return raw.decode("utf-16")
        except UnicodeDecodeError:
            try:
                return raw.decode("gb18030")
            except UnicodeDecodeError as exc:
                raise ValueError(
                    "The text file must be UTF-8, UTF-16, or GB18030 encoded."
                ) from exc


def _convert_pdf(raw: bytes) -> tuple[str, int]:
    with NamedTemporaryFile(suffix=".pdf", delete=False) as temporary:
        temporary.write(raw)
        temporary_path = Path(temporary.name)

    try:
        try:
            reader = PdfReader(str(temporary_path))
            page_count = len(reader.pages)
            if page_count > settings.document_pdf_max_pages:
                raise ValueError(
                    f"PDF exceeds the {settings.document_pdf_max_pages}-page limit."
                )
            extracted = "\n\n".join(
                page.extract_text() or "" for page in reader.pages
            ).strip()
            if len(extracted.strip()) >= 100:
                return extracted, page_count
        except ValueError:
            raise
        except PdfReadError:
            pass

        converted = DocumentConverter().convert(temporary_path)
        document = converted.document
        page_count = len(document.pages)
        if page_count > settings.document_pdf_max_pages:
            raise ValueError(
                f"PDF exceeds the {settings.document_pdf_max_pages}-page limit."
            )
        markdown = document.export_to_markdown().strip()
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not extract text from the PDF.") from exc
    finally:
        temporary_path.unlink(missing_ok=True)

    if not markdown:
        raise ValueError(
            "No extractable text was found. Scanned PDFs and OCR-only PDFs are not supported."
        )
    return markdown, page_count


def _normalize_document(
    filename: str,
    raw: bytes,
) -> tuple[str, str, int | None]:
    filename_lower = filename.lower()
    if filename_lower.endswith(".md"):
        markdown = _decode_text(raw)
        return markdown.strip(), "MARKDOWN", None
    if filename_lower.endswith(".txt"):
        markdown = _decode_text(raw)
        markdown = re.sub(r"[^\S\r\n]+", " ", markdown)
        markdown = re.sub(r"\n{3,}", "\n\n", markdown)
        return markdown.strip(), "TXT", None
    if filename_lower.endswith(".pdf"):
        markdown, page_count = _convert_pdf(raw)
        return markdown, "PDF", page_count
    if filename_lower.endswith((".html", ".htm")):
        html = _decode_text(raw)
        if not html.strip():
            raise ValueError("The HTML file contains no readable text.")
        with NamedTemporaryFile(
            suffix=Path(filename).suffix,
            delete=False,
        ) as temporary:
            temporary.write(raw)
            temporary_path = Path(temporary.name)
        try:
            document = DocumentConverter().convert(temporary_path).document
            markdown = document.export_to_markdown().strip()
        except Exception as exc:
            raise ValueError("Could not convert the HTML document.") from exc
        finally:
            temporary_path.unlink(missing_ok=True)
        if not markdown:
            raise ValueError("The HTML file contains no extractable text.")
        return markdown, "HTML", None
    raise ValueError(
        "Only Markdown (.md), PDF (.pdf), TXT (.txt), and HTML (.html/.htm) files are supported."
    )


def _ingest_document(
    filename: str,
    markdown: str,
    document_form: str,
    page_count: int | None,
    on_progress=None,
) -> tuple[SourceDocument, int]:
    if len(markdown) > settings.document_extracted_text_max_chars:
        raise ValueError(
            "Extracted text exceeds "
            f"{settings.document_extracted_text_max_chars:,} characters."
        )

    chunks = _markdown_chunks(markdown)
    if not chunks:
        raise ValueError("The Markdown file contains no readable text.")

    if on_progress is not None:
        on_progress(55, "splitting", "文本拆分完成，正在生成向量")
    vectors = embed_texts(
        chunks,
        on_batch_done=lambda completed, total: (
            on_progress(
                55 + int(completed * 20 / max(total, 1)),
                "embedding",
                f"正在生成向量 ({completed}/{total})",
            )
            if on_progress is not None
            else None
        ),
    )
    document_id = uuid.uuid4()
    accession_number = f"LOCAL-{uuid.uuid4().hex[:16]}"
    today = date.today()

    with get_session() as session:
        document = SourceDocument(
            id=document_id,
            ticker="LOCAL",
            cik="LOCAL",
            company_name="Local upload",
            form=document_form,
            filing_date=today,
            accession_number=accession_number,
            primary_document=filename,
            source_url=f"local://{filename}",
            markdown_content=markdown,
        )
        session.add(document)
        session.flush()
        for index, (text, embedding) in enumerate(
            zip(chunks, vectors, strict=True),
        ):
            session.add(
                DocumentChunk(
                    document_id=document_id,
                    chunk_index=index,
                    text=text,
                    embedding=embedding,
                    token_count=len(text.split()),
                    chunk_metadata={
                        "chunk_kind": "narrative",
                        "filename": filename,
                        "source": "local-markdown",
                        "ticker": "LOCAL",
                        "company_name": "Local upload",
                        "form": document_form,
                        "filing_date": today.isoformat(),
                        "accession_number": accession_number,
                        "primary_document": filename,
                        "source_url": f"local://{filename}",
                        "page_count": page_count,
                    },
                )
            )
        session.commit()
        session.refresh(document)
    return document, len(chunks)


def _update_document_task(
    task_id: uuid.UUID,
    *,
    status_value: str,
    progress: int,
    stage: str,
    message: str,
    error: str | None = None,
    document_id: uuid.UUID | None = None,
    thread_id: uuid.UUID | None = None,
) -> None:
    with get_session() as session:
        task = session.get(DocumentTask, task_id)
        if task is None:
            return
        task.status = status_value
        task.progress = progress
        task.stage = stage
        task.message = message
        task.error = error
        if document_id is not None:
            task.document_id = document_id
        if thread_id is not None:
            task.thread_id = thread_id
        if status_value in {"completed", "failed"}:
            task.finished_at = datetime.now(UTC)
        session.commit()


def _move_uploaded_file(
    *,
    temp_path: Path,
    filename: str,
    document_id: uuid.UUID,
) -> str:
    upload_root = Path(settings.local_upload_dir)
    document_dir = upload_root / str(document_id)
    document_dir.mkdir(parents=True, exist_ok=True)
    safe_filename = Path(filename).name
    target_path = document_dir / safe_filename
    temp_path.replace(target_path)
    relative_path = target_path.as_posix()

    with get_session() as session:
        document = session.get(SourceDocument, document_id)
        if document is not None:
            document.source_url = f"local://{relative_path}"
            chunks = session.scalars(
                select(DocumentChunk).where(DocumentChunk.document_id == document_id)
            ).all()
            for chunk in chunks:
                metadata = dict(chunk.chunk_metadata)
                metadata["source_url"] = document.source_url
                chunk.chunk_metadata = metadata
            session.commit()

    return relative_path


async def _process_document_upload(
    task_id: uuid.UUID,
    filename: str,
    temp_file_path: str,
) -> None:
    temp_path = Path(temp_file_path)
    try:
        raw = await run_in_threadpool(temp_path.read_bytes)
        _update_document_task(
            task_id,
            status_value="processing",
            progress=15,
            stage="normalizing",
            message="正在解析文档内容",
        )
        markdown, document_form, page_count = await run_in_threadpool(
            _normalize_document,
            filename,
            raw,
        )
        _update_document_task(
            task_id,
            status_value="processing",
            progress=35,
            stage="chunking",
            message="正在拆分文本",
        )

        def update_ingest_progress(
            progress: int,
            stage: str,
            message: str,
        ) -> None:
            _update_document_task(
                task_id,
                status_value="processing",
                progress=progress,
                stage=stage,
                message=message,
            )

        document, _chunk_count = await run_in_threadpool(
            _ingest_document,
            filename,
            markdown,
            document_form,
            page_count,
            update_ingest_progress,
        )
        await run_in_threadpool(
            _move_uploaded_file,
            temp_path=temp_path,
            filename=filename,
            document_id=document.id,
        )
        _update_document_task(
            task_id,
            status_value="processing",
            progress=85,
            stage="thread",
            message="正在创建聊天",
            document_id=document.id,
        )

        await run_in_threadpool(
            ensure_local_user,
            CurrentUser(id=DEMO_USER_ID, email=DEMO_USER_EMAIL),
        )
        thread = await run_in_threadpool(
            create_thread_local,
            CurrentUser(id=DEMO_USER_ID, email=DEMO_USER_EMAIL),
            title=filename,
            document_id=document.id,
        )
        invalidate_document_list_cache()
        _update_document_task(
            task_id,
            status_value="completed",
            progress=100,
            stage="completed",
            message="处理完成",
            document_id=document.id,
            thread_id=thread.id,
        )
    except Exception as exc:
        _update_document_task(
            task_id,
            status_value="failed",
            progress=100,
            stage="failed",
            message="处理失败",
            error=str(exc),
        )
    finally:
        temp_path.unlink(missing_ok=True)


@router.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
) -> dict:
    filename = file.filename or "upload.md"
    if not filename.lower().endswith((".md", ".pdf", ".txt", ".html", ".htm")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only Markdown (.md), PDF (.pdf), TXT (.txt), and HTML (.html/.htm) files are supported.",
        )
    raw = await file.read()
    if len(raw) > settings.document_upload_max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File exceeds the {settings.document_upload_max_bytes // (1024 * 1024)} MB limit.",
        )

    task_id = uuid.uuid4()
    with NamedTemporaryFile(
        suffix=Path(filename).suffix,
        delete=False,
    ) as temp_file:
        temp_file.write(raw)

    with get_session() as session:
        session.add(
            DocumentTask(
                id=task_id,
                filename=filename,
                status="queued",
                progress=5,
                stage="queued",
                message="文件已接收，排队处理中",
                temp_file_path=temp_file.name,
            )
        )
        session.commit()

    background_tasks.add_task(
        _process_document_upload,
        task_id,
        filename,
        temp_file.name,
    )
    return {"taskId": str(task_id)}


@router.get("/tasks/{task_id}")
async def get_document_task(task_id: uuid.UUID) -> dict:
    with get_session() as session:
        task = session.get(DocumentTask, task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload task not found",
        )

    document = None
    if task.document_id is not None:
        with get_session() as session:
            source_document = session.get(SourceDocument, task.document_id)
            if source_document is not None:
                chunk_count = (
                    session.scalar(
                        select(func.count())
                        .select_from(DocumentChunk)
                        .where(DocumentChunk.document_id == source_document.id)
                    )
                    or 0
                )
                document = {
                    "id": str(source_document.id),
                    "filename": source_document.primary_document,
                    "chunkCount": chunk_count,
                    "threadId": str(task.thread_id) if task.thread_id else "",
                    "createdAt": source_document.created_at.isoformat(),
                }

    return {
        "taskId": str(task.id),
        "filename": task.filename,
        "status": task.status,
        "progress": task.progress,
        "stage": task.stage,
        "message": task.message,
        "error": task.error,
        "document": document,
        "threadId": str(task.thread_id) if task.thread_id else None,
    }


@router.get("")
async def list_documents() -> dict:
    global _document_list_cache, _document_list_cache_expires_at
    if (
        _document_list_cache is not None
        and time.monotonic() < _document_list_cache_expires_at
    ):
        return _document_list_cache

    with get_session() as session:
        rows = session.execute(
            select(
                SourceDocument.id,
                SourceDocument.primary_document,
                SourceDocument.created_at,
                ChatThread.id.label("thread_id"),
                func.count(DocumentChunk.id).label("chunk_count"),
            )
            .join(
                ChatThread,
                ChatThread.document_id == SourceDocument.id,
            )
            .outerjoin(
                DocumentChunk,
                DocumentChunk.document_id == SourceDocument.id,
            )
            .where(SourceDocument.source_url.startswith("local://"))
            .group_by(
                SourceDocument.id,
                SourceDocument.primary_document,
                SourceDocument.created_at,
                ChatThread.id,
            )
            .order_by(SourceDocument.created_at.desc())
        ).all()

    response = {
        "documents": [
            {
                "id": str(row.id),
                "filename": row.primary_document,
                "chunkCount": int(row.chunk_count),
                "threadId": str(row.thread_id) if row.thread_id else "",
                "createdAt": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }
    _document_list_cache = response
    _document_list_cache_expires_at = (
        time.monotonic() + _DOCUMENT_LIST_CACHE_TTL_SECONDS
    )
    return response
