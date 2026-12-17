"""Hardening helpers for the embedded VcXsrv start (piece 8).

Keeps ``embedded_xserver.py`` under the file-size limit: auth-file
readback, per-display log path and the ``Failed to open authorization file``
log check live here. No cookie values are ever logged.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

AUTH_READBACK_TIMEOUT_SECONDS = 1.0
AUTH_READBACK_POLL_SECONDS = 0.05
AUTH_LOG_FAILURE_MARKER = "Failed to open authorization file"

Clock = Callable[[], float]
Sleeper = Callable[[float], None]


def per_display_log_path(log_dir: Path, display: int, suffix: str) -> Path:
    """Per-attempt VcXsrv log file sharing the auth file's random suffix."""
    return Path(log_dir) / f"vcxsrv-{int(display)}-{str(suffix)}.log"


def sweep_old_display_logs(log_dir: Path) -> int:
    """Best-effort delete of old ``vcxsrv-*.log`` files (files in use stay)."""
    try:
        files = list(Path(log_dir).glob("vcxsrv-*.log"))
    except Exception:
        return 0
    removed = 0
    for path in files:
        try:
            path.unlink(missing_ok=True)
            removed += 1
        except Exception:
            continue
    return removed


def reset_display_log(path: Path) -> None:
    """Delete (or truncate) the per-display log before a fresh attempt."""
    try:
        Path(path).unlink(missing_ok=True)
    except Exception:
        pass


def verify_auth_file_readback(
    path: Path,
    expected: bytes,
    clock: Clock | None = None,
    sleep: Sleeper | None = None,
) -> bool:
    """Read ``path`` back until it matches ``expected`` (up to ~1 s).

    Retries every 50 ms to tolerate a briefly locked file (antivirus).
    Returns True on a byte-identical readback, False otherwise.
    """
    import time as _time

    now = clock or _time.monotonic
    pause = sleep or _time.sleep
    try:
        deadline = float(now()) + AUTH_READBACK_TIMEOUT_SECONDS
    except Exception:
        deadline = 0.0
    while True:
        try:
            actual = Path(path).read_bytes()
        except Exception:
            actual = b""
        if actual == expected:
            return True
        try:
            current = float(now())
        except Exception:
            return False
        if current >= deadline:
            return False
        try:
            pause(AUTH_READBACK_POLL_SECONDS)
        except Exception:
            pass


def log_indicates_auth_failure(path: Path) -> bool:
    """True when the VcXsrv log reports it could not open the auth file."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False
    return AUTH_LOG_FAILURE_MARKER in text


__all__ = [
    "AUTH_LOG_FAILURE_MARKER",
    "AUTH_READBACK_POLL_SECONDS",
    "AUTH_READBACK_TIMEOUT_SECONDS",
    "log_indicates_auth_failure",
    "per_display_log_path",
    "reset_display_log",
    "sweep_old_display_logs",
    "verify_auth_file_readback",
]
