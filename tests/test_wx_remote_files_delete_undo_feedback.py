"""Toolbar Delete names its targets and Undo explains when it cannot act (F11/F12)."""

import time

import pytest

from hpc_gui.core.i18n import t
from hpc_gui.wx_remote_files_support import _delete_confirm_text, _entry_name


def test_entry_name_accepts_toolbar_paths():
    assert _entry_name("/work/results/out.txt") == "out.txt"
    assert _entry_name("/work/results/") == "results"


def test_delete_prompt_for_toolbar_paths_names_items():
    prompt = _delete_confirm_text(["out.txt"], "/work/results")

    assert "out.txt" in prompt and "/work/results" in prompt
    assert prompt != t("dirs.delete_confirm")


def _pump(wx, app, predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.ProcessPendingEvents()
        if predicate():
            return
        wx.MilliSleep(5)
    app.ProcessPendingEvents()
    assert predicate()


def _click(wx, button):
    event = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
    event.SetEventObject(button)
    button.GetEventHandler().ProcessEvent(event)


@pytest.mark.gui
@pytest.mark.wx
def test_toolbar_delete_names_item_and_undo_reports_nothing(wx_app, monkeypatch):
    wx = pytest.importorskip("wx")
    from mock_hpc_files import MockRemoteFilesBackend

    from hpc_gui.wx_remote_files import WxRemoteDirectoryModel
    from hpc_gui.wx_remote_files_view import show_remote_files

    backend = MockRemoteFilesBackend()
    messages = []

    def message_box(message, *args, **kwargs):
        messages.append(message)
        return wx.NO

    monkeypatch.setattr(wx, "MessageBox", message_box)
    show_remote_files(model=WxRemoteDirectoryModel("/"), loader=backend.iterdir_entries, operation=backend.operation)
    frame = [w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_remote_controls")][-1]
    try:
        controls = frame._wx_remote_controls
        listing = controls["listing"]
        _pump(wx, wx_app, lambda: listing.GetItemCount() > 0)
        name = listing.GetItemText(listing.GetItemCount() - 1)
        listing.Select(listing.GetItemCount() - 1)

        _click(wx, controls["btn_delete"])
        assert len(messages) == 1 and name in messages[0]

        _click(wx, controls["btn_undo"])
        assert messages[-1] == t("dirs.nothing_to_undo")
    finally:
        frame.Destroy()
