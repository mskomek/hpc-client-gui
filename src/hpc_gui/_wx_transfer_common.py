"""Shared transfer panel helpers (branch-internal, no host creation)."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from hpc_gui.core.i18n import t
from hpc_gui.services.transfer_progress import ProgressSamples


def progress_text(state, item, done, total, *, now=None):
    samples = state.setdefault("progress_samples", ProgressSamples())
    return samples.detail(item, done, total, now=now)


def reset_progress(state, item=None):
    samples = state.get("progress_samples")
    if samples is not None:
        samples.reset(item)


def gauge_range_value(done: int, total: int) -> tuple[int, int]:
    """Map byte progress to a safe native signed-int gauge range.

    Keep exact byte values for small files; scale larger transfers without
    floating-point precision loss or reporting completion prematurely.
    """
    total = max(0, int(total))
    done = min(total, max(0, int(done)))
    if total <= 2**31 - 1:
        return max(1, total), done
    maximum = 10000
    return maximum, done * maximum // total


def post_to(state, callback, *args) -> bool:
    if state.get("closed"):
        return False
    try:
        import wx

        if wx.GetApp() is None:
            return False
        wx.CallAfter(callback, *args)
        return True
    except BaseException:
        return False


def queue_progress(state, post, deliver, item, done, total, *, owner=None, now=None) -> None:
    """Coalesce progress to the latest sample while one wx callback is pending."""
    if state.get("closed"):
        return
    lock = state.setdefault("progress_lock", Lock())
    key = (id(owner) if owner is not None else None, id(item))
    with lock:
        if state.get("closed"):
            return
        pending = state.setdefault("pending_progress", {})
        pending[key] = (owner, item, done, total, now)
        if state.get("progress_dispatch_scheduled"):
            return
        state["progress_dispatch_scheduled"] = True

    def drain():
        with lock:
            batch = tuple(state.get("pending_progress", {}).values())
            state.setdefault("pending_progress", {}).clear()
            state["progress_dispatch_scheduled"] = False
        for progress_owner, progress_item, progress_done, progress_total, observed_at in batch:
            if state.get("closed"):
                return
            if progress_owner is None or state.get("controller") is progress_owner:
                deliver(progress_item, progress_done, progress_total, progress_owner, observed_at)

    if post(drain) is False:
        with lock:
            state.setdefault("pending_progress", {}).clear()
            state["progress_dispatch_scheduled"] = False


def flush_pending_progress(state, deliver, item, owner=None) -> None:
    """Deliver an item's queued sample before its terminal queue event."""
    lock = state.get("progress_lock")
    if lock is None:
        return
    key = (id(owner) if owner is not None else None, id(item))
    with lock:
        pending = state.setdefault("pending_progress", {}).pop(key, None)
    if pending is None:
        return
    progress_owner, progress_item, done, total, observed_at = pending
    if progress_owner is None or state.get("controller") is progress_owner:
        deliver(progress_item, done, total, progress_owner, observed_at)


def clear_pending_progress(state) -> None:
    """Drop queued samples when the owning transfer window changes lifecycle."""
    lock = state.get("progress_lock")
    if lock is None:
        return
    with lock:
        state.setdefault("pending_progress", {}).clear()


def _has_cancel(ctrl) -> bool:
    if ctrl is None:
        return False
    if callable(getattr(ctrl, "cancel_all", None)) or callable(getattr(ctrl, "cancel", None)):
        return True
    eng = getattr(ctrl, "engine", None)
    if eng and (callable(getattr(eng, "cancel_all", None)) or callable(getattr(eng, "cancel", None))):
        return True
    return False


def _has_clear(ctrl) -> bool:
    if ctrl is None:
        return False
    if callable(getattr(ctrl, "clear_pending", None)):
        return True
    eng = getattr(ctrl, "engine", None)
    if eng and callable(getattr(eng, "clear_pending", None)):
        return True
    return False


def _has_failed(ctrl) -> bool:
    engine = getattr(ctrl, "engine", None) if ctrl is not None else None
    if engine is None or not callable(getattr(engine, "retry_failed", None)):
        return False
    try:
        return bool(engine.failed) and engine.wait(0)
    except Exception:
        return False


def is_safe(host, state, primary) -> bool:
    if state.get("closed"):
        return False
    try:
        import wx

        if not host or not wx.Window.FindWindowById(host.GetId()):
            return False
    except Exception:
        return False
    try:
        import wx

        if primary is not None and not wx.Window.FindWindowById(primary.GetId()):
            return False
    except Exception:
        return False
    return True


def update_button_state(host, state, controls, embedded: bool) -> None:
    primary = controls.get("status") if embedded else controls.get("detail")
    if not is_safe(host, state, primary):
        return
    ctrl = state.get("controller")
    try:
        hint = controls.get("parallel_hint")
        if hint is not None:
            configured = getattr(ctrl, "configured_parallel_limit", None)
            effective = getattr(getattr(ctrl, "engine", None), "parallel_limit", None)
            label = ""
            if type(configured) is int and type(effective) is int:
                if configured != effective:
                    label = t("transfer.parallel_hint_pair").format(
                        configured=configured, effective=effective,
                        reason=t("transfer.parallel_reduced_backend"),
                    )
                else:
                    label = t("transfer.parallel_hint_effective").format(
                        configured=configured, effective=effective,
                    )
            hint.SetLabel(label)
        engine = getattr(ctrl, "engine", None)
        running = bool(getattr(engine, "running", False))
        pending = bool(getattr(engine, "pending", ()))
        stopping = bool(getattr(engine, "stop_requested", False))
        cancelling = bool(getattr(engine, "cancel_requested", False))
        if embedded:
            controls["stop"].Enable(running and not stopping)
            controls["cancel"].Enable(running and not cancelling and _has_cancel(ctrl))
            controls["clear_pending"].Enable(pending and _has_clear(ctrl))
            controls["process_queue"].Enable(pending and not running)
            controls["retry_failed"].Enable(_has_failed(ctrl))
        else:
            controls["cancel"].Enable(running and not cancelling and _has_cancel(ctrl))
    except RuntimeError:
        pass


def row_token(state, item) -> int:
    """Stable small row token (HPC-W06-XFER-001/003/012)."""
    iid = id(item)
    token = state["row_token"].get(iid)
    if token is None:
        state["row_seq"] = state.get("row_seq", 0) + 1
        token = state["row_seq"]
        state["row_token"][iid] = token
    return token


def find_row(state, lst, iid: int) -> int:
    token = state["row_token"].get(iid, iid)
    for idx in range(lst.GetItemCount()):
        try:
            if lst.GetItemData(idx) == token:
                return idx
        except Exception:
            continue
    return -1


def priority_label(item) -> str:
    from hpc_gui.services.transfer_controller import TRANSFER_PRIORITIES

    value = getattr(item, "priority", "Normal")
    return t(f"transfer.priority_{value.lower()}") if value in TRANSFER_PRIORITIES else str(value)


def add_row(state, lst, item, status_text: str, progress_text: str) -> int:
    op = str(getattr(item, "op", "") or "")
    local, remote = str(getattr(item, "src", "")), str(getattr(item, "dst", ""))
    if op == "download":
        local, remote = remote, local
    idx = lst.GetItemCount()
    lst.InsertItem(idx, local)
    lst.SetItem(idx, 1, op)
    lst.SetItem(idx, 2, remote)
    size = getattr(item, "cached_size", None)
    if size is None:
        size = getattr(item, "size", None)
    if size is None and op in {"upload", "download"}:
        local_path = getattr(item, "src", "") if op == "upload" else getattr(item, "dst", "")
        try:
            path = Path(local_path)
            if path.is_file():
                size = path.stat().st_size
        except OSError:
            pass
    lst.SetItem(idx, 3, "" if size is None else str(size))
    lst.SetItem(idx, 4, progress_text)
    lst.SetItem(idx, 5, priority_label(item))
    lst.SetItem(idx, 6, status_text)
    try:
        lst.SetItemData(idx, row_token(state, item))
    except Exception:
        pass
    return idx


def update_tab_counts(notebook, state) -> None:
    """Keep translated queue labels and counts synchronized with row maps."""
    for index, (key, map_name) in enumerate(
        (
            ("transfer.queue_tab", "queue_map"),
            ("transfer.failed_tab", "failed_map"),
            ("transfer.completed_tab", "completed_map"),
        )
    ):
        notebook.SetPageText(index, f"{t(key)} ({len(state[map_name])})")


__all__ = [
    "post_to",
    "_has_cancel",
    "_has_clear",
    "_has_failed",
    "is_safe",
    "update_button_state",
    "row_token",
    "find_row",
    "add_row",
    "update_tab_counts",
]
