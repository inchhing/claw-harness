from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from ag_ui.core import RunAgentInput, UserMessage
from fastapi.testclient import TestClient

from claw_harness.agent.events import RunCompleted, RuntimeEvent, TextDelta, ToolStep
from claw_harness.agent.gateway import AgentGateway
from claw_harness.agent.runtime import RuntimeRequest, StreamingModelAdapter, to_pop_messages
from claw_harness.config import Settings
from claw_harness.errors import AppError, ErrorCode
from claw_harness.network.app import create_app
from claw_harness.store.repository import SQLiteStore


class FakeRuntime:
    def __init__(self, events: list[RuntimeEvent]) -> None:
        self._events = events

    async def stream(self, request: RuntimeRequest):
        for event in self._events:
            yield event


class BlockingRuntime:
    def __init__(self) -> None:
        self.started = asyncio.Event()

    async def stream(self, request: RuntimeRequest):
        self.started.set()
        yield TextDelta("partial")
        await asyncio.sleep(60)
        yield RunCompleted(output="never")


def _parse_sse(body: str) -> list[dict]:
    events: list[dict] = []
    for line in body.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[len("data: ") :]))
    return events


def _settings(tmp_path: Path) -> Settings:
    return Settings(db_path=str(tmp_path / "test.db"))


def test_agent_run_streams_agui_events_and_persists(tmp_path: Path) -> None:
    runtime = FakeRuntime(
        [
            ToolStep(
                step_index=0,
                tool_call_id="call_1",
                tool_name="search",
                arguments='{"query": "claw"}',
                result="found",
            ),
            TextDelta("Hel"),
            TextDelta("lo"),
            RunCompleted(
                output="Hello",
                provider="openai",
                model="test-model",
                input_tokens=3,
                output_tokens=2,
            ),
        ]
    )
    app = create_app(_settings(tmp_path), runtime=runtime)
    payload = {
        "threadId": "t1",
        "runId": "r1",
        "protocolVersion": "1.0",
        "messages": [{"id": "m1", "role": "user", "content": "hi"}],
    }

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/agent",
            json=payload,
            headers={"Accept": "text/event-stream"},
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")

        events = _parse_sse(response.text)
        assert [event["type"] for event in events] == [
            "RUN_STARTED",
            "STEP_STARTED",
            "TOOL_CALL_START",
            "TOOL_CALL_ARGS",
            "TOOL_CALL_END",
            "TOOL_CALL_RESULT",
            "STEP_FINISHED",
            "TEXT_MESSAGE_START",
            "TEXT_MESSAGE_CONTENT",
            "TEXT_MESSAGE_CONTENT",
            "TEXT_MESSAGE_END",
            "RUN_FINISHED",
        ]
        assert events[0]["protocolVersion"] == "1.0"
        assert events[2]["toolCallName"] == "search"
        assert events[3]["delta"] == '{"query": "claw"}'
        assert events[5]["content"] == "found"
        assert [events[8]["delta"], events[9]["delta"]] == ["Hel", "lo"]
        assert events[-1]["outcome"] == {"type": "success"}
        assert events[-1]["usage"] == [
            {"provider": "openai", "model": "test-model", "inputTokens": 3, "outputTokens": 2}
        ]

        store: SQLiteStore = app.state.store
        run = store.get_run("r1")
        assert run is not None
        assert run.status == "completed"
        assert run.usage_json is not None
        assert len(store.list_events("r1")) == len(events)

        messages = store.list_messages("t1")
        assert [(message["role"], message["id"]) for message in messages][0] == ("user", "m1")
        assert [message["role"] for message in messages] == [
            "user",
            "assistant",
            "tool",
            "assistant",
        ]
        assert messages[-1]["content"] == "Hello"


def test_thread_management_and_error_responses(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), runtime=FakeRuntime([]))

    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok", "protocol_version": "1.0"}

        created = client.post("/api/v1/threads", json={"id": "t1", "title": "Demo"})
        assert created.status_code == 201
        assert created.json()["title"] == "Demo"

        listed = client.get("/api/v1/threads")
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()["items"]] == ["t1"]

        fetched = client.get("/api/v1/threads/t1")
        assert fetched.status_code == 200

        messages = client.get("/api/v1/threads/t1/messages")
        assert messages.status_code == 200
        assert messages.json() == {"messages": []}

        missing = client.get("/api/v1/threads/nope")
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == ErrorCode.THREAD_NOT_FOUND

        invalid = client.post("/api/v1/agent", json={"threadId": "t1"})
        assert invalid.status_code == 400
        assert invalid.json()["error"]["code"] == ErrorCode.INVALID_REQUEST

        bad_version = client.post(
            "/api/v1/agent",
            json={
                "threadId": "t1",
                "runId": "r1",
                "protocolVersion": "2.0",
                "messages": [],
            },
        )
        assert bad_version.status_code == 400
        assert bad_version.json()["error"]["code"] == ErrorCode.UNSUPPORTED_PROTOCOL_VERSION

        deleted = client.delete("/api/v1/threads/t1")
        assert deleted.status_code == 204
        assert client.get("/api/v1/threads/t1").status_code == 404


@pytest.mark.asyncio
async def test_gateway_rejects_concurrent_run_and_cancels(tmp_path: Path) -> None:
    store = SQLiteStore(str(tmp_path / "gateway.db"))
    runtime = BlockingRuntime()
    gateway = AgentGateway(store, runtime)
    input_data = RunAgentInput(
        thread_id="t1",
        run_id="r1",
        protocol_version="1.0",
        messages=[UserMessage(id="m1", content="hi")],
    )

    handle = await gateway.start_run(input_data)
    await runtime.started.wait()

    with pytest.raises(AppError) as exc_info:
        await gateway.start_run(
            RunAgentInput(
                thread_id="t1",
                run_id="r2",
                protocol_version="1.0",
                messages=[UserMessage(id="m2", content="again")],
            )
        )
    assert exc_info.value.code == ErrorCode.THREAD_BUSY

    cancelled = await gateway.cancel_run("r1")
    assert cancelled.status == "cancelled"

    events = [event async for event in handle.events()]
    assert events[-1].type == "RUN_FINISHED"
    assert events[-1].outcome.type == "cancelled"
    assert store.get_run("r1").status == "cancelled"
    assert store.list_messages("t1")[-1]["content"] == "partial"

    await gateway.shutdown()
    store.close()


def test_restart_marks_running_runs_interrupted(tmp_path: Path) -> None:
    path = str(tmp_path / "restart.db")
    store = SQLiteStore(path)
    store.create_thread("t1")
    store.create_run("r1", "t1", "1.0", "{}")
    store.close()

    reopened = SQLiteStore(path)
    reopened.mark_running_runs_interrupted()
    run = reopened.get_run("r1")
    assert run is not None
    assert run.status == "failed"
    assert run.error_code == ErrorCode.INTERNAL_ERROR
    reopened.close()


@pytest.mark.asyncio
async def test_pop_runtime_streams_final_answer_and_tool_step(tmp_path: Path) -> None:
    from pop.types import ModelResponse, TokenUsage as PopTokenUsage, ToolCall as PopToolCall, ToolDefinition
    from claw_harness.agent.extensions.registry import ExtensionRegistry
    from claw_harness.agent.runtime import PopAgentRuntime

    class ScriptedAdapter:
        def __init__(self) -> None:
            self.calls = 0

        async def chat(self, messages, tools=None):
            self.calls += 1
            if self.calls == 1:
                return ModelResponse(
                    content="",
                    tool_calls=(
                        PopToolCall(name="echo", args={"text": "hi"}, call_id="call_1"),
                    ),
                    model="fake",
                )
            return ModelResponse(
                content="Final answer",
                token_usage=PopTokenUsage(input_tokens=2, output_tokens=3),
                model="fake",
            )

        async def chat_stream(self, messages, tools=None):
            raise NotImplementedError

    registry = ExtensionRegistry()
    registry.register_tool(
        ToolDefinition(
            name="echo",
            description="Echo text",
            parameters={"type": "object", "properties": {"text": {"type": "string"}}},
            function=lambda text="": f"echo:{text}",
            is_async=False,
        )
    )
    runtime = PopAgentRuntime(
        Settings(db_path=str(tmp_path / "unused.db"), model="fake:demo", max_steps=3),
        registry,
        adapter_factory=ScriptedAdapter,
    )
    events = [
        event
        async for event in runtime.stream(
            RuntimeRequest(
                thread_id="t1",
                run_id="r1",
                messages=[UserMessage(id="m1", content="hi")],
            )
        )
    ]

    tool_steps = [event for event in events if isinstance(event, ToolStep)]
    assert len(tool_steps) == 1
    assert tool_steps[0].tool_name == "echo"
    assert json.loads(tool_steps[0].arguments) == {"text": "hi"}
    assert tool_steps[0].result == "echo:hi"
    assert tool_steps[0].is_error is False

    deltas = [event.delta for event in events if isinstance(event, TextDelta)]
    assert deltas == ["Final answer"]
    completed = events[-1]
    assert isinstance(completed, RunCompleted)
    assert completed.output == "Final answer"
    assert completed.provider == "fake"
    assert completed.model == "demo"
    assert completed.input_tokens == 2
    assert completed.output_tokens == 3


def test_to_pop_messages_converts_history() -> None:
    from ag_ui.core import AssistantMessage, ToolCall, ToolMessage, FunctionCall

    messages = to_pop_messages(
        [
            UserMessage(
                id="m1",
                content=[{"type": "text", "text": "hello"}],
            ),
            AssistantMessage(
                id="m2",
                tool_calls=[
                    ToolCall(
                        id="call_1",
                        function=FunctionCall(name="search", arguments='{"q": "x"}'),
                    )
                ],
            ),
            ToolMessage(id="m3", tool_call_id="call_1", content="result"),
        ]
    )
    assert messages[0].content == "hello"
    assert messages[1].tool_calls[0].name == "search"
    assert messages[1].tool_calls[0].args == {"q": "x"}
    assert messages[2].tool_call_id == "call_1"


@pytest.mark.asyncio
async def test_streaming_model_adapter_parses_openai_chunks() -> None:
    from pop.models.openai import OpenAIAdapter
    from pop.types import Message

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        assert payload["stream"] is True
        body = "\n".join(
            [
                'data: {"choices":[{"delta":{"content":"He"},"finish_reason":null}]}',
                'data: {"choices":[{"delta":{"content":"llo"},"finish_reason":"stop"}]}',
                "data: [DONE]",
                "",
            ]
        )
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=body.encode("utf-8"),
        )

    adapter = OpenAIAdapter("demo", api_key="test", base_url="http://example.test")
    adapter._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    deltas: list[str] = []
    wrapped = StreamingModelAdapter(adapter, on_delta=deltas.append)

    response = await wrapped.chat([Message.user("hi")])

    assert deltas == ["He", "llo"]
    assert response.content == "Hello"
    assert response.finish_reason == "stop"
    await adapter._client.aclose()
