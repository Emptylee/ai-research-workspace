"""FastAPI dependencies for the current-user identity."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEMO_USER_EMAIL = "demo@local.workspace"


@dataclass(frozen=True, slots=True)
class CurrentUser:
    id: uuid.UUID
    email: str


async def get_current_user() -> CurrentUser:
    # Login bypass: all application requests use the demo identity.
    return CurrentUser(id=DEMO_USER_ID, email=DEMO_USER_EMAIL)
