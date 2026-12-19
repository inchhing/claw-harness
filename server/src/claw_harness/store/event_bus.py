"""In-memory event channel used to stream a run to its SSE response."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

_SENTINEL = object()


class RunEventChannel:
    """Per-run queue bridging the background run task and the SSE response."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[Any] = asyncio.Queue()
        self._closed = False

    def publish(self, event: Any) -> None:
        self._queue.put_nowait(event)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._queue.put_nowait(_SENTINEL)

    async def events(self) -> AsyncIterator[Any]:
        while True:
            item = await self._queue.get()
            if item is _SENTINEL:
                break
            yield item
