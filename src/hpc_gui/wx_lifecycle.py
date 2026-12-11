"""wx lifecycle model for updates, splash, tray notifications, and shutdown."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Event, RLock, Thread
from typing import Callable


@dataclass(frozen=True)
class UpdateProgress:
    percent: int = 0
    downloaded: int = 0
    total: int = 0
    phase: str = "idle"


class WxLifecycleController:
    # Bounded-shutdown budget (W55 PKGREG-SHUTDOWN-BISTABLE-NON-TERMINATION).
    # Each registered cleanup runs on a daemon thread with this join timeout
    # so one blocking network/native teardown cannot hold process exit.
    CLEANUP_TIMEOUT_S = 2.0

    def __init__(self, *, tray_notify: Callable[[str], None] | None = None) -> None:
        self.progress = UpdateProgress()
        self.cancel_token = Event()
        self.tray_notify = tray_notify
        self._notified_jobs: set[str] = set()
        self._cleanup: list[tuple[Callable[[], None], bool]] = []
        self._cleanup_lock = RLock()
        self.splash_message = ""
        self.shutdown_started = False
        self.cleanup_complete = False
        self.cleanup_timed_out = False
        # Only callable identity and error type; exception messages may contain secrets.
        self.cleanup_failures: list[dict[str, str]] = []

    def set_splash(self, message: str) -> str:
        self.splash_message = str(message)
        return self.splash_message

    def begin_update(self, phase: str = "checking") -> None:
        self.cancel_token.clear()
        self.progress = UpdateProgress(0, 0, 0, phase)

    def update_progress(self, downloaded: int, total: int, phase: str = "downloading") -> UpdateProgress:
        total = max(0, int(total))
        downloaded = max(0, int(downloaded))
        percent = min(100, int(downloaded * 100 / total)) if total else 0
        self.progress = UpdateProgress(percent, downloaded, total, phase)
        return self.progress

    def cancel_update(self) -> None:
        self.cancel_token.set()
        self.progress = UpdateProgress(self.progress.percent, self.progress.downloaded, self.progress.total, "cancelled")

    def register_cleanup(self, cleanup: Callable[[], None], *, worker_safe: bool = False) -> None:
        """Register teardown with its thread-affinity contract.

        UI/native-window cleanup runs on the caller (normally wx's main
        thread). Only callbacks explicitly marked worker-safe use the bounded
        daemon-worker path.
        """
        with self._cleanup_lock:
            if not self.shutdown_started:
                if any(self._same_cleanup(callback, cleanup) for callback, _safe in self._cleanup):
                    return
                self._cleanup.append((cleanup, worker_safe))
                return
            # Keep shutdown's final completion write behind this cleanup. A
            # concurrent shutdown can therefore not return while a late
            # worker-safe resource is still waiting to be disposed.
            label = str(getattr(cleanup, "__qualname__", type(cleanup).__name__))
            if worker_safe:
                outcome = {}
                worker = Thread(target=self._run_cleanup, args=(cleanup, outcome), daemon=True)
                worker.start()
                worker.join(timeout=self.CLEANUP_TIMEOUT_S)
                if worker.is_alive():
                    self.cleanup_timed_out = True
                    self.cleanup_failures.append({"callback": label, "error_type": "TimeoutError"})
                elif outcome.get("failed"):
                    self.cleanup_failures.append({"callback": label, "error_type": outcome["error_type"]})
            else:
                outcome = {}
                self._run_cleanup(cleanup, outcome)
                if outcome.get("failed"):
                    self.cleanup_failures.append({"callback": label, "error_type": outcome["error_type"]})
            if self.shutdown_started and self.cleanup_complete and self.cleanup_failures:
                self.cleanup_complete = False

    def unregister_cleanup(self, cleanup: Callable[[], None]) -> None:
        with self._cleanup_lock:
            if not self.shutdown_started:
                self._cleanup[:] = [
                    (callback, safe)
                    for callback, safe in self._cleanup
                    if not self._same_cleanup(callback, cleanup)
                ]

    @staticmethod
    def _same_cleanup(left: Callable[[], None], right: Callable[[], None]) -> bool:
        if left is right:
            return True
        left_owner = getattr(left, "__self__", None)
        right_owner = getattr(right, "__self__", None)
        left_function = getattr(left, "__func__", None)
        return (
            left_owner is not None
            and left_owner is right_owner
            and left_function is not None
            and left_function is getattr(right, "__func__", None)
        )

    def set_tray_notifier(self, notifier: Callable[[str], None] | None) -> None:
        self.tray_notify = notifier

    def notify_job(self, message: str, *, job_id: str | None = None) -> bool:
        if self.tray_notify is None:
            return False
        if job_id is not None and str(job_id) in self._notified_jobs:
            return False
        if job_id is not None:
            self._notified_jobs.add(str(job_id))
        self.tray_notify(str(message))
        return True

    def shutdown(self) -> None:
        with self._cleanup_lock:
            if self.shutdown_started:
                return
            self.shutdown_started = True
            cleanups = tuple(reversed(self._cleanup))
            self._cleanup.clear()
        complete = True
        for cleanup, worker_safe in cleanups:
            label = str(getattr(cleanup, "__qualname__", type(cleanup).__name__))
            if not worker_safe:
                try:
                    cleanup()
                except Exception as exc:
                    complete = False
                    self.cleanup_failures.append({"callback": label, "error_type": type(exc).__name__})
                continue
            outcome = {}
            worker = Thread(target=self._run_cleanup, args=(cleanup, outcome), daemon=True)
            worker.start()
            worker.join(timeout=self.CLEANUP_TIMEOUT_S)
            if worker.is_alive():
                complete = False
                self.cleanup_timed_out = True
                self.cleanup_failures.append({"callback": label, "error_type": "TimeoutError"})
            elif outcome.get("failed"):
                complete = False
                self.cleanup_failures.append({"callback": label, "error_type": outcome["error_type"]})
        with self._cleanup_lock:
            self.cleanup_complete = complete and not self.cleanup_failures

    @staticmethod
    def _run_cleanup(cleanup: Callable[[], None], outcome: dict | None = None) -> None:
        try:
            cleanup()
        except Exception as exc:
            if outcome is not None:
                outcome["failed"] = True
                outcome["error_type"] = type(exc).__name__


__all__ = ["UpdateProgress", "WxLifecycleController"]
