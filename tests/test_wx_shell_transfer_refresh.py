"""Finished transfers reload the shell's file panes (F15/F29)."""

from __future__ import annotations

from types import SimpleNamespace

import hpc_gui.wx_shell_file_transfer as transfer_module
from hpc_gui.services.transfer_controller import TransferItem
from hpc_gui.wx_shell_transfer_refresh import refresh_file_panes


class _Pane:
    def __init__(self, alive=True):
        self.alive = alive
        self.calls = []

    def __bool__(self):
        return self.alive

    def IsBeingDeleted(self):
        return False


def _remote(calls_owner):
    pane = _Pane()
    pane._wx_remote_controls = {
        "load": lambda **kw: pane.calls.append(("load", sorted(kw))),
        "invalidate_cache": lambda: pane.calls.append("invalidate"),
    }
    return pane


def test_refresh_reloads_local_files_remote_and_directories_panes():
    local = _Pane()
    local._wx_local_refresh = lambda: local.calls.append("refresh")
    files_remote, scratch, home = _remote(None), _remote(None), _remote(None)
    directories = SimpleNamespace(_wx_dirs_controls={"scratch": scratch, "home": home})
    state = {
        "_embedded_local_files_panel": local,
        "_embedded_remote_files_panel": files_remote,
        "_embedded_directories_panel": directories,
    }

    assert refresh_file_panes(state) == 4
    assert local.calls == ["refresh"]
    for pane in (files_remote, scratch, home):
        assert pane.calls == ["invalidate", ("load", ["on_error"])]


def test_destroyed_panes_are_skipped():
    local = _Pane(alive=False)
    local._wx_local_refresh = lambda: local.calls.append("refresh")

    assert refresh_file_panes({"_embedded_local_files_panel": local}) == 0
    assert local.calls == []


def test_transfer_batch_completion_schedules_pane_refresh(monkeypatch):
    captured = {}

    class _Controller:
        configured_parallel_limit = None

        def __init__(self, items, run_item, **kwargs):
            captured.update(kwargs)
            self.engine = SimpleNamespace(cancel_requested=False)

        def start(self):
            pass

    scheduled = []
    monkeypatch.setattr(transfer_module, "TransferSessionController", _Controller)
    monkeypatch.setattr(transfer_module, "_transfer_checksum_requested", lambda: False)
    monkeypatch.setattr(
        "hpc_gui.wx_shell_transfer_refresh.schedule_file_pane_refresh",
        lambda state, **kw: scheduled.append(state),
    )
    files = SimpleNamespace()
    state = {"session": {"files": files, "profile": {}}}
    items = [TransferItem("download", "/home/u/a.txt", "/tmp/a.txt")]

    transfer_module._start_file_transfers(state, None, items, files_backend=files)
    assert scheduled == []
    captured["on_done"]()

    assert scheduled == [state]
