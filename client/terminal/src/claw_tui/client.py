"""HTTP and AG-UI SSE client for the Claw Harness server."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx


class ClawClientError(RuntimeError):
    """Raised when the server rejects a request or cannot be reached."""


class ClawClient:
    """Minimal client for the Claw Harness thread and AG-UI endpoints."""

    def __init__(self, base_url: str, *, timeout: float = 300.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(timeout, connect=5.0),
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def health(self) -> bool:
        try:
            response = await self._client.get("/health")
        except httpx.HTTPError:
            return False
        return response.status_code == 200

    async def cancel_run(self, run_id: str) -> None:
        try:
            response = await self._client.post(f"/api/v1/runs/{run_id}/cancel")
        except httpx.HTTPError as exc:
            raise ClawClientError(f"connection failed: {exc}") from exc
        if response.status_code >= 400:
            raise ClawClientError(_error_message(response))

    async def stream_run(
        self,
        *,
        thread_id: str,
        run_id: str,
        messages: list[dict[str, Any]],
    ) -> AsyncIterator[dict[str, Any]]:
        payload = {
            "threadId": thread_id,
            "runId": run_id,
            "protocolVersion": "1.0",
            "messages": messages,
        }
        try:
            async with self._client.stream("POST", "/api/v1/agent", json=payload) as response:
                if response.status_code >= 400:
                    await response.aread()
                    raise ClawClientError(_error_message(response))
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    yield json.loads(line[len("data: ") :])
        except httpx.HTTPError as exc:
            raise ClawClientError(f"connection failed: {exc}") from exc


def _error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError):
        return f"request failed with status {response.status_code}"
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict) and error.get("message"):
        message = str(error["message"])
        details = error.get("details") or {}
        errors = details.get("errors") if isinstance(details, dict) else None
        if errors:
            hints = "; ".join(
                f"{'.'.join(str(part) for part in item.get('loc', []))}: {item.get('msg', '')}"
                for item in errors
                if isinstance(item, dict)
            )
            return f"{message} ({hints})" if hints else message
        return message
    return f"request failed with status {response.status_code}"
