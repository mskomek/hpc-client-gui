"""Status snapshot for the embedded VcXsrv owner (piece 3)."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["EmbeddedXStatus"]


@dataclass(frozen=True)
class EmbeddedXStatus:
    """Snapshot for the UI (piece 3): what the embedded server is doing."""

    available: bool
    source: str | None = None
    running: bool = False
    display: str | None = None
    last_error: str = ""
