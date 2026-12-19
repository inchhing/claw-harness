"""Skill loading from markdown files."""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def load_skills(directory: str | None) -> list[str]:
    """Load markdown skill files as instruction blocks."""

    if not directory:
        return []
    root = Path(directory)
    if not root.exists():
        logger.warning("Skills directory does not exist: %s", root)
        return []
    if not root.is_dir():
        logger.warning("Skills path is not a directory: %s", root)
        return []

    blocks: list[str] = []
    for path in sorted(root.rglob("*.md")):
        try:
            content = path.read_text(encoding="utf-8").strip()
        except OSError:
            logger.exception("Failed to read skill file: %s", path)
            continue
        if not content:
            continue
        relative = path.relative_to(root).as_posix()
        blocks.append(f"## Skill: {relative}\n\n{content}")
    return blocks
