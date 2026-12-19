"""Extension registry combining skills and MCP tools."""

from __future__ import annotations

from contextlib import AsyncExitStack

from pop.types import ToolDefinition

from claw_harness.agent.extensions.mcp import load_mcp_tools
from claw_harness.agent.extensions.skills import load_skills


class ExtensionRegistry:
    """Owns loaded skills, MCP tools and their connection lifecycle."""

    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._instructions: list[str] = []
        self._tools: list[ToolDefinition] = []
        self._loaded = False

    async def load(
        self,
        *,
        skills_dir: str | None = None,
        mcp_config: str | None = None,
    ) -> None:
        if self._loaded:
            return
        self._instructions = load_skills(skills_dir)
        self._tools = await load_mcp_tools(mcp_config, self._stack)
        self._loaded = True

    def register_tool(self, tool: ToolDefinition) -> None:
        self._tools = [*self._tools, tool]

    def add_instructions(self, text: str) -> None:
        if text.strip():
            self._instructions = [*self._instructions, text.strip()]

    @property
    def tools(self) -> list[ToolDefinition]:
        return list(self._tools)

    def build_instructions(self, base: str = "") -> str:
        blocks: list[str] = []
        if base.strip():
            blocks.append(base.strip())
        blocks.extend(block.strip() for block in self._instructions if block.strip())
        return "\n\n".join(blocks)

    async def aclose(self) -> None:
        await self._stack.aclose()
        self._tools = []
        self._loaded = False
