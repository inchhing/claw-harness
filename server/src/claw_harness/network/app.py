"""FastAPI application factory and lifecycle wiring."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from claw_harness.agent.extensions.registry import ExtensionRegistry
from claw_harness.agent.factory import build_runtime
from claw_harness.agent.gateway import AgentGateway
from claw_harness.agent.runtime import AgentRuntime
from claw_harness.config import Settings
from claw_harness.network.errors import register_exception_handlers
from claw_harness.network.routes import router
from claw_harness.store.repository import SQLiteStore


def create_app(
    settings: Settings | None = None,
    *,
    runtime: AgentRuntime | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = SQLiteStore(settings.db_path)
        store.mark_running_runs_interrupted()
        registry = ExtensionRegistry()
        await registry.load(
            skills_dir=settings.skills_dir,
            mcp_config=settings.mcp_config,
        )
        active_runtime = runtime if runtime is not None else build_runtime(settings, registry)
        gateway = AgentGateway(store, active_runtime)
        app.state.settings = settings
        app.state.store = store
        app.state.registry = registry
        app.state.gateway = gateway
        try:
            yield
        finally:
            await gateway.shutdown()
            await registry.aclose()
            store.close()

    app = FastAPI(title="Claw Harness", version="1.0", lifespan=lifespan)
    register_exception_handlers(app)
    app.include_router(router)
    return app
