"""ANSI SGR parsing for plain text and terminal-like wx rendering."""

from __future__ import annotations

import re
from typing import TypedDict


class AnsiStyle(TypedDict):
    fg: str | None
    bg: str | None
    bold: bool


_CSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_SGR = re.compile(r"\x1b\[([0-?]*)m")
_OSC = re.compile(r"\x1b\][^\x07]*(?:\x07|\x1b\\)")
_FG = {30 + i: color for i, color in enumerate(("#000000", "#aa0000", "#00aa00", "#aa5500", "#0000aa", "#aa00aa", "#00aaaa", "#aaaaaa"))}
_BRIGHT = {90 + i: color for i, color in enumerate(("#555555", "#ff5555", "#55ff55", "#ffff55", "#5555ff", "#ff55ff", "#55ffff", "#ffffff"))}


def _initial_style() -> AnsiStyle:
    return {"fg": None, "bg": None, "bold": False}


def _apply_sgr(style: AnsiStyle, params: str) -> None:
    values = [int(part or 0) for part in params.split(";")] if params else [0]
    for code in values:
        if code == 0:
            style.update(_initial_style())
        elif code == 1:
            style["bold"] = True
        elif code == 22:
            style["bold"] = False
        elif code in _FG:
            style["fg"] = _FG[code]
        elif code in _BRIGHT:
            style["fg"] = _BRIGHT[code]
        elif 40 <= code <= 47:
            style["bg"] = _FG[code - 10]
        elif 100 <= code <= 107:
            style["bg"] = _BRIGHT[code - 10]
        elif code == 39:
            style["fg"] = None
        elif code == 49:
            style["bg"] = None


def ansi_segments(text: str) -> list[tuple[str, AnsiStyle]]:
    """Split text into SGR-styled spans; unsupported CSI controls are dropped."""
    source = _OSC.sub("", str(text or ""))
    segments: list[tuple[str, AnsiStyle]] = []
    style = _initial_style()
    cursor = 0
    for match in _CSI.finditer(source):
        if match.start() > cursor:
            segments.append((source[cursor:match.start()], dict(style)))
        sequence = match.group()
        sgr = _SGR.fullmatch(sequence)
        if sgr:
            _apply_sgr(style, sgr.group(1))
        cursor = match.end()
    if cursor < len(source):
        segments.append((source[cursor:], dict(style)))
    return segments


def strip_ansi(text: str) -> str:
    """Remove ANSI CSI/OSC controls while retaining printable text."""
    return "".join(part for part, _style in ansi_segments(text))
