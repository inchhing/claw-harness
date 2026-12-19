"""Widgets and renderable helpers for the Claw Harness terminal UI."""

from __future__ import annotations

import inspect
from dataclasses import dataclass

from rich.markdown import Markdown as RichMarkdown
from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Container, Vertical
from textual.widgets import Input, Static

CONTEXT_WINDOW = 128_000

LOGO = [
    "####.#....gggg.#...#...#..#.####.####.#..#.gggg.####.####",
    "#....#.......g.#...#...#..#....#.#DD#.##.#.g..g.#....#...",
    "#DDD.#....gggg.#.#.#...####.####.####.#.##.gggg.####.####",
    "#DDD.#....gffg.#.#.#...#DD#.#DD#.#DD#.#DD#.gfff.DDD#.DDD#",
    "####.####.gggg..#.#....#DD#.####.#DD#.#DD#.gggg.####.####",
]

LOGO_COLORS = {
    "#": "#eeeeee",
    "g": "#808080",
    "D": "#434343",
    "f": "#282828",
}


def logo() -> Text:
    rows = list(LOGO)
    if len(rows) % 2:
        rows.append("." * len(rows[0]))
    text = Text()
    for index in range(0, len(rows), 2):
        if index:
            text.append("\n")
        top_row, bottom_row = rows[index], rows[index + 1]
        for top, bottom in zip(top_row, bottom_row):
            top_color = LOGO_COLORS.get(top)
            bottom_color = LOGO_COLORS.get(bottom)
            if top_color is None and bottom_color is None:
                text.append(" ")
            elif top_color is not None and bottom_color is not None:
                if top_color == bottom_color:
                    text.append("█", style=Style(color=top_color))
                else:
                    text.append("▀", style=Style(color=top_color, bgcolor=bottom_color))
            elif top_color is not None:
                text.append("▀", style=Style(color=top_color))
            else:
                text.append("▄", style=Style(color=bottom_color))
    return text


def status_text(online: bool, server_url: str) -> Text:
    text = Text()
    if online:
        text.append("● ", style="bold #3fb950")
        text.append("Server online", style="#9a9a9a")
    else:
        text.append("○ ", style="#d29922")
        text.append("Server offline", style="#9a9a9a")
    text.append(f"   {server_url}", style="#666666")
    return text


def menu_bar(online: bool) -> Text:
    text = Text()
    if online:
        text.append("✓ ", style="#7fd88f")
    else:
        text.append("✗ ", style="#f85149")
    text.append("Server", style="#808080")
    text.append("  ○ ", style="#5a5a5a")
    text.append("Commands", style="#808080")
    text.append("  New session  Quit", style="#808080")
    return text


def hints_text(show_agents: bool = True) -> Text:
    text = Text()
    if show_agents:
        text.append("shift+tab", style="bold #f0f0f0")
        text.append(" agents  ", style="#8a8a8a")
    text.append("ctrl+p", style="bold #f0f0f0")
    text.append(" commands", style="#8a8a8a")
    return text


def mcp_name() -> Text:
    text = Text()
    text.append("● ", style="bold #3fb950")
    text.append("claw-harness", style="#f0f0f0")
    return text


def connection_text(online: bool) -> Text:
    return Text(
        "Connected" if online else "Disconnected",
        style="#3fb950" if online else "#f85149",
    )


def format_tokens(tokens: int) -> str:
    return f"{tokens / 1000:.1f}K" if tokens >= 1000 else str(tokens)


def context_percent(tokens: int) -> int:
    return min(100, round(tokens * 100 / CONTEXT_WINDOW))


@dataclass(frozen=True)
class SlashCommand:
    name: str
    description: str
    action: str


SLASH_COMMANDS = (
    SlashCommand("/agents", "Switch agent", "cycle_mode"),
    SlashCommand("/clear", "Clear session", "new_session"),
    SlashCommand("/commands", "Toggle command sidebar", "toggle_sidebar"),
    SlashCommand("/quit", "Quit Claw Harness", "quit"),
)


class SlashMenu(Container):
    """Command list shown above the prompt while the input starts with a slash."""

    def __init__(self) -> None:
        super().__init__(classes="slash-menu")

    def compose(self) -> ComposeResult:
        with Container(classes="slash-panel"):
            for _ in SLASH_COMMANDS:
                yield Static(classes="slash-option")

    def set_state(self, matches: list[SlashCommand], highlighted: int) -> None:
        rows = list(self.query(".slash-option"))
        for row, command in zip(rows, SLASH_COMMANDS):
            visible = command in matches
            row.display = visible
            if visible:
                selected = matches.index(command) == highlighted
                row.set_class(selected, "-selected")
                row.update(self._row_text(command, selected))

    def _row_text(self, command: SlashCommand, selected: bool) -> Text:
        text = Text()
        padding = " " * max(1, 24 - len(command.name))
        if selected:
            text.append(command.name, style="bold #1c1c1c")
            text.append(padding + command.description, style="#1c1c1c")
        else:
            text.append(command.name, style="#f2f2f2")
            text.append(padding + command.description, style="#8a8a8a")
        return text


class PromptInput(Input):
    def __init__(self, box: "PromptBox", **kwargs) -> None:
        super().__init__(**kwargs)
        self._box = box

    async def _on_key(self, event: events.Key) -> None:
        if self._box.handle_menu_key(event.key):
            event.stop()
            event.prevent_default()
            return
        await super()._on_key(event)


def invoke_app_action(widget, action: str) -> None:
    callback = getattr(widget.app, f"action_{action}", None)
    if callback is None:
        return
    result = callback()
    if inspect.isawaitable(result):
        widget.run_worker(result)


class PromptBox(Container):
    """Prompt input with the active agent mode, model line and slash menu."""

    def __init__(self, *, placeholder: str, mode: str, model: str, provider: str) -> None:
        super().__init__(classes="prompt-box")
        self._placeholder = placeholder
        self._mode = mode
        self._model = model
        self._provider = provider
        self._matches: list[SlashCommand] = []
        self._highlighted = 0
        self._menu_visible = False

    def compose(self) -> ComposeResult:
        yield SlashMenu()
        with Container(classes="prompt-field"):
            with Container(classes="prompt-surface"):
                yield PromptInput(
                    self,
                    placeholder=self._placeholder,
                    compact=True,
                    classes="prompt-input",
                )
                yield Static(self._meta_text(), classes="prompt-meta")

    def _meta_text(self) -> Text:
        text = Text()
        text.append(self._mode, style="#5b9bf3")
        text.append(" · ", style="#666666")
        text.append(self._model, style="#f0f0f0")
        text.append("  " + self._provider, style="#6b6b6b")
        return text

    @property
    def input(self) -> PromptInput:
        return self.query_one(".prompt-input", PromptInput)

    @property
    def menu(self) -> SlashMenu:
        return self.query_one(SlashMenu)

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input is self.query_one(".prompt-input", PromptInput):
            self._refresh_menu(event.value)

    def _refresh_menu(self, value: str) -> None:
        if not value.startswith("/") or any(character.isspace() for character in value):
            self._hide_menu()
            return
        prefix = value.lower()
        matches = [command for command in SLASH_COMMANDS if command.name.startswith(prefix)]
        if not matches:
            self._hide_menu()
            return
        if matches != self._matches:
            self._matches = matches
            self._highlighted = 0
        self.menu.set_state(matches, self._highlighted)
        self.menu.display = True
        self._menu_visible = True

    def _hide_menu(self) -> None:
        self._menu_visible = False
        self.menu.display = False

    def close_menu(self) -> bool:
        if not self._menu_visible:
            return False
        self._hide_menu()
        return True

    def handle_menu_key(self, key: str) -> bool:
        if not self._menu_visible:
            return False
        if key == "up":
            self._highlighted = (self._highlighted - 1) % len(self._matches)
            self.menu.set_state(self._matches, self._highlighted)
            return True
        if key == "down":
            self._highlighted = (self._highlighted + 1) % len(self._matches)
            self.menu.set_state(self._matches, self._highlighted)
            return True
        if key == "enter":
            self._execute_selected()
            return True
        if key == "escape":
            self._hide_menu()
            return True
        return False

    def _execute_selected(self) -> None:
        command = self._matches[self._highlighted]
        self.input.value = ""
        self._hide_menu()
        invoke_app_action(self, command.action)

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self.query_one(".prompt-meta", Static).update(self._meta_text())

    def set_model(self, model: str, provider: str | None = None) -> None:
        self._model = model
        if provider is not None:
            self._provider = provider
        self.query_one(".prompt-meta", Static).update(self._meta_text())

    def focus_input(self) -> None:
        self.input.focus()


SIDEBAR_COMMANDS = (
    ("New session", "ctrl+n", "new_session"),
    ("Cycle agent mode", "shift+tab", "cycle_mode"),
    ("Toggle commands", "ctrl+p", "toggle_sidebar"),
    ("Quit", "ctrl+q", "quit"),
)


class CommandSidebar(Vertical):
    """Left sidebar listing application commands."""

    can_focus = True

    def __init__(self) -> None:
        super().__init__(classes="command-sidebar")
        self._highlighted = 0

    def compose(self) -> ComposeResult:
        yield Static("Commands", classes="section-title")
        with Vertical(classes="sidebar-section"):
            for _ in SIDEBAR_COMMANDS:
                yield Static(classes="sidebar-row")

    def on_mount(self) -> None:
        self._refresh()

    def on_key(self, event: events.Key) -> None:
        if event.key == "up":
            self._highlighted = (self._highlighted - 1) % len(SIDEBAR_COMMANDS)
            self._refresh()
            event.stop()
            event.prevent_default()
        elif event.key == "down":
            self._highlighted = (self._highlighted + 1) % len(SIDEBAR_COMMANDS)
            self._refresh()
            event.stop()
            event.prevent_default()
        elif event.key == "enter":
            self._execute()
            event.stop()
            event.prevent_default()

    def show(self) -> None:
        self.display = True
        self._highlighted = 0
        self._refresh()
        self.focus()

    def hide(self) -> None:
        self.display = False

    def _refresh(self) -> None:
        rows = list(self.query(".sidebar-row"))
        for index, (row, (name, hint, _action)) in enumerate(zip(rows, SIDEBAR_COMMANDS)):
            selected = index == self._highlighted
            row.set_class(selected, "-selected")
            text = Text()
            padding = " " * max(1, 19 - len(name))
            if selected:
                text.append(name, style="bold #f0f0f0")
                text.append(padding + hint, style="#cfcfcf")
            else:
                text.append(name, style="#cfcfcf")
                text.append(padding + hint, style="#6b6b6b")
            row.update(text)

    def _execute(self) -> None:
        _name, _hint, action = SIDEBAR_COMMANDS[self._highlighted]
        invoke_app_action(self, action)


class UserMessage(Static):
    def __init__(self, content: str) -> None:
        super().__init__(Text(content, style="#eeeeee"), classes="user-message")


class ThoughtBlock(Static):
    def __init__(self, elapsed_ms: int) -> None:
        super().__init__(
            Text(f"Thought: {elapsed_ms}ms", style="#97682c"),
            classes="thought-block",
        )


class ToolBlock(Static):
    def __init__(self, name: str) -> None:
        super().__init__(classes="tool-block")
        self._name = name
        self._args = ""
        self._result = ""
        self.update(self._tool_text())

    def _tool_text(self) -> Text:
        text = Text()
        text.append(f"$ {self._name}", style="bold #f0f0f0")
        if self._args:
            text.append(" " + self._args, style="#cfcfcf")
        if self._result:
            text.append("\n" + self._result, style="#9a9a9a")
        return text

    def set_args(self, args: str) -> None:
        self._args = args
        self.update(self._tool_text())

    def set_result(self, result: str) -> None:
        body = result.strip()
        if len(body) > 600:
            body = body[:600] + "…"
        self._result = body
        self.update(self._tool_text())


class AssistantBlock(Static):
    def __init__(self) -> None:
        super().__init__("", classes="assistant-block")
        self._text = ""

    def append_delta(self, delta: str) -> None:
        self._text += delta
        self.update(RichMarkdown(self._text))


class ErrorBlock(Static):
    def __init__(self, message: str) -> None:
        text = Text()
        text.append("! ", style="bold #f85149")
        text.append(message, style="#f85149")
        super().__init__(text, classes="error-block")


class UsageLine(Static):
    def __init__(
        self,
        *,
        mode: str,
        model: str,
        elapsed: float,
        tokens_per_second: float | None,
    ) -> None:
        text = Text()
        text.append(mode, style="#5b9bf3")
        text.append(" · ", style="#666666")
        text.append(model, style="#eeeeee")
        text.append(f" · {elapsed:.1f}s", style="#777777")
        if tokens_per_second is not None:
            text.append(f" · {tokens_per_second:.1f} tok/s", style="#777777")
        super().__init__(text, classes="usage-line")
