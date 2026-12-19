from __future__ import annotations

import asyncio

from textual.widgets import Input

from claw_tui.app import ChatScreen, ClawTuiApp, HomeScreen
from claw_tui.widgets import (
    AssistantBlock,
    CommandSidebar,
    PromptBox,
    ThoughtBlock,
    ToolBlock,
    UsageLine,
    UserMessage,
)


class FakeClient:
    def __init__(self) -> None:
        self.cancelled: list[str] = []
        self.requests: list[dict] = []

    async def health(self) -> bool:
        return True

    async def aclose(self) -> None:
        pass

    async def cancel_run(self, run_id: str) -> None:
        self.cancelled.append(run_id)

    async def stream_run(self, *, thread_id: str, run_id: str, messages: list[dict]):
        self.requests.append({"thread_id": thread_id, "run_id": run_id, "messages": list(messages)})
        yield {"type": "RUN_STARTED"}
        yield {"type": "STEP_STARTED", "stepName": "search"}
        yield {"type": "TOOL_CALL_START", "toolCallId": "c1", "toolCallName": "search"}
        yield {"type": "TOOL_CALL_ARGS", "toolCallId": "c1", "delta": '{"query": "claw"}'}
        yield {"type": "TOOL_CALL_RESULT", "toolCallId": "c1", "content": "found 1 result"}
        yield {"type": "STEP_FINISHED", "stepName": "search"}
        yield {"type": "TEXT_MESSAGE_START", "messageId": "m2", "role": "assistant"}
        yield {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m2", "delta": "Found **one** result."}
        yield {"type": "TEXT_MESSAGE_END", "messageId": "m2"}
        yield {
            "type": "RUN_FINISHED",
            "usage": [
                {
                    "provider": "openai",
                    "model": "test-model",
                    "inputTokens": 12,
                    "outputTokens": 400,
                }
            ],
        }


class BlockingClient(FakeClient):
    def __init__(self) -> None:
        super().__init__()
        self.release = asyncio.Event()

    async def stream_run(self, *, thread_id: str, run_id: str, messages: list[dict]):
        yield {"type": "TEXT_MESSAGE_START", "messageId": "m1", "role": "assistant"}
        yield {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m1", "delta": "partial"}
        await self.release.wait()
        yield {"type": "TEXT_MESSAGE_END", "messageId": "m1"}


def make_app(client) -> ClawTuiApp:
    app = ClawTuiApp(server_url="http://127.0.0.1:8000", model="gpt-4o-mini")
    app.client = client
    return app


async def test_home_screen_prompt_starts_chat_and_streams_events() -> None:
    client = FakeClient()
    app = make_app(client)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, HomeScreen)
        assert app.screen.query_one("#logo") is not None
        prompt = app.screen.query_one(PromptBox)
        prompt.input.value = "hi"
        prompt.input.post_message(Input.Submitted(prompt.input, "hi"))
        await pilot.pause()
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, ChatScreen)
        children = list(screen.query_one("#transcript").children)
        types = [type(child) for child in children]
        assert types == [UserMessage, ThoughtBlock, ToolBlock, ThoughtBlock, AssistantBlock, UsageLine]
        assert client.requests[0]["messages"] == [{"id": client.requests[0]["messages"][0]["id"], "role": "user", "content": "hi"}]
        assert screen.query_one("#context-tokens").render() == "412 tokens"
        prompt_meta = str(app.model)
        assert prompt_meta == "test-model"
        assert app.provider == "openai"


async def test_shift_tab_cycles_mode_in_prompt() -> None:
    app = make_app(FakeClient())
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        prompt = app.screen.query_one(PromptBox)
        assert prompt._mode == "Build"
        await pilot.press("shift+tab")
        await pilot.pause()
        assert prompt._mode == "Plan"
        await pilot.press("shift+tab")
        await pilot.pause()
        assert prompt._mode == "Build"


async def test_escape_cancels_active_run() -> None:
    client = BlockingClient()
    app = make_app(client)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        prompt = app.screen.query_one(PromptBox)
        prompt.input.value = "hi"
        prompt.input.post_message(Input.Submitted(prompt.input, "hi"))
        await pilot.pause()
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, ChatScreen)
        await pilot.press("escape")
        await pilot.pause()
        await pilot.pause()
        assert len(client.cancelled) == 1
        client.release.set()
        await pilot.pause()


async def test_slash_menu_filters_and_executes_commands() -> None:
    app = make_app(FakeClient())
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        prompt = app.screen.query_one(PromptBox)
        assert prompt.input.has_focus
        prompt.input.value = "/"
        await pilot.pause()
        menu = prompt.menu
        assert menu.display is True
        assert [command.name for command in prompt._matches] == [
            "/agents",
            "/clear",
            "/commands",
            "/quit",
        ]
        await pilot.press("enter")
        await pilot.pause()
        assert app.mode == "Plan"
        assert prompt.input.value == ""
        assert menu.display is False
        prompt.input.value = "/c"
        await pilot.pause()
        assert [command.name for command in prompt._matches] == ["/clear", "/commands"]
        await pilot.press("down")
        await pilot.pause()
        assert prompt._highlighted == 1
        await pilot.press("escape")
        await pilot.pause()
        assert menu.display is False
        prompt.input.value = "hello"
        await pilot.pause()
        assert menu.display is False


async def test_ctrl_p_toggles_command_sidebar_and_runs_commands() -> None:
    app = make_app(FakeClient())
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        sidebar = app.screen.query_one(CommandSidebar)
        assert sidebar.display is False
        await pilot.press("ctrl+p")
        await pilot.pause()
        assert sidebar.display is True
        assert sidebar.has_focus
        await pilot.press("down")
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert app.mode == "Plan"
        assert sidebar.display is True
        await pilot.press("escape")
        await pilot.pause()
        assert sidebar.display is False
        assert app.screen.query_one(PromptBox).input.has_focus
        prompt = app.screen.query_one(PromptBox)
        prompt.input.value = "/commands"
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert sidebar.display is True
        await pilot.press("ctrl+p")
        await pilot.pause()
        assert sidebar.display is False


async def test_quit_runs_async_app_action_from_slash_and_sidebar() -> None:
    app = make_app(FakeClient())
    quit_calls: list[bool] = []

    async def fake_quit() -> None:
        quit_calls.append(True)

    app.action_quit = fake_quit  # type: ignore[method-assign]
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        prompt = app.screen.query_one(PromptBox)
        prompt.input.value = "/quit"
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert quit_calls == [True]
        await pilot.press("ctrl+p")
        await pilot.pause()
        await pilot.press("down", "down", "down")
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert quit_calls == [True, True]
