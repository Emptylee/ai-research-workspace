from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.api.documents import _decode_text, _normalize_document


def test_decode_utf8_text():
    assert _decode_text("中文内容".encode()) == "中文内容"


def test_decode_utf16_text():
    assert _decode_text("中文内容".encode("utf-16")) == "中文内容"


def test_normalize_txt_document():
    markdown, form, page_count = _normalize_document(
        "notes.txt",
        "标题\n\n正文  \n\n\n下一段".encode(),
    )

    assert form == "TXT"
    assert page_count is None
    assert "标题" in markdown
    assert "正文" in markdown


def test_normalize_markdown_document():
    markdown, form, page_count = _normalize_document(
        "notes.md",
        "# 标题\n\n正文".encode(),
    )

    assert markdown.startswith("# 标题")
    assert form == "MARKDOWN"
    assert page_count is None


def test_normalize_html_document():
    document = SimpleNamespace(
        export_to_markdown=lambda: "# 网页标题\n\n网页正文",
    )
    converter = SimpleNamespace(
        convert=lambda _path: SimpleNamespace(document=document),
    )

    with patch(
        "app.api.documents.DocumentConverter",
        return_value=converter,
    ):
        markdown, form, page_count = _normalize_document(
            "page.html",
            "<html><body><h1>网页标题</h1><p>网页正文</p></body></html>".encode(),
        )

    assert markdown.startswith("# 网页标题")
    assert form == "HTML"
    assert page_count is None


def test_reject_unsupported_document_format():
    with pytest.raises(ValueError, match="Only Markdown"):
        _normalize_document("notes.docx", b"not supported")


def test_reject_empty_pdf_converted_output():
    document = SimpleNamespace(
        pages={1: object()},
        export_to_markdown=lambda: "",
    )
    converter = SimpleNamespace(
        convert=lambda _path: SimpleNamespace(document=document)
    )

    with (
        patch("app.api.documents.DocumentConverter", return_value=converter),
        pytest.raises(ValueError, match="No extractable text"),
    ):
        _normalize_document("empty.pdf", b"%PDF-1.7")
