"""HTTP routes: AG-UI agent endpoint and thread/run management API."""

from __future__ import annotations

import uuid

from ag_ui.core import PROTOCOL_VERSION, RunAgentInput
from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse

from claw_harness.errors import AppError, ErrorCode
from claw_harness.network.schemas import (
    CancelRunResponse,
    CreateThreadRequest,
    HealthResponse,
    ThreadListResponse,
    ThreadMessagesResponse,
    ThreadResponse,
)
from claw_harness.network.sse import encode_sse
from claw_harness.store.models import Thread

router = APIRouter()


def _thread_response(thread: Thread) -> ThreadResponse:
    return ThreadResponse(
        id=thread.id,
        title=thread.title,
        created_at=thread.created_at,
        updated_at=thread.updated_at,
    )


def _require_thread(request: Request, thread_id: str) -> Thread:
    thread = request.app.state.store.get_thread(thread_id)
    if thread is None:
        raise AppError(
            ErrorCode.THREAD_NOT_FOUND,
            f"Thread '{thread_id}' not found.",
            404,
        )
    return thread


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    return HealthResponse(status="ok", protocol_version=PROTOCOL_VERSION)


@router.post("/api/v1/agent")
async def run_agent(input_data: RunAgentInput, request: Request) -> StreamingResponse:
    handle = await request.app.state.gateway.start_run(input_data)
    return StreamingResponse(
        encode_sse(handle.events()),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/api/v1/threads", response_model=ThreadListResponse)
async def list_threads(request: Request) -> ThreadListResponse:
    threads = request.app.state.store.list_threads()
    return ThreadListResponse(items=[_thread_response(thread) for thread in threads])


@router.post("/api/v1/threads", response_model=ThreadResponse, status_code=201)
async def create_thread(payload: CreateThreadRequest, request: Request) -> ThreadResponse:
    store = request.app.state.store
    thread_id = payload.id or f"thread_{uuid.uuid4().hex}"
    if store.get_thread(thread_id) is not None:
        raise AppError(
            ErrorCode.THREAD_EXISTS,
            f"Thread '{thread_id}' already exists.",
            409,
        )
    thread = store.create_thread(thread_id, payload.title)
    return _thread_response(thread)


@router.get("/api/v1/threads/{thread_id}", response_model=ThreadResponse)
async def get_thread(thread_id: str, request: Request) -> ThreadResponse:
    return _thread_response(_require_thread(request, thread_id))


@router.delete("/api/v1/threads/{thread_id}", status_code=204)
async def delete_thread(thread_id: str, request: Request) -> Response:
    _require_thread(request, thread_id)
    await request.app.state.gateway.cancel_active_run_for_thread(thread_id)
    request.app.state.store.delete_thread(thread_id)
    return Response(status_code=204)


@router.get(
    "/api/v1/threads/{thread_id}/messages",
    response_model=ThreadMessagesResponse,
)
async def list_thread_messages(thread_id: str, request: Request) -> ThreadMessagesResponse:
    _require_thread(request, thread_id)
    messages = request.app.state.store.list_messages(thread_id)
    return ThreadMessagesResponse(messages=messages)


@router.post("/api/v1/runs/{run_id}/cancel", response_model=CancelRunResponse)
async def cancel_run(run_id: str, request: Request) -> CancelRunResponse:
    run = await request.app.state.gateway.cancel_run(run_id)
    return CancelRunResponse(run_id=run.id, status=run.status)
