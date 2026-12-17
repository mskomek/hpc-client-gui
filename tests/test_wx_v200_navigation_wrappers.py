"""Acceptance regressions for Files navigation wrappers."""

from pathlib import Path

import pytest

wx = pytest.importorskip("wx")
from hpc_gui.wx_shell import create_shell_frame


@pytest.fixture(scope="module", autouse=True)
def wx_app():
    app = wx.App.Get()
    owns_app = app is None
    if owns_app:
        app = wx.App(False)
    yield app
    if owns_app and wx.App.Get() is app:
        app.Destroy()


def _shell():
    frame, lifecycle, session = create_shell_frame(wx.App.Get())
    frame._test_refs = (lifecycle, session)
    frame.Show()
    wx.Yield()
    return frame


def _close(frame):
    closer = getattr(frame, "_wx_shell_close", None)
    if callable(closer):
        event = wx.CloseEvent(wx.wxEVT_CLOSE_WINDOW)
        event.SetCanVeto(False)
        closer(event)
    if not frame.IsBeingDeleted():
        frame.Destroy()
    wx.Yield()


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
def test_local_back_and_forward_work_after_sync_wrapper_is_installed(tmp_path: Path):
    frame = _shell()
    try:
        model = frame._wx_shell_controls["pages"]["NAV-FILES"]["local"]._wx_local_model
        first = tmp_path / "first"
        second = first / "second"
        second.mkdir(parents=True)
        model.navigate(first)
        model.navigate(second)
        model.go_back()
        assert Path(str(model.current_path)) == first
        model.go_forward()
        assert Path(str(model.current_path)) == second
    finally:
        _close(frame)


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
def test_remote_history_navigation_and_model_sync_wrapper_survive():
    frame = _shell()
    try:
        remote = frame._wx_shell_controls["pages"]["NAV-FILES"]["remote"]
        controls = remote._wx_remote_controls
        navigate = controls["navigate"]
        navigate("/first")
        navigate("/second")
        navigate("/first", history_action="back")
        tab = controls["notebook"].GetSelection()
        assert remote._wx_remote_tabs[tab]["path"] == "/first"
        assert remote._wx_remote_tabs[tab]["forward_stack"] == ["/second"]
        # The synced-browsing hook stays on the model, which the view calls for
        # every navigation, and must forward extra arguments unchanged.
        model = remote._wx_remote_model
        assert model.navigate.__name__ == "_wrapped_remote_nav"
        model.navigate("/second")
        assert str(model.current_path) == "/second"
    finally:
        _close(frame)
