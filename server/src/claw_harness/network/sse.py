"""AG-UI event encoding over Server-Sent Events."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Any

from ag_ui.core import BaseEvent
from ag_ui.encoder import EventEncoder


async def encode_sse(
    events: AsyncIterator[BaseEvent],
    *,
    keepalive_interval: float = 15.0,
) -> AsyncIterator[str]:
    """Encode AG-UI events as SSE frames with optional keep-alive comments."""

    encoder = EventEncoder()
    iterator = events.__aiter__()
    pending: asyncio.Future[Any] | None = None
    try:
        while True:
            if pending is None:
                pending = asyncio.ensure_future(iterator.__anext__())
            done, _ = await asyncio.wait({pending}, timeout=keepalive_interval)
            if not done:
                yield ": keep-alive\n\n"
                continue
            try:
                event = pending.result()
            except StopAsyncIteration:
                break
            pending = None
            yield encoder.encode(event)
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
            with suppress(asyncio.CancelledError):
                await pending
