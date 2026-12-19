"""Network layer request and response schemas."""

from __future__ import annotations

from ag_ui.core import Message
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str = "ok"
    protocol_version: str


class CreateThreadRequest(BaseModel):
    id: str | None = None
    title: str | None = None


class ThreadResponse(BaseModel):
    id: str
    title: str | None
    created_at: str
    updated_at: str


class ThreadListResponse(BaseModel):
    items: list[ThreadResponse]


class ThreadMessagesResponse(BaseModel):
    messages: list[Message]


class CancelRunResponse(BaseModel):
    run_id: str
    status: str
