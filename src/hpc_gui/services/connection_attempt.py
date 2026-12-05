"""Own the transport handle for one in-flight GUI connection attempt."""

from __future__ import annotations

from threading import Event, Lock
from typing import Any


class ActiveConnectionAttempt:
    """Allow Cancel to close only the SSH client owned by one attempt."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._resource: Any = None
        self.cancel_event = Event()

    def is_cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def register(self, resource: Any) -> bool:
        """Register a closeable resource, or close it if cancellation won."""
        with self._lock:
            if self.cancel_event.is_set():
                cancelled = True
            else:
                self._resource = resource
                cancelled = False
        if cancelled:
            self._close(resource)
            return False
        return True

    def clear(self, resource: Any) -> None:
        """Forget the resource only when it still belongs to this attempt."""
        with self._lock:
            if self._resource is resource:
                self._resource = None

    def cancel(self) -> None:
        """Mark this attempt cancelled and close its current transport."""
        with self._lock:
            self.cancel_event.set()
            resource = self._resource
            self._resource = None
        self._close(resource)

    @staticmethod
    def _close(resource: Any) -> None:
        close = getattr(resource, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass


__all__ = ["ActiveConnectionAttempt"]
