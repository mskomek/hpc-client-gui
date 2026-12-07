"""Bounded retry policy for establishing SSH sessions."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class ConnectionAttemptCancelled(RuntimeError):
    """Raised when a cancelled connection must not begin another retry."""


def retry_connection(
    operation: Callable[[], T],
    *,
    attempts: int,
    on_retry: Callable[[str], None],
    non_retryable: tuple[type[BaseException], ...] = (),
    delay_seconds: float = 1.0,
    is_cancelled: Callable[[], bool] | None = None,
    describe: Callable[[BaseException], str] | None = None,
) -> T:
    """Retry a failed connection operation a bounded number of times."""
    limit = max(1, min(5, int(attempts)))
    for attempt in range(1, limit + 1):
        if is_cancelled is not None and is_cancelled():
            raise ConnectionAttemptCancelled("connection cancelled")
        try:
            result = operation()
        except Exception as exc:
            if is_cancelled is not None and is_cancelled():
                raise ConnectionAttemptCancelled("connection cancelled") from exc
            if attempt >= limit or isinstance(exc, non_retryable):
                raise
            reason = type(exc).__name__
            if describe is not None:
                try:
                    reason = describe(exc) or reason
                except Exception:
                    pass
            on_retry(
                f"SSH: connection attempt {attempt}/{limit} failed; "
                f"retrying in {delay_seconds:g} second(s) ({reason})"
            )
            time.sleep(delay_seconds)
            continue
        if is_cancelled is not None and is_cancelled():
            raise ConnectionAttemptCancelled("connection cancelled")
        return result
    raise RuntimeError("unreachable SSH retry state")
