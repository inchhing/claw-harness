"""Server configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Runtime settings for the gateway server."""

    host: str = "127.0.0.1"
    port: int = 8000
    db_path: str = "claw-harness.db"
    model: str = "openai:gpt-4o-mini"
    instructions: str = "You are Claw Harness, a concise and helpful assistant."
    max_steps: int = 10
    skills_dir: str | None = None
    mcp_config: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            host=_env("CLAW_HOST", "127.0.0.1") or "127.0.0.1",
            port=_env_int("CLAW_PORT", 8000),
            db_path=_env("CLAW_DB_PATH", "claw-harness.db") or "claw-harness.db",
            model=_env("CLAW_MODEL", "openai:gpt-4o-mini") or "openai:gpt-4o-mini",
            instructions=_env("CLAW_INSTRUCTIONS", cls.instructions) or cls.instructions,
            max_steps=_env_int("CLAW_MAX_STEPS", 10),
            skills_dir=_env("CLAW_SKILLS_DIR"),
            mcp_config=_env("CLAW_MCP_CONFIG"),
        )
