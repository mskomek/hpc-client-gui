from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field as dataclass_field
import inspect
from threading import Event, Lock, Thread
from typing import Callable, Iterable
from collections import deque
import os.path
import posixpath
from uuid import uuid4

from hpc_gui.services.transfer_abort import TransferAborted, TransferContext
from hpc_gui.services.transfer_lifecycle_log import log_transfer_event


@dataclass
class TransferItem:
    op: str
    src: str
    dst: str
    recursive: bool = False
    priority: str = "Normal"
    cached_size: int | None = None
    item_id: str = dataclass_field(default_factory=lambda: uuid4().hex, compare=False)
    state: str = dataclass_field(default="Pending", compare=False)
    error_class: str = dataclass_field(default="none", compare=False)
    attempt: int = dataclass_field(default=0, compare=False)

    def label(self) -> str:
        name = (self.dst or self.src).rstrip("/").split("/")[-1]
        return f"{self.op}: {name or (self.dst or self.src)}"

TRANSFER_PRIORITIES = ("Highest", "High", "Normal", "Low", "Lowest")
COMPLETED_HISTORY_LIMIT = 1000


class TransferCancelled(Exception):
    pass


class TransferController:
    """Headless transfer queue; UI layers subscribe through callbacks."""

    def __init__(
        self,
        items: Iterable[TransferItem],
        run_item: Callable[[TransferItem, Callable[[int, int], None]], None],
        *,
        parallel_limit: int = 1,
        history_limit: int = COMPLETED_HISTORY_LIMIT,
        on_queue: Callable[[str, TransferItem], None] | None = None,
        on_progress: Callable[[TransferItem, int, int], None] | None = None,
        on_start: Callable[[], None] | None = None,
        on_done: Callable[[], None] | None = None,
    ) -> None:
        self.items = self._normalize(list(items))
        self._run_item = run_item
        self.parallel_limit = max(1, min(10, int(parallel_limit or 1)))
        self._pending = list(self.items)
        self._failed: list[tuple[TransferItem, str]] = []
        # Failed directory prerequisites remain blocked across retries, even if
        # their failure rows have been removed from the visible history.
        self._failed_directories: set[tuple[str, str]] = set()
        self._completed: deque[TransferItem] = deque(maxlen=max(1, history_limit))
        self._on_queue = on_queue
        self._on_progress = on_progress
        self._on_start = on_start
        self._on_done = on_done
        self._cancel = Event()
        self._stop_after_current = Event()
        self._lock = Lock()
        self._start_lock = Lock()
        self._thread: Thread | None = None
        self._done = Event()
        self._accepting = False
        self._contexts: dict[str, TransferContext] = {}
        self._context_lock = Lock()
        self._runner_accepts_context = self._accepts_transfer_context(run_item)
        self._item_runners: dict[str, tuple[Callable, bool]] = {}
        for item in self.items:
            log_transfer_event("enqueued", item)

    @staticmethod
    def _accepts_transfer_context(run_item) -> bool:
        try:
            params = inspect.signature(run_item).parameters
        except (TypeError, ValueError):
            return False
        return "transfer_context" in params or any(
            param.kind is param.VAR_KEYWORD for param in params.values()
        )

    @staticmethod
    def _normalize(items: list[TransferItem]) -> list[TransferItem]:
        allowed = {"mkdir_remote", "mkdir_local", "upload", "download"}
        if items and all(item.op in allowed for item in items):
            mkdirs = [item for item in items if item.op in {"mkdir_remote", "mkdir_local"}]
            transfers = [item for item in items if item.op in {"upload", "download"}]
            return mkdirs + transfers if mkdirs and transfers else items
        return items
    @property
    def running(self) -> bool:
        return self._thread is not None and not self._done.is_set()

    @property
    def stop_requested(self) -> bool:
        return self._stop_after_current.is_set()

    @property
    def cancel_requested(self) -> bool:
        return self._cancel.is_set()

    @property
    def pending(self) -> list[TransferItem]:
        with self._lock:
            return list(self._pending)

    @property
    def failed(self) -> list[tuple[TransferItem, str]]:
        with self._lock:
            return list(self._failed)

    @property
    def completed(self) -> list[TransferItem]:
        with self._lock:
            return list(self._completed)

    def start(self) -> None:
        with self._start_lock:
            previous = self._thread
            if previous and previous.is_alive():
                if not self._done.is_set():
                    return
                previous.join()
            with self._lock:
                if self._done.is_set():
                    self._cancel.clear()
                    self._stop_after_current.clear()
                self._done.clear()
                self._accepting = True
                self._thread = Thread(target=self._run, daemon=True)
                if self._on_start:
                    self._on_start()
                self._thread.start()

    def enqueue(self, items: Iterable[TransferItem], *, run_item=None) -> bool:
        """Atomically append work, restarting the same owner after idle if needed."""
        additions = list(items)
        if not additions:
            return True
        start_thread = None
        with self._start_lock:
            previous = self._thread
            if previous and previous.is_alive() and self._done.is_set():
                previous.join()
            with self._lock:
                self.items.extend(additions)
                self._pending.extend(additions)
                if run_item is not None:
                    accepts_context = self._accepts_transfer_context(run_item)
                    for item in additions:
                        self._item_runners[item.item_id] = (run_item, accepts_context)
                if self._done.is_set() or not self._accepting:
                    intentionally_stopped = self._done.is_set() and self._stop_after_current.is_set()
                    if not intentionally_stopped:
                        self._cancel.clear()
                        self._stop_after_current.clear()
                        self._done.clear()
                        self._accepting = True
                        start_thread = Thread(target=self._run, daemon=True)
                        self._thread = start_thread
                        if self._on_start:
                            self._on_start()
            for item in additions:
                log_transfer_event("enqueued", item)
                self._emit_queue("queued", item)
            if start_thread is not None:
                start_thread.start()
        return True

    def wait(self, timeout: float | None = None) -> bool:
        return self._done.wait(timeout)

    def cancel_all(self) -> None:
        with self._lock:
            already_requested = self._cancel.is_set()
            self._cancel.set()
            self._stop_after_current.set()
        with self._context_lock:
            contexts = tuple(self._contexts.values())
        if not already_requested:
            by_id = {item.item_id: item for item in self.items}
        else:
            by_id = {}
        for context in contexts:
            item = by_id.get(context.item_id)
            if item is not None and context.claim_cancel_log():
                log_transfer_event("cancel_requested", item)
            context.abort()
        pending_to_cancel = []
        if not self.running and not contexts:
            with self._lock:
                pending_to_cancel = list(self._pending)
                self._pending.clear()
                self._accepting = False
                if pending_to_cancel:
                    self._done.set()
        for item in pending_to_cancel:
            item.state = "Cancelled"
            item.error_class = "TransferCancelled"
            with self._lock:
                self._failed.append((item, "cancelled"))
            log_transfer_event("cancel_requested", item)
            log_transfer_event("cancel_completed", item)
            log_transfer_event("terminal", item, state=item.state,
                            error_class=item.error_class)
            self._emit_queue("failed", item)
        if pending_to_cancel and self._on_done:
            self._on_done()

    def stop_after_current(self) -> None:
        with self._lock:
            self._stop_after_current.set()

    def retry_failed(self) -> int:
        return self.retry_failed_items(None)

    def retry_failed_items(self, items: Iterable[TransferItem] | None) -> int:
        selected = None if items is None else {id(item) for item in items}
        with self._lock:
            if self._thread is not None and not self._done.is_set():
                return 0
            restored = [item for item, _error in self._failed
                        if selected is None or id(item) in selected]
            if not restored:
                return 0
            restored_ids = {id(item) for item in restored}
            self._failed = [(item, error) for item, error in self._failed
                            if id(item) not in restored_ids]
            self._pending = restored + self._pending
            self.items = list(self._pending)
            self._cancel.clear()
            self._stop_after_current.clear()
        # HPC-W06-XFER-010: a retry is a new clear operation state.  Re-announce
        # restored items as queued (mirroring enqueue) so subscribers clear
        # their failed/completed rows instead of showing the item twice.
        for item in restored:
            log_transfer_event("enqueued", item, retry="true")
            self._emit_queue("queued", item)
        return len(restored)

    def clear_pending(self) -> None:
        with self._lock:
            self._stop_after_current.set()
            removed = list(self._pending)
            self._pending.clear()
        for item in removed:
            self._drop_item_runner(item)
            self._emit_queue("removed", item)

    def remove_pending_items(self, items: Iterable[TransferItem]) -> int:
        selected = {id(item) for item in items}
        with self._lock:
            removed = [item for item in self._pending if id(item) in selected]
            self._pending = [item for item in self._pending if id(item) not in selected]
        for item in removed:
            self._drop_item_runner(item)
            self._emit_queue("removed", item)
        return len(removed)

    def _drop_item_runner(self, item: TransferItem) -> None:
        with self._lock:
            self._item_runners.pop(item.item_id, None)

    def set_pending_priorities(self, items: Iterable[TransferItem], priority: str) -> int:
        """Stable ordering inside transfer runs; never cross a filesystem barrier."""
        if priority not in TRANSFER_PRIORITIES:
            return 0
        selected = {id(item) for item in items}
        ranks = {name: index for index, name in enumerate(TRANSFER_PRIORITIES)}
        with self._lock:
            changed = [item for item in self._pending if id(item) in selected
                       and item.op in {"upload", "download"}]
            for item in changed:
                item.priority = priority
            if changed:
                start = 0
                while start < len(self._pending):
                    if self._pending[start].op not in {"upload", "download"}:
                        start += 1
                        continue
                    end = start + 1
                    while end < len(self._pending) and self._pending[end].op in {"upload", "download"}:
                        end += 1
                    self._pending[start:end] = sorted(
                        self._pending[start:end], key=lambda item: ranks.get(item.priority, 2),
                    )
                    start = end
        for item in changed:
            self._emit_queue("priority", item)
        return len(changed)

    def remove_failed_items(self, items: Iterable[TransferItem] | None = None) -> int:
        selected = None if items is None else {id(item) for item in items}
        with self._lock:
            removed = [item for item, _ in self._failed
                       if selected is None or id(item) in selected]
            removed_ids = {id(item) for item in removed}
            self._failed = [(item, error) for item, error in self._failed
                            if id(item) not in removed_ids]
        for item in removed:
            self._drop_item_runner(item)
            self._emit_queue("forgotten_failed", item)
        return len(removed)

    def remove_completed_items(self, items: Iterable[TransferItem] | None = None) -> int:
        selected = None if items is None else {id(item) for item in items}
        with self._lock:
            removed = [item for item in self._completed
                       if selected is None or id(item) in selected]
            removed_ids = {id(item) for item in removed}
            self._completed = deque(
                (item for item in self._completed if id(item) not in removed_ids),
                maxlen=self._completed.maxlen,
            )
        for item in removed:
            self._drop_item_runner(item)
            self._emit_queue("forgotten_completed", item)
        return len(removed)

    def _take_batch(self, previous_op: str | None) -> list[TransferItem]:
        """Claim pending items atomically; stop/clear/remove cannot race selection."""
        with self._lock:
            if self._cancel.is_set() or self._stop_after_current.is_set() or not self._pending:
                self._accepting = False
                return []
            first = self._pending[0]
            limit = self.parallel_limit
            if first.op not in {"upload", "download"} or previous_op in {"delete", "delete_local"}:
                limit = 1
            count = 1
            while (count < min(limit, len(self._pending))
                   and self._pending[count].op in {"upload", "download"}):
                count += 1
            batch = self._pending[:count]
            del self._pending[:count]
            return batch

    @staticmethod
    def _directory_key(item: TransferItem) -> tuple[str, str] | None:
        if item.op in {"upload", "mkdir_remote"}:
            return "remote", posixpath.normpath(item.dst)
        if item.op in {"download", "mkdir_local"}:
            return "local", os.path.normcase(os.path.abspath(item.dst))
        return None

    def _failed_parent(self, item: TransferItem) -> str | None:
        key = self._directory_key(item)
        if key is None:
            return None
        namespace, target = key
        path_module = posixpath if namespace == "remote" else os.path
        with self._lock:
            failed = sorted(self._failed_directories)
        for kind, directory in failed:
            if kind != namespace:
                continue
            # Retrying the mkdir itself must be allowed to clear its failure.
            if directory == target and item.op in {"mkdir_remote", "mkdir_local"}:
                continue
            try:
                if path_module.commonpath((directory, target)) == directory:
                    return directory
            except ValueError:
                # Different drives or mixed absolute/relative remote paths.
                continue
        return None

    def _finish_item(self, item: TransferItem, error: str | None) -> None:
        if item.op in {"mkdir_remote", "mkdir_local"}:
            key = self._directory_key(item)
            with self._lock:
                if error is None:
                    self._failed_directories.discard(key)
                else:
                    self._failed_directories.add(key)
        if error is None:
            item.state = "Completed"
            with self._lock:
                evicted = self._completed[0] if len(self._completed) == self._completed.maxlen else None
                self._completed.append(item)
        else:
            item.state = "Cancelled" if error == "cancelled" else "Failed"
            with self._lock:
                self._failed.append((item, error))
        if error is None:
            self._drop_item_runner(item)
        with self._context_lock:
            context = self._contexts.pop(item.item_id, None)
        if context is not None and context.cancelled:
            log_transfer_event("cancel_completed", item)
        log_transfer_event("terminal", item, state=item.state,
                        error_class=getattr(item, "error_class", "none"))
        if error is None:
            if evicted is not None:
                self._drop_item_runner(evicted)
                self._emit_queue("forgotten_completed", evicted)
            self._emit_queue("completed", item)
        else:
            self._emit_queue("failed", item)
    def _emit_queue(self, event: str, item: TransferItem) -> None:
        if self._on_queue:
            self._on_queue(event, item)

    def _one(self, item: TransferItem) -> tuple[TransferItem, str | None]:
        item.error_class = "none"
        context = TransferContext(
            item.item_id,
            phase_callback=lambda phase: log_transfer_event("phase", item, phase=phase),
        )
        with self._context_lock:
            self._contexts[item.item_id] = context
        if self._cancel.is_set():
            if context.claim_cancel_log():
                log_transfer_event("cancel_requested", item)
            context.abort()
        try:
            context.set_phase("preparing")
            blocked = self._failed_parent(item)
            if blocked is not None:
                raise RuntimeError(f"Destination directory prerequisite failed: {blocked}")

            def progress(done: int, total: int) -> None:
                if self._cancel.is_set() or context.cancelled:
                    raise TransferCancelled()
                if self._on_progress:
                    self._on_progress(item, int(done), int(total))
            runner, accepts_context = self._item_runners.get(
                item.item_id, (self._run_item, self._runner_accepts_context)
            )
            if accepts_context:
                runner(item, progress, transfer_context=context)
            else:
                runner(item, progress)
            if self._cancel.is_set() or context.cancelled:
                return item, "cancelled"
            return item, None
        except TransferAborted:
            return item, "cancelled"
        except TransferCancelled:
            return item, "cancelled"
        except Exception as exc:
            item.error_class = type(exc).__name__
            if context.cancelled:
                return item, "cancelled"
            return item, str(exc) or type(exc).__name__

    def _run(self) -> None:
        previous_op = None
        try:
            with ThreadPoolExecutor(max_workers=self.parallel_limit) as executor:
                while batch := self._take_batch(previous_op):
                    for item in batch:
                        item.attempt += 1
                        item.state = "Running"
                        log_transfer_event("started", item)
                        self._emit_queue("started", item)
                    previous_op = batch[-1].op
                    if batch[0].op not in {"upload", "download"}:
                        result, error = self._one(batch[0])
                        self._finish_item(result, error)
                        if error == "cancelled":
                            self.cancel_all()
                        continue
                    futures = {executor.submit(self._one, item): item for item in batch}
                    while futures:
                        done, _ = wait(futures, return_when=FIRST_COMPLETED)
                        for future in done:
                            futures.pop(future)
                            result, error = future.result()
                            self._finish_item(result, error)
                            if error == "cancelled":
                                self.cancel_all()
                    # Drain all claimed items before honoring stop/cancel.
        finally:
            with self._lock:
                self._accepting = False
            self._done.set()
            if self._on_done:
                self._on_done()
