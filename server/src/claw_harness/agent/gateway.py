"""Run orchestration and AG-UI event generation."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from ag_ui.core import (
    PROTOCOL_VERSION,
    AssistantMessage,
    BaseEvent,
    FunctionCall,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunFinishedSuccessOutcome,
    RunStartedEvent,
    StepFinishedEvent,
    StepStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    TokenUsage as AgUiTokenUsage,
    ToolCall,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
    ToolMessage,
)

from claw_harness.agent.events import RunCompleted, RuntimeEvent, TextDelta, ToolStep
from claw_harness.agent.runtime import AgentRuntime, ProviderError, RuntimeRequest
from claw_harness.errors import AppError, ErrorCode
from claw_harness.store.event_bus import RunEventChannel
from claw_harness.store.models import RunRecord
from claw_harness.store.repository import SQLiteStore


@dataclass
class RunHandle:
    run_id: str
    channel: RunEventChannel
    task: asyncio.Task[None]

    def events(self) -> AsyncIterator[BaseEvent]:
        return self.channel.events()


class AgentGateway:
    """Creates runs, bridges runtime events to AG-UI and persists everything to SQLite."""

    def __init__(
        self,
        store: SQLiteStore,
        runtime: AgentRuntime,
        *,
        protocol_version: str = PROTOCOL_VERSION,
    ) -> None:
        self._store = store
        self._runtime = runtime
        self._protocol_version = protocol_version
        self._channels: dict[str, RunEventChannel] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._start_lock = asyncio.Lock()

    def _ensure_protocol_version(self, version: str | None) -> None:
        if version is None:
            return
        expected_major = self._protocol_version.split(".", 1)[0]
        actual_major = version.split(".", 1)[0]
        if actual_major != expected_major:
            raise AppError(
                ErrorCode.UNSUPPORTED_PROTOCOL_VERSION,
                f"Unsupported AG-UI protocol version '{version}'; expected {self._protocol_version}.",
                400,
            )

    async def start_run(self, input_data: RunAgentInput) -> RunHandle:
        self._ensure_protocol_version(input_data.protocol_version)
        if not input_data.thread_id or not input_data.run_id:
            raise AppError(
                ErrorCode.INVALID_REQUEST,
                "threadId and runId are required.",
                400,
            )

        async with self._start_lock:
            if self._store.get_thread(input_data.thread_id) is None:
                self._store.create_thread(input_data.thread_id, None)
            if self._store.get_active_run(input_data.thread_id) is not None:
                raise AppError(
                    ErrorCode.THREAD_BUSY,
                    f"Thread '{input_data.thread_id}' already has an active run.",
                    409,
                )
            if self._store.get_run(input_data.run_id) is not None:
                raise AppError(
                    ErrorCode.RUN_EXISTS,
                    f"Run '{input_data.run_id}' already exists.",
                    409,
                )

            self._store.upsert_messages(
                input_data.thread_id,
                input_data.run_id,
                list(input_data.messages),
            )
            self._store.create_run(
                input_data.run_id,
                input_data.thread_id,
                input_data.protocol_version,
                input_data.model_dump_json(by_alias=True),
            )
            channel = RunEventChannel()
            self._channels[input_data.run_id] = channel
            task = asyncio.create_task(self._execute(input_data, channel))
            self._tasks[input_data.run_id] = task
            return RunHandle(run_id=input_data.run_id, channel=channel, task=task)

    async def _execute(self, input_data: RunAgentInput, channel: RunEventChannel) -> None:
        thread_id = input_data.thread_id
        run_id = input_data.run_id
        seq = 0
        text_message_id: str | None = None
        text_chunks: list[str] = []
        text_message_emitted = False

        def emit(event: BaseEvent) -> None:
            nonlocal seq
            seq += 1
            event_type = getattr(event.type, "value", event.type)
            self._store.append_event(
                thread_id,
                run_id,
                seq,
                str(event_type),
                event.model_dump_json(by_alias=True),
            )
            channel.publish(event)

        def start_text_message() -> str:
            nonlocal text_message_id, text_message_emitted
            if text_message_id is None:
                text_message_id = f"msg_{uuid.uuid4().hex}"
                text_chunks.clear()
                text_message_emitted = True
                emit(TextMessageStartEvent(message_id=text_message_id, role="assistant"))
            return text_message_id

        def finish_text_message() -> None:
            nonlocal text_message_id, text_chunks
            if text_message_id is None:
                return
            emit(TextMessageEndEvent(message_id=text_message_id))
            self._store.upsert_messages(
                thread_id,
                run_id,
                [AssistantMessage(id=text_message_id, content="".join(text_chunks))],
            )
            text_message_id = None
            text_chunks = []

        def emit_tool_step(step: ToolStep) -> None:
            finish_text_message()
            emit(StepStartedEvent(step_name=step.tool_name))
            assistant_id = f"msg_{uuid.uuid4().hex}"
            tool_message_id = f"msg_{uuid.uuid4().hex}"
            emit(
                ToolCallStartEvent(
                    tool_call_id=step.tool_call_id,
                    tool_call_name=step.tool_name,
                    parent_message_id=assistant_id,
                )
            )
            emit(ToolCallArgsEvent(tool_call_id=step.tool_call_id, delta=step.arguments))
            emit(ToolCallEndEvent(tool_call_id=step.tool_call_id))
            emit(
                ToolCallResultEvent(
                    message_id=tool_message_id,
                    tool_call_id=step.tool_call_id,
                    content=step.result,
                    role="tool",
                )
            )
            emit(StepFinishedEvent(step_name=step.tool_name))

            tool_call = ToolCall(
                id=step.tool_call_id,
                function=FunctionCall(name=step.tool_name, arguments=step.arguments),
            )
            assistant_message = AssistantMessage(
                id=assistant_id,
                content=None,
                tool_calls=[tool_call],
            )
            tool_message = ToolMessage(
                id=tool_message_id,
                content=step.result,
                tool_call_id=step.tool_call_id,
                error=step.result if step.is_error else None,
            )
            self._store.upsert_messages(
                thread_id,
                run_id,
                [assistant_message, tool_message],
            )

        completed: RunCompleted | None = None
        try:
            emit(
                RunStartedEvent(
                    thread_id=thread_id,
                    run_id=run_id,
                    protocol_version=self._protocol_version,
                )
            )
            request = RuntimeRequest(
                thread_id=thread_id,
                run_id=run_id,
                messages=list(input_data.messages),
            )
            async for event in self._runtime.stream(request):
                if isinstance(event, TextDelta):
                    if not event.delta:
                        continue
                    message_id = start_text_message()
                    text_chunks.append(event.delta)
                    emit(TextMessageContentEvent(message_id=message_id, delta=event.delta))
                elif isinstance(event, ToolStep):
                    emit_tool_step(event)
                elif isinstance(event, RunCompleted):
                    completed = event

            finish_text_message()
            if completed is None:
                raise RuntimeError("Agent runtime ended without a completion event.")
            if not text_message_emitted and completed.output:
                message_id = start_text_message()
                text_chunks.append(completed.output)
                emit(TextMessageContentEvent(message_id=message_id, delta=completed.output))
                finish_text_message()

            usage: list[AgUiTokenUsage] = []
            if completed.provider or completed.model or completed.input_tokens or completed.output_tokens:
                usage.append(
                    AgUiTokenUsage(
                        provider=completed.provider or None,
                        model=completed.model or None,
                        input_tokens=completed.input_tokens,
                        output_tokens=completed.output_tokens,
                    )
                )
            usage_json = (
                json.dumps([item.model_dump(by_alias=True) for item in usage], ensure_ascii=False)
                if usage
                else None
            )
            emit(
                RunFinishedEvent(
                    thread_id=thread_id,
                    run_id=run_id,
                    outcome=RunFinishedSuccessOutcome(),
                    usage=usage or None,
                )
            )
            self._store.finish_run(run_id, "completed", usage_json=usage_json)
        except asyncio.CancelledError:
            finish_text_message()
            emit(
                RunFinishedEvent(
                    thread_id=thread_id,
                    run_id=run_id,
                    outcome=RunFinishedCancelledOutcome(),
                )
            )
            self._store.finish_run(run_id, "cancelled")
        except Exception as exc:
            finish_text_message()
            code = (
                ErrorCode.PROVIDER_ERROR
                if isinstance(exc, ProviderError)
                else ErrorCode.INTERNAL_ERROR
            )
            message = str(exc) or exc.__class__.__name__
            emit(RunErrorEvent(message=message, code=code))
            self._store.finish_run(
                run_id,
                "failed",
                error_code=code,
                error_message=message,
            )
        finally:
            channel.close()
            self._channels.pop(run_id, None)
            self._tasks.pop(run_id, None)

    async def cancel_run(self, run_id: str) -> RunRecord:
        run = self._store.get_run(run_id)
        if run is None:
            raise AppError(ErrorCode.RUN_NOT_FOUND, f"Run '{run_id}' not found.", 404)
        task = self._tasks.get(run_id)
        if task is not None and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            updated = self._store.get_run(run_id)
            if updated is not None:
                return updated
        return run

    async def cancel_active_run_for_thread(self, thread_id: str) -> None:
        active = self._store.get_active_run(thread_id)
        if active is not None:
            await self.cancel_run(active.id)

    async def shutdown(self) -> None:
        tasks = [task for task in self._tasks.values() if not task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()
        for channel in self._channels.values():
            channel.close()
        self._channels.clear()
