"""Uvicorn entry point for the Claw Harness server."""

from __future__ import annotations

import uvicorn

from claw_harness.config import Settings


def main() -> None:
    settings = Settings.from_env()
    uvicorn.run(
        "claw_harness.network.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
    )


if __name__ == "__main__":
    main()
