"""Item-scoped cancellation and resource registration for transfer workers."""

from __future__ import annotations

import logging
from threading import Lock, Thread
from typing import Callable


_log = logging.getLogger("hpc_gui.transfer")


class TransferContext:
    """Cancellation fence shared by one item and its protocol resources."""

    def __init__(self, item_id: str, phase_callback: Callable[[str], None] | None = None):
        self.item_id = item_id
        self._phase_callback = phase_callback
        self._lock = Lock()
        self._resources: dict[int, object] = {}
        self._closed_resources: set[int] = set()
        self._cancelled = False
        self._cancel_logged = False

    @property
    def cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    def check_cancelled(self) -> None:
        if self.cancelled:
            raise TransferAborted("transfer cancelled")

    def claim_cancel_log(self) -> bool:
        with self._lock:
            if self._cancel_logged:
                return False
            self._cancel_logged = True
            return True

    def set_phase(self, phase: str) -> None:
        if self._phase_callback is not None:
            try:
                self._phase_callback(str(phase))
            except Exception:
                _log.debug("transfer phase logging failed item=%s", self.item_id)

    def register_handle(self, handle: object) -> None:
        """Track one item-owned socket/channel; late registration aborts promptly."""
        with self._lock:
            cancelled = self._cancelled
            if not cancelled:
                self._resources[id(handle)] = handle
        if cancelled:
            self._close_resource(handle)

    def release_handle(self, handle: object) -> None:
        with self._lock:
            self._resources.pop(id(handle), None)

    def abort(self) -> None:
        """Idempotently request abort without blocking the caller (often wx)."""
        with self._lock:
            if self._cancelled:
                return
            self._cancelled = True
            resources = tuple(self._resources.values())
        if resources:
            Thread(target=self._close_many, args=(resources,), daemon=True,
                   name=f"transfer-abort-{self.item_id[:8]}").start()

    def _close_many(self, resources: tuple[object, ...]) -> None:
        for handle in resources:
            self._close_resource(handle)

    def _close_resource(self, handle: object) -> None:
        with self._lock:
            marker = id(handle)
            if marker in self._closed_resources:
                return
            self._closed_resources.add(marker)
        shutdown = getattr(handle, "shutdown", None)
        if callable(shutdown):
            try:
                import socket
                shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
        close = getattr(handle, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass


class TransferAborted(Exception):
    """Internal signal for a worker released by its item-scoped abort."""
