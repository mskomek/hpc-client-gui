"""wx acceptance coverage for truthful cancellation and one embedded queue."""

from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

wx = pytest.importorskip("wx")

from hpc_gui.services.transfer_abort import TransferAborted
from hpc_gui.services.transfer_controller import TransferItem
from hpc_gui.services.transfer_session_controller import TransferSessionController
from hpc_gui.wx_shell import _start_file_transfers
from hpc_gui.wx_transfer_workspace import build_transfers_panel
from hpc_gui.core.i18n import load_language, t


@pytest.fixture
def wx_app():
    load_language("en")
    app = wx.App.Get() or wx.App(False)
    yield app
    for window in list(wx.GetTopLevelWindows()):
        if window:
            window.Destroy()
    for _ in range(3):
        app.ProcessPendingEvents()
        wx.YieldIfNeeded()
    app.Destroy()


class _Gate:
    def __init__(self):
        self.started = threading.Event()
        self.closed = threading.Event()
        self.released = threading.Event()

    def close(self):
        self.closed.set()


class _Files:
    supports_parallel_transfers = False

    def __init__(self, *, blocked=(), failed=()):
        self.blocked = set(blocked)
        self.failed = set(failed)
        self.calls = []
        self.gates = {}

    def exists(self, _path):
        return False

    def upload(self, source, destination, *, transfer_context=None):
        self.calls.append(source)
        if source in self.failed:
            raise OSError("synthetic failure")
        if source in self.blocked:
            gate = self.gates.setdefault(source, _Gate())
            transfer_context.register_handle(gate)
            gate.started.set()
            gate.released.wait()
            transfer_context.check_cancelled()


def _panel(wx_app, files):
    frame = wx.Frame(None)
    frame._wx_shell_controls = {}
    panel = build_transfers_panel(frame)
    state = {
        "session": {"files": files},
        "generation": 1,
        "embedded_transfers_panel": panel,
    }
    return frame, panel, state


def _pump(app):
    for _ in range(4):
        app.ProcessPendingEvents()
        wx.YieldIfNeeded()


@pytest.mark.gui
@pytest.mark.concurrency
def test_cancel_shows_cancelling_until_worker_terminal_and_keeps_actions(wx_app):
    files = _Files(blocked={"blocked.bin"})
    gate = files.gates.setdefault("blocked.bin", _Gate())
    frame, panel, state = _panel(wx_app, files)
    item = TransferItem("upload", "blocked.bin", "/blocked.bin")
    controller = _start_file_transfers(state, None, [item], files_backend=files, parent=frame)
    assert gate.started.wait(2)
    _pump(wx_app)

    controls = panel._wx_transfer_controls
    event = wx.CommandEvent(wx.EVT_BUTTON.typeId, controls["cancel"].GetId())
    controls["cancel"].GetEventHandler().ProcessEvent(event)
    assert controls["status"].GetLabel() == t("transfer.cancelling")
    assert gate.closed.wait(2)
    assert controls["cancel"].IsEnabled()
    assert controls["clear_pending"].IsEnabled() is False  # no pending rows

    gate.released.set()
    assert controller.engine.wait(5)
    _pump(wx_app)
    assert item.state == "Cancelled"
    assert id(item) in panel._wx_transfer_state["failed_map"]
    assert controls["status"].GetLabel() == t("transfer.cancelled")
    assert controls["cancel"].IsEnabled() is False
    frame.Destroy()
    _pump(wx_app)


@pytest.mark.gui
def test_pending_only_queue_keeps_cancel_clear_and_process_available(wx_app):
    files = _Files()
    frame, panel, _state = _panel(wx_app, files)
    controller = TransferSessionController(
        [TransferItem("upload", "pending.bin", "/pending.bin")],
        lambda _item, _progress: None,
    )
    panel._wx_transfer_set_controller(controller)
    controls = panel._wx_transfer_controls
    assert controls["cancel"].IsEnabled()
    assert controls["clear_pending"].IsEnabled()
    assert controls["process_queue"].IsEnabled()
    frame.Destroy()
    _pump(wx_app)


@pytest.mark.gui
@pytest.mark.parametrize("previous", ["running_pending", "stopping_pending", "pending_only", "failed"])
def test_new_shell_batch_reuses_embedded_queue_and_keeps_failure_history(wx_app, previous):
    files = _Files(
        blocked={"first.bin"} if previous in {"running_pending", "stopping_pending", "pending_only"} else (),
        failed={"first.bin"} if previous == "failed" else (),
    )
    gate = files.gates.setdefault("first.bin", _Gate()) if previous in {"running_pending", "stopping_pending", "pending_only"} else None
    frame, panel, state = _panel(wx_app, files)
    first_items = [TransferItem("upload", "first.bin", "/first.bin")]
    if previous in {"running_pending", "pending_only"}:
        first_items.append(TransferItem("upload", "pending.bin", "/pending.bin"))
    owner = _start_file_transfers(state, None, first_items, files_backend=files, parent=frame)
    if previous in {"running_pending", "stopping_pending", "pending_only"}:
        assert gate.started.wait(2)
        if previous == "pending_only":
            owner.engine.stop_after_current()
            gate.released.set()
            assert owner.engine.wait(5)
    else:
        assert owner.engine.wait(5)
        _pump(wx_app)
        assert owner.engine.failed[0][0].src == "first.bin"

    added = TransferItem("upload", "added.bin", "/added.bin")
    if previous == "stopping_pending":
        owner.engine.stop_after_current()
    attached = _start_file_transfers(state, None, [added], files_backend=files, parent=frame)
    assert attached is owner
    assert panel._wx_transfer_state["controller"] is owner
    _pump(wx_app)
    visible = panel._wx_transfer_state["queue_map"]
    if previous in {"running_pending", "stopping_pending", "pending_only"}:
        assert id(added) in visible
        if previous == "running_pending":
            assert any(item is added for item in owner.engine.pending)
            gate.released.set()
        elif previous == "stopping_pending":
            assert any(item is added for item in owner.engine.pending)
            gate.released.set()
            assert owner.engine.wait(5)
            _pump(wx_app)
            assert panel._wx_transfer_controls["process_queue"].IsEnabled()
            owner.start()
        else:
            assert any(item.src == "pending.bin" for item in owner.engine.pending)
            assert any(item is added for item in owner.engine.pending)
            assert panel._wx_transfer_controls["process_queue"].IsEnabled()
            owner.start()
    assert owner.engine.wait(5)
    _pump(wx_app)
    assert added in owner.engine.completed
    if previous == "failed":
        assert len(owner.engine.failed) == 1
        assert id(first_items[0]) in panel._wx_transfer_state["failed_map"]
        assert id(added) in panel._wx_transfer_state["completed_map"]
        files.failed.clear()
        controls = panel._wx_transfer_controls
        retry_event = wx.CommandEvent(wx.EVT_BUTTON.typeId, controls["retry_failed"].GetId())
        controls["retry_failed"].GetEventHandler().ProcessEvent(retry_event)
        assert owner.engine.wait(5)
        _pump(wx_app)
        assert not owner.engine.failed
        assert first_items[0] in owner.engine.completed
        assert id(first_items[0]) in panel._wx_transfer_state["completed_map"]
    assert len([window for window in wx.GetTopLevelWindows() if window is not frame]) == 0
    frame.Destroy()
    _pump(wx_app)


@pytest.mark.gui
@pytest.mark.parametrize("busy_state", ["running", "pending", "failed"])
def test_cross_session_busy_owner_is_kept_visible_and_rejected(wx_app, busy_state):
    files = _Files()
    frame, panel, state = _panel(wx_app, files)
    old_owner = SimpleNamespace(
        engine=SimpleNamespace(
            running=busy_state == "running",
            pending=[object()] if busy_state == "pending" else [],
            failed=[(object(), "failure")] if busy_state == "failed" else [],
        ),
        _wx_session_binding=(1, 1),
    )
    panel._wx_transfer_state["controller"] = old_owner
    state["session"] = {"files": files}
    state["generation"] = 2

    with pytest.raises(RuntimeError, match="another session"):
        _start_file_transfers(
            state, None, [TransferItem("upload", "new.bin", "/new.bin")],
            files_backend=files,
        )
    assert panel._wx_transfer_state["controller"] is old_owner
    assert len([window for window in wx.GetTopLevelWindows() if window is not frame]) == 0
    frame.Destroy()
    _pump(wx_app)


@pytest.mark.gui
def test_cross_session_idle_owner_can_be_replaced(wx_app):
    files = _Files()
    frame, panel, state = _panel(wx_app, files)
    old_owner = TransferSessionController([], lambda _item, _progress: None)
    old_owner._wx_session_binding = (1, 1)
    panel._wx_transfer_set_controller(old_owner)
    state["session"] = {"files": files}
    state["generation"] = 2

    replacement = _start_file_transfers(
        state, None, [TransferItem("upload", "new.bin", "/new.bin")],
        files_backend=files,
    )
    assert replacement is not old_owner
    assert panel._wx_transfer_state["controller"] is replacement
    assert replacement.engine.wait(5)
    frame.Destroy()
    _pump(wx_app)

