"""Agent runtime abstraction and pop-framework implementation."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Any, Protocol

from pop import Agent
from pop.hooks import Hook
from pop.models.base import ModelAdapter, StreamChunk
from pop.models.openai import OpenAIAdapter, messages_to_openai, tools_to_openai
from pop.models.router import ModelRouter
from pop.types import (
    ActionType,
    AgentResult,
    AgentState,
    Message,
    ModelResponse,
    Status,
    Step,
    TokenUsage as PopTokenUsage,
    ToolCall,
    ToolDefinition,
)

from claw_harness.agent.events import RunCompleted, RuntimeEvent, TextDelta, ToolStep
from claw_harness.agent.extensions.registry import ExtensionRegistry
from claw_harness.config import Settings

logger = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    """Raised when the configured model provider fails."""


@dataclass(frozen=True)
class RuntimeRequest:
    thread_id: str
    run_id: str
    messages: list[Any]


class AgentRuntime(Protocol):
    """Per-run agent execution boundary."""

    def stream(self, request: RuntimeRequest) -> AsyncIterator[RuntimeEvent]: ...


def _content_to_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            text = getattr(part, "text", None)
            if text is None and isinstance(part, dict):
                text = part.get("text")
            if text:
                parts.append(str(text))
        return "".join(parts)
    return str(content)


def to_pop_messages(messages: list[Any]) -> list[Message]:
    """Convert AG-UI messages into pop conversation messages."""

    result: list[Message] = []
    for message in messages:
        role = getattr(message, "role", None)
        content = _content_to_text(getattr(message, "content", None))
        if role in ("system", "developer"):
            if content:
                result.append(Message.system(content))
        elif role == "user":
            result.append(Message.user(content))
        elif role == "assistant":
            tool_calls: list[ToolCall] = []
            for raw_call in getattr(message, "tool_calls", None) or []:
                function = getattr(raw_call, "function", None)
                name = getattr(function, "name", "") if function else ""
                arguments_raw = getattr(function, "arguments", "{}") if function else "{}"
                try:
                    arguments = json.loads(arguments_raw or "{}")
                except (TypeError, json.JSONDecodeError):
                    arguments = {}
                if not isinstance(arguments, dict):
                    arguments = {}
                tool_calls.append(
                    ToolCall(
                        name=name,
                        args=arguments,
                        call_id=getattr(raw_call, "id", "") or "",
                    )
                )
            result.append(Message.assistant(content, tool_calls=tuple(tool_calls)))
        elif role == "tool":
            result.append(
                Message.tool_result(
                    content,
                    getattr(message, "tool_call_id", "") or "",
                )
            )
    return result


class StreamingModelAdapter:
    """Wraps a pop model adapter and streams final-answer content chunks."""

    def __init__(self, base: ModelAdapter, *, on_delta: Callable[[str], None]) -> None:
        self._base = base
        self._on_delta = on_delta

    async def chat(
        self,
        messages: list[Message],
        tools: list[ToolDefinition] | None = None,
    ) -> ModelResponse:
        try:
            if isinstance(self._base, OpenAIAdapter):
                return await self._chat_openai_stream(messages, tools)
            if not tools:
                return await self._chat_generic_stream(messages, tools)
            response = await self._base.chat(messages, tools)
            if response.content and not response.tool_calls:
                self._on_delta(response.content)
            return response
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(f"Model provider error: {exc}") from exc

    async def _chat_generic_stream(
        self,
        messages: list[Message],
        tools: list[ToolDefinition] | None,
    ) -> ModelResponse:
        parts: list[str] = []
        finish_reason = ""
        usage = PopTokenUsage()
        async for chunk in self._base.chat_stream(messages, tools):
            if chunk.delta_content:
                parts.append(chunk.delta_content)
                self._on_delta(chunk.delta_content)
            if chunk.finish_reason:
                finish_reason = chunk.finish_reason
            if chunk.usage is not None:
                usage = chunk.usage
        return ModelResponse(
            content="".join(parts),
            token_usage=usage,
            model=getattr(self._base, "_model", "") or "",
            finish_reason=finish_reason,
        )

    async def chat_stream(
        self,
        messages: list[Message],
        tools: list[ToolDefinition] | None = None,
    ) -> AsyncIterator[StreamChunk]:
        response = await self.chat(messages, tools)
        yield StreamChunk(
            delta_content=response.content,
            delta_tool_calls=response.tool_calls,
            finish_reason=response.finish_reason,
            usage=response.token_usage,
        )

    async def _chat_openai_stream(
        self,
        messages: list[Message],
        tools: list[ToolDefinition] | None,
    ) -> ModelResponse:
        base = self._base
        assert isinstance(base, OpenAIAdapter)
        payload: dict[str, Any] = {
            "model": base._model,
            "messages": messages_to_openai(messages),
            "stream": True,
        }
        openai_tools = tools_to_openai(tools)
        if openai_tools:
            payload["tools"] = openai_tools

        content_parts: list[str] = []
        calls: dict[int, dict[str, str]] = {}
        finish_reason = ""
        usage = PopTokenUsage()
        model = getattr(base, "_model", "") or ""

        async with base._client.stream(
            "POST",
            f"{base._base_url}/chat/completions",
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data.strip() == "[DONE]":
                    break
                chunk = json.loads(data)
                if chunk.get("model"):
                    model = str(chunk["model"])
                usage_data = chunk.get("usage")
                if isinstance(usage_data, dict):
                    usage = PopTokenUsage(
                        input_tokens=int(usage_data.get("prompt_tokens") or 0),
                        output_tokens=int(usage_data.get("completion_tokens") or 0),
                    )
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                choice = choices[0]
                if choice.get("finish_reason"):
                    finish_reason = str(choice["finish_reason"])
                delta = choice.get("delta") or {}
                content = delta.get("content")
                if content:
                    text = str(content)
                    content_parts.append(text)
                    self._on_delta(text)
                for raw_call in delta.get("tool_calls") or []:
                    index = int(raw_call.get("index", 0))
                    entry = calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
                    if raw_call.get("id"):
                        entry["id"] = str(raw_call["id"])
                    function = raw_call.get("function") or {}
                    if function.get("name"):
                        entry["name"] += str(function["name"])
                    if function.get("arguments"):
                        entry["arguments"] += str(function["arguments"])

        tool_calls: list[ToolCall] = []
        for index in sorted(calls):
            entry = calls[index]
            try:
                arguments = json.loads(entry["arguments"] or "{}")
            except json.JSONDecodeError as exc:
                raise ProviderError(f"Invalid tool arguments from model: {exc}") from exc
            if not isinstance(arguments, dict):
                arguments = {"value": arguments}
            tool_calls.append(
                ToolCall(
                    name=entry["name"],
                    args=arguments,
                    call_id=entry["id"] or f"call_{index}",
                )
            )

        return ModelResponse(
            content="".join(content_parts),
            tool_calls=tuple(tool_calls),
            token_usage=usage,
            model=model,
            finish_reason=finish_reason,
        )


class ConversationAgent(Agent):
    """pop Agent variant that accepts pre-built conversation history."""

    async def arun_messages(self, messages: list[Message], run_id: str) -> AgentResult:
        state = AgentState(status=Status.RUNNING)
        for message in messages:
            state = state.with_message(message)
        self._hook_manager.fire_run_start("", run_id)
        result = await self._loop(state, run_id)
        self._hook_manager.fire_run_end(result)
        return result


class _StepEventHook(Hook):
    def __init__(self, emit: Callable[[RuntimeEvent], None]) -> None:
        self._emit = emit

    def on_step(self, step: Step) -> None:
        if step.action.type != ActionType.TOOL_CALL:
            return
        tool_call = step.action.tool_call
        call_id = (tool_call.call_id if tool_call else "") or f"call_{step.index}"
        tool_name = step.tool_name or (tool_call.name if tool_call else "")
        args = step.tool_args
        if args is None:
            args = tool_call.args if tool_call else {}
        self._emit(
            ToolStep(
                step_index=step.index,
                tool_call_id=call_id,
                tool_name=tool_name,
                arguments=json.dumps(args, ensure_ascii=False),
                result=step.tool_result or "",
                is_error=bool(step.error),
            )
        )


class PopAgentRuntime:
    """AgentRuntime backed by pop-framework."""

    def __init__(
        self,
        settings: Settings,
        registry: ExtensionRegistry,
        *,
        adapter_factory: Callable[[], ModelAdapter] | None = None,
    ) -> None:
        self._settings = settings
        self._registry = registry
        self._adapter_factory = adapter_factory or self._default_adapter

    def _default_adapter(self) -> ModelAdapter:
        return ModelRouter().from_model_string(self._settings.model)

    async def stream(self, request: RuntimeRequest) -> AsyncIterator[RuntimeEvent]:
        queue: asyncio.Queue[Any] = asyncio.Queue()
        done = object()

        def emit(event: RuntimeEvent) -> None:
            queue.put_nowait(event)

        async def _produce() -> None:
            try:
                adapter = self._adapter_factory()
                wrapped = StreamingModelAdapter(
                    adapter,
                    on_delta=lambda delta: emit(TextDelta(delta)),
                )
                agent = ConversationAgent(
                    model=wrapped,
                    name="claw-harness",
                    tools=self._registry.tools,
                    instructions=self._registry.build_instructions(self._settings.instructions),
                    hooks=[_StepEventHook(emit)],
                    max_steps=self._settings.max_steps,
                )
                result = await agent.arun_messages(
                    to_pop_messages(request.messages),
                    request.run_id,
                )
                if result.error:
                    raise ProviderError(result.error)
                provider, _, model_name = self._settings.model.partition(":")
                emit(
                    RunCompleted(
                        output=result.output,
                        provider=provider,
                        model=model_name,
                        input_tokens=result.token_usage.input_tokens,
                        output_tokens=result.token_usage.output_tokens,
                    )
                )
            except asyncio.CancelledError:
                raise
            except ProviderError as exc:
                queue.put_nowait(exc)
            except Exception as exc:
                logger.exception("Agent runtime failed")
                queue.put_nowait(exc)
            finally:
                queue.put_nowait(done)

        task = asyncio.create_task(_produce())
        try:
            while True:
                item = await queue.get()
                if item is done:
                    break
                if isinstance(item, BaseException):
                    raise item
                yield item
        finally:
            if not task.done():
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
