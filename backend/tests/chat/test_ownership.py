import uuid
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.auth.dependencies import CurrentUser
from app.database.chats import require_thread_access_local


def _current_user() -> CurrentUser:
    return CurrentUser(id=uuid.uuid4(), email="analyst@example.com")


def _patch_session(thread: SimpleNamespace | None):
    @contextmanager
    def fake_get_session():
        yield SimpleNamespace(get=lambda _model, _id: thread)

    return patch("app.database.chats.get_session", fake_get_session)


def test_require_thread_access_returns_row_for_owner() -> None:
    user = _current_user()
    thread_id = uuid.uuid4()
    thread = SimpleNamespace(
        id=thread_id,
        user_id=user.id,
        title="My thread",
        document_id=None,
    )

    with _patch_session(thread):
        row = require_thread_access_local(thread_id, user)

    assert row.id == thread_id
    assert row.user_id == user.id
    assert row.title == "My thread"


def test_require_thread_access_raises_404_when_missing() -> None:
    user = _current_user()
    thread_id = uuid.uuid4()

    with _patch_session(None), pytest.raises(HTTPException) as exc_info:
        require_thread_access_local(thread_id, user)

    assert exc_info.value.status_code == 404


def test_require_thread_access_raises_403_for_other_user() -> None:
    user = _current_user()
    thread_id = uuid.uuid4()
    thread = SimpleNamespace(
        id=thread_id,
        user_id=uuid.uuid4(),
        title="Someone else's thread",
        document_id=None,
    )

    with _patch_session(thread), pytest.raises(HTTPException) as exc_info:
        require_thread_access_local(thread_id, user)

    assert exc_info.value.status_code == 403
