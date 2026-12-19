"""Agent runtime construction from server settings."""

from __future__ import annotations

from claw_harness.agent.extensions.registry import ExtensionRegistry
from claw_harness.agent.runtime import AgentRuntime, PopAgentRuntime
from claw_harness.config import Settings


def build_runtime(settings: Settings, registry: ExtensionRegistry) -> AgentRuntime:
    return PopAgentRuntime(settings, registry)
