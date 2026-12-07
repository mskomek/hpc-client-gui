"""The editor tab drops its unsaved "*" marker once a save completes (F20)."""

import time

import pytest

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx]

from hpc_gui.wx_editor_view import build_editor_panel  # noqa: E402


def _pump(app, predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.ProcessPendingEvents()
        if predicate():
            return
        wx.MilliSleep(2)
    app.ProcessPendingEvents()
    assert predicate()


def test_tab_marker_is_cleared_after_save(wx_app, tmp_path):
    target = tmp_path / "job.sh"
    target.write_text("echo 1\n", encoding="utf-8")
    frame = wx.Frame(None)
    try:
        panel = build_editor_panel(frame, path=str(target), content="echo 1\n", is_local=True)
        frame.Show()
        controls = panel._wx_editor_controls
        tabs = controls["doc_tabs"]
        editor = controls["editor"]
        editor.SetValue("echo 2\n")
        _pump(wx_app, lambda: tabs.GetPageText(0).endswith(" *"))

        controls["save"].ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, controls["save"].GetId()))
        _pump(wx_app, lambda: not panel._wx_editor_state["in_flight"])

        assert target.read_text(encoding="utf-8") == "echo 2\n"
        assert not panel._wx_editor_model.controller.active.dirty
        assert tabs.GetPageText(0) == "job.sh"
    finally:
        frame.Destroy()
