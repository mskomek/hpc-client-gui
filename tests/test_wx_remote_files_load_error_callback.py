"""A remote listing failure goes to the caller's handler instead of a modal."""

import time

import pytest

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx]

from hpc_gui.wx_remote_files import WxRemoteDirectoryModel
from hpc_gui.wx_remote_files_view import show_remote_files
from mock_hpc_files import MockRemoteFilesBackend


def _pump(app, predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.ProcessPendingEvents()
        if predicate():
            return
        wx.MilliSleep(5)
    app.ProcessPendingEvents()
    assert predicate()


def test_load_error_uses_on_error_and_keeps_previous_path(wx_app, monkeypatch):
    backend = MockRemoteFilesBackend()

    def loader(path):
        if path.rstrip("/") == "/work/missing":
            raise FileNotFoundError(2, "No such file", path)
        return backend.iterdir_entries(path)

    modals = []
    monkeypatch.setattr(wx, "MessageBox", lambda *args, **kwargs: modals.append(args))
    show_remote_files(model=WxRemoteDirectoryModel("/work"), loader=loader, operation=backend.operation)
    frame = [window for window in wx.GetTopLevelWindows() if hasattr(window, "_wx_remote_controls")][-1]
    controls = frame._wx_remote_controls
    _pump(wx_app, lambda: controls["path"].GetValue() == "/work")

    errors = []
    controls["navigate"]("/work/missing")
    controls["load"](on_error=errors.append)
    _pump(wx_app, lambda: bool(errors))

    assert isinstance(errors[0], FileNotFoundError)
    assert modals == []
    _pump(wx_app, lambda: controls["path"].GetValue() == "/work")
