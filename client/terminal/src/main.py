"""Command-line entry point for the Claw Harness terminal UI."""

from __future__ import annotations

import argparse
import os

from claw_tui import __version__
from claw_tui.app import ClawTuiApp

DEFAULT_SERVER = "http://127.0.0.1:8000"
DEFAULT_MODEL = "gpt-4o-mini"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="claw-tui",
        description="Terminal UI for Claw Harness",
    )
    parser.add_argument(
        "--server",
        default=os.environ.get("CLAW_SERVER", DEFAULT_SERVER),
        help="Claw Harness server base URL (default: %(default)s)",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("CLAW_MODEL", DEFAULT_MODEL),
        help="Model label shown in the prompt (default: %(default)s)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"claw-harness-tui {__version__}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    ClawTuiApp(server_url=args.server, model=args.model).run()


if __name__ == "__main__":
    main()
