"""Internal runtime events emitted by agent runtimes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextDelta:
    delta: str


@dataclass(frozen=True)
class ToolStep:
    step_index: int
    tool_call_id: str
    tool_name: str
    arguments: str
    result: str
    is_error: bool = False


@dataclass(frozen=True)
class RunCompleted:
    output: str
    provider: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0


RuntimeEvent = TextDelta | ToolStep | RunCompleted
