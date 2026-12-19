"""MCP server tool discovery and wrapping."""

from __future__ import annotations

import json
import logging
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

from pop.types import ToolDefinition

logger = logging.getLogger(__name__)


def _sanitize(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in name)


async def load_mcp_tools(config_path: str | None, stack: AsyncExitStack) -> list[ToolDefinition]:
    """Connect configured MCP servers and expose their tools to pop."""

    if not config_path:
        return []
    path = Path(config_path)
    if not path.exists():
        logger.warning("MCP config does not exist: %s", path)
        return []
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        logger.exception("Failed to parse MCP config: %s", path)
        return []

    servers = config.get("mcpServers") or {}
    if not isinstance(servers, dict):
        logger.warning("MCP config 'mcpServers' must be an object")
        return []

    try:
        from mcp import Client
        from mcp.client.stdio import StdioServerParameters
    except ImportError:
        logger.warning("MCP SDK is not installed; MCP servers are disabled.")
        return []

    tools: list[ToolDefinition] = []
    for server_name, server_config in servers.items():
        if not isinstance(server_config, dict):
            continue
        try:
            if server_config.get("url"):
                server: Any = str(server_config["url"])
            else:
                command = server_config.get("command")
                if not command:
                    logger.warning("MCP server %s has no command or url", server_name)
                    continue
                server = StdioServerParameters(
                    command=str(command),
                    args=[str(arg) for arg in server_config.get("args") or []],
                    env=server_config.get("env") or None,
                    cwd=server_config.get("cwd"),
                )
            client = await stack.enter_async_context(Client(server))
            listing = await client.list_tools()
        except Exception:
            logger.exception("Failed to connect to MCP server %s", server_name)
            continue

        for tool in listing.tools:
            tools.append(_build_tool(server_name, client, tool))
    return tools


def _build_tool(server_name: str, client: Any, tool: Any) -> ToolDefinition:
    input_schema = dict(getattr(tool, "input_schema", None) or {"type": "object", "properties": {}})

    async def _call(**kwargs: Any) -> str:
        result = await client.call_tool(tool.name, kwargs)
        parts: list[str] = []
        for block in result.content:
            text = getattr(block, "text", None)
            if text is not None:
                parts.append(str(text))
            else:
                dump = getattr(block, "model_dump_json", None)
                parts.append(dump() if callable(dump) else str(block))
        output = "\n".join(parts)
        if getattr(result, "is_error", False):
            raise RuntimeError(output or f"MCP tool '{tool.name}' failed")
        return output

    name = f"{_sanitize(server_name)}__{_sanitize(tool.name)}"
    return ToolDefinition(
        name=name,
        description=getattr(tool, "description", None) or tool.name,
        parameters=input_schema,
        function=_call,
        is_async=True,
    )
