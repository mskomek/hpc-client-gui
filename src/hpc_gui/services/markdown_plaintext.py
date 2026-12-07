"""Render the small Markdown subset of bundled notices as readable plain text."""

from __future__ import annotations

import re

_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_BOLD = re.compile(r"(\*\*|__)(.+?)\1")
_CODE = re.compile(r"`([^`]*)`")
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET = re.compile(r"^(\s*)[-*+]\s+(.*)$")


def _inline(text: str) -> str:
    text = _LINK.sub(r"\1", text)
    text = _BOLD.sub(r"\2", text)
    return _CODE.sub(r"\1", text)


def markdown_to_plain(text: str) -> str:
    """Strip Markdown markup while keeping headings, lists and paragraphs.

    Bundled notices are shown in a read-only text control, where raw ``#``,
    ``**`` and backticks read as noise.
    """
    lines: list[str] = []
    for line in (text or "").splitlines():
        heading = _HEADING.match(line)
        if heading:
            title = _inline(heading.group(2)).strip()
            if lines and lines[-1].strip():
                lines.append("")
            lines.append(title.upper() if len(heading.group(1)) <= 2 else title)
            continue
        bullet = _BULLET.match(line)
        if bullet:
            lines.append(f"{bullet.group(1)}• {_inline(bullet.group(2))}")
            continue
        if line.startswith(">"):
            lines.append(_inline(line.lstrip("> ").rstrip()))
            continue
        lines.append(_inline(line))
    return "\n".join(lines).strip()


__all__ = ["markdown_to_plain"]
