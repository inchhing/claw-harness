"""Textual application for the Claw Harness terminal UI."""

from __future__ import annotations

import asyncio
import textwrap
import time
import uuid
from pathlib import Path

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.css.query import NoMatches
from textual.screen import Screen
from textual.widgets import Input, Static

from claw_tui import __version__
from claw_tui.client import ClawClient, ClawClientError
from claw_tui.widgets import (
    AssistantBlock,
    CommandSidebar,
    ErrorBlock,
    PromptBox,
    ToolBlock,
    ThoughtBlock,
    UsageLine,
    UserMessage,
    connection_text,
    context_percent,
    format_tokens,
    hints_text,
    logo,
    mcp_name,
    menu_bar,
    status_text,
)


def cwd_label() -> str:
    cwd = Path.cwd()
    try:
        relative = cwd.relative_to(Path.home())
        display = "~" if str(relative) == "." else f"~/{relative}"
    except ValueError:
        display = str(cwd)
    branch = _git_branch(cwd)
    return f"{display}:{branch}" if branch else display


def shorten_path(display: str, limit: int = 46) -> str:
    if len(display) <= limit:
        return display
    segments = display.split("/")
    if len(segments) >= 2:
        segments[0] = "…"
        segments[1] = segments[1][:3] + "…"
    index = 2
    while len("/".join(segments)) > limit and index < len(segments) - 1:
        segments[index] = segments[index][:3] + "…"
        index += 1
    result = "/".join(segments)
    if len(result) > limit:
        result = "…" + result[-(limit - 1) :]
    return result


def _git_branch(path: Path) -> str | None:
    for directory in (path, *path.parents):
        git_dir = directory / ".git"
        if not git_dir.exists():
            continue
        head = git_dir / "HEAD"
        try:
            content = head.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        if content.startswith("ref: refs/heads/"):
            return content.removeprefix("ref: refs/heads/")
        return content[:7] or None
    return None


class ClawTuiApp(App[None]):
    CSS_PATH = "styles.tcss"
    TITLE = "Claw Harness"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [
        Binding("ctrl+p", "toggle_sidebar", "Commands", show=False, priority=True),
        Binding("ctrl+c", "quit", "Quit", show=False, priority=True),
        Binding("ctrl+n", "new_session", "New session", show=False, priority=True),
        Binding("shift+tab", "cycle_mode", "Agents", show=False, priority=True),
        Binding("escape", "cancel_or_back", "Cancel", show=False, priority=True),
    ]

    def __init__(self, *, server_url: str, model: str, provider: str = "Claw Harness") -> None:
        super().__init__()
        self.server_url = server_url.rstrip("/")
        self.model = model
        self.provider = provider
        self.mode = "Build"
        self.cwd = cwd_label()
        self.version = __version__
        self.client = ClawClient(self.server_url)
        self.server_online = False

    def on_mount(self) -> None:
        self.push_screen(HomeScreen())

    async def on_unmount(self) -> None:
        await self.client.aclose()

    def action_new_session(self) -> None:
        self.switch_screen(HomeScreen())

    def action_cycle_mode(self) -> None:
        self.mode = "Plan" if self.mode == "Build" else "Build"
        screen = self.screen
        if isinstance(screen, HomeScreen | ChatScreen):
            screen.apply_mode(self.mode)

    def action_toggle_sidebar(self) -> None:
        screen = self.screen
        if isinstance(screen, HomeScreen | ChatScreen):
            screen.toggle_command_sidebar()

    def action_cancel_or_back(self) -> None:
        screen = self.screen
        if isinstance(screen, HomeScreen | ChatScreen):
            if screen.query_one(PromptBox).close_menu():
                return
            if screen.close_command_sidebar():
                return
        if isinstance(screen, ChatScreen):
            screen.cancel_active()


class HomeScreen(Screen[None]):
    @property
    def claw_app(self) -> ClawTuiApp:
        return self.app  # type: ignore[return-value]

    def compose(self) -> ComposeResult:
        app = self.claw_app
        with Horizontal(id="home-body"):
            yield CommandSidebar()
            with Vertical(id="home"):
                with Vertical(id="home-center"):
                    yield Static(logo(), id="logo")
                    yield Static("我们要构建什么？", id="tagline")
                with Vertical(id="home-prompt"):
                    yield PromptBox(
                        placeholder='Ask anything… "Fix a TODO in the codebase"',
                        mode=app.mode,
                        model=app.model,
                        provider=app.provider,
                    )
                    with Horizontal(id="home-meta"):
                        yield Static(shorten_path(app.cwd), classes="cwd")
                        yield Static(hints_text(), classes="hints")
                with Horizontal(id="home-status"):
                    yield Static(status_text(app.server_online, app.server_url), classes="status-left")
                    yield Static(app.version, classes="status-right")
        yield Static(menu_bar(app.server_online), id="menu-bar")

    def on_mount(self) -> None:
        self.query_one(PromptBox).focus_input()
        self.run_worker(self._refresh_health(), group="health")

    def toggle_command_sidebar(self) -> None:
        sidebar = self.query_one(CommandSidebar)
        if sidebar.display:
            self.close_command_sidebar()
        else:
            sidebar.show()

    def close_command_sidebar(self) -> bool:
        sidebar = self.query_one(CommandSidebar)
        if not sidebar.display:
            return False
        sidebar.hide()
        self.query_one(PromptBox).focus_input()
        return True

    async def _refresh_health(self) -> None:
        app = self.claw_app
        online = await app.client.health()
        app.server_online = online
        self.query_one(".status-left", Static).update(status_text(online, app.server_url))
        self.query_one("#menu-bar", Static).update(menu_bar(online))

    def apply_mode(self, mode: str) -> None:
        self.query_one(PromptBox).set_mode(mode)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return
        event.input.value = ""
        self.claw_app.push_screen(ChatScreen(initial_prompt=text))


class ChatScreen(Screen[None]):
    def __init__(self, *, initial_prompt: str) -> None:
        super().__init__()
        self._initial_prompt = initial_prompt
        self._claw_thread_id = f"thread_{uuid.uuid4().hex}"
        self._history: list[dict[str, str]] = []
        self._active_run_id: str | None = None
        self._run_worker = None
        self._running = False
        self._phase_started = 0.0
        self._context_tokens = 0
        self._title = textwrap.shorten(initial_prompt, width=32, placeholder="…")

    @property
    def claw_app(self) -> ClawTuiApp:
        return self.app  # type: ignore[return-value]

    def compose(self) -> ComposeResult:
        app = self.claw_app
        with Horizontal(id="chat-body"):
            yield CommandSidebar()
            with Vertical(id="chat-main"):
                yield VerticalScroll(id="transcript")
                yield PromptBox(
                    placeholder="",
                    mode=app.mode,
                    model=app.model,
                    provider=app.provider,
                )
                with Horizontal(id="chat-meta"):
                    yield Static(shorten_path(app.cwd), classes="cwd")
                    yield Static("0 (0%)", classes="usage-mini")
                    yield Static(hints_text(show_agents=False), classes="hints")
            with Vertical(id="sidebar"):
                yield Static(self._title, id="sidebar-title")
                with Vertical(classes="sidebar-section"):
                    yield Static("Context", classes="section-title")
                    yield Static("0 tokens", id="context-tokens")
                    yield Static("0% used", id="context-percent", classes="muted")
                with Vertical(classes="sidebar-section"):
                    yield Static("MCP", classes="section-title")
                    with Horizontal(classes="mcp-row"):
                        yield Static(mcp_name(), id="mcp-name")
                        yield Static("Checking", id="mcp-status", classes="muted")
                yield Static(textwrap.shorten(app.cwd, width=30, placeholder="…"), id="sidebar-cwd")
        yield Static(menu_bar(app.server_online), id="menu-bar")

    def on_mount(self) -> None:
        self.query_one(PromptBox).focus_input()
        self._set_online(self.claw_app.server_online)
        self.run_worker(self._refresh_health(), group="health")
        self._start_run(self._initial_prompt)

    def apply_mode(self, mode: str) -> None:
        self.query_one(PromptBox).set_mode(mode)

    def toggle_command_sidebar(self) -> None:
        sidebar = self.query_one(CommandSidebar)
        if sidebar.display:
            self.close_command_sidebar()
        else:
            sidebar.show()

    def close_command_sidebar(self) -> bool:
        sidebar = self.query_one(CommandSidebar)
        if not sidebar.display:
            return False
        sidebar.hide()
        self.query_one(PromptBox).focus_input()
        return True

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text or self._running:
            return
        event.input.value = ""
        self._start_run(text)

    def cancel_active(self) -> None:
        run_id = self._active_run_id
        if run_id is None:
            return
        if self._run_worker is not None:
            self._run_worker.cancel()
        self.run_worker(self._cancel_run(run_id), group="cancel")

    def on_unmount(self) -> None:
        if self._run_worker is not None and not self._run_worker.is_finished:
            self._run_worker.cancel()

    def _start_run(self, text: str) -> None:
        self._running = True
        self._run_worker = self.run_worker(self._run_prompt(text), name="run", group="run")

    async def _cancel_run(self, run_id: str) -> None:
        try:
            await self.claw_app.client.cancel_run(run_id)
        except ClawClientError:
            pass

    async def _refresh_health(self) -> None:
        online = await self.claw_app.client.health()
        self.claw_app.server_online = online
        if self.is_mounted:
            self._set_online(online)

    def _set_online(self, online: bool) -> None:
        self.query_one("#mcp-status", Static).update(connection_text(online))
        self.query_one("#menu-bar", Static).update(menu_bar(online))

    def _mount(self, widget) -> None:
        try:
            transcript = self.query_one("#transcript", VerticalScroll)
        except NoMatches:
            return
        transcript.mount(widget)
        self.call_after_refresh(transcript.scroll_end, animate=False)

    def _elapsed_ms(self) -> int:
        return int((time.monotonic() - self._phase_started) * 1000)

    def _update_context(self) -> None:
        tokens = self._context_tokens
        percent = context_percent(tokens)
        try:
            self.query_one("#context-tokens", Static).update(f"{tokens:,} tokens")
            self.query_one("#context-percent", Static).update(f"{percent}% used")
            self.query_one(".usage-mini", Static).update(f"{format_tokens(tokens)} ({percent}%)")
        except NoMatches:
            return

    async def _run_prompt(self, text: str) -> None:
        app = self.claw_app
        self._history.append({"id": f"msg_{uuid.uuid4().hex}", "role": "user", "content": text})
        self._mount(UserMessage(text))
        run_id = f"run_{uuid.uuid4().hex}"
        self._active_run_id = run_id
        started = time.monotonic()
        self._phase_started = started
        assistant: AssistantBlock | None = None
        assistant_text = ""
        tool_blocks: dict[str, ToolBlock] = {}
        tool_args: dict[str, str] = {}
        usage: dict = {}
        try:
            async for event in app.client.stream_run(
                thread_id=self._claw_thread_id,
                run_id=run_id,
                messages=self._history,
            ):
                event_type = event.get("type")
                if event_type == "STEP_STARTED":
                    self._mount(ThoughtBlock(self._elapsed_ms()))
                    self._phase_started = time.monotonic()
                elif event_type == "TEXT_MESSAGE_START":
                    if assistant is None:
                        self._mount(ThoughtBlock(self._elapsed_ms()))
                        self._phase_started = time.monotonic()
                        assistant = AssistantBlock()
                        assistant_text = ""
                        self._mount(assistant)
                elif event_type == "TEXT_MESSAGE_CONTENT":
                    delta = event.get("delta") or ""
                    if assistant is None:
                        assistant = AssistantBlock()
                        assistant_text = ""
                        self._mount(assistant)
                    assistant_text += delta
                    assistant.append_delta(delta)
                elif event_type == "TEXT_MESSAGE_END":
                    if assistant_text:
                        self._history.append(
                            {
                                "id": event.get("messageId") or f"msg_{uuid.uuid4().hex}",
                                "role": "assistant",
                                "content": assistant_text,
                            }
                        )
                    assistant = None
                    assistant_text = ""
                elif event_type == "TOOL_CALL_START":
                    block = ToolBlock(event.get("toolCallName") or "tool")
                    tool_blocks[event.get("toolCallId", "")] = block
                    self._mount(block)
                elif event_type == "TOOL_CALL_ARGS":
                    call_id = event.get("toolCallId", "")
                    tool_args[call_id] = tool_args.get(call_id, "") + (event.get("delta") or "")
                    block = tool_blocks.get(call_id)
                    if block is not None:
                        block.set_args(tool_args[call_id])
                elif event_type == "TOOL_CALL_RESULT":
                    block = tool_blocks.get(event.get("toolCallId", ""))
                    if block is not None:
                        block.set_result(event.get("content") or "")
                    self._phase_started = time.monotonic()
                elif event_type == "RUN_FINISHED":
                    usage_list = event.get("usage") or []
                    if usage_list:
                        usage = usage_list[0] or {}
                elif event_type == "RUN_ERROR":
                    self._mount(ErrorBlock(event.get("message") or "run failed"))
        except ClawClientError as exc:
            self._mount(ErrorBlock(str(exc)))
        except asyncio.CancelledError:
            raise
        finally:
            elapsed = time.monotonic() - started
            self._active_run_id = None
            self._running = False
            model = usage.get("model") or app.model
            provider = usage.get("provider")
            tokens_in = int(usage.get("inputTokens") or 0)
            tokens_out = int(usage.get("outputTokens") or 0)
            if tokens_out:
                self._context_tokens = tokens_in + tokens_out
            rate = tokens_out / elapsed if tokens_out and elapsed > 0 else None
            self._mount(
                UsageLine(
                    mode=app.mode,
                    model=model,
                    elapsed=elapsed,
                    tokens_per_second=rate,
                )
            )
            if model != app.model:
                app.model = model
            if provider:
                app.provider = provider
            self._update_context()
            try:
                prompt = self.query_one(PromptBox)
                prompt.set_model(app.model, app.provider)
                prompt.focus_input()
            except NoMatches:
                pass
