"""Native transfer status translation and owner-destruction regressions."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from hpc_gui.core import i18n
from hpc_gui.services.transfer_controller import TransferItem
from hpc_gui.wx_transfer_workspace import build_transfers_panel, create_transfer_progress

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx, pytest.mark.regression]


@pytest.fixture
def frame(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "app_data_dir", lambda: tmp_path)
    original = i18n.current_language()
    i18n.set_language("en")
    app = wx.App.Get() or wx.App(False)
    parent = wx.Frame(None)
    yield parent
    parent.Destroy()
    wx.Yield()
    app.ProcessPendingEvents()
    i18n.set_language(original)


@pytest.mark.parametrize("factory", [build_transfers_panel, create_transfer_progress])
def test_native_destroy_releases_listener_and_pending_callbacks(frame, factory):
    controller = SimpleNamespace(engine=SimpleNamespace(wait=lambda _: False, pending=()),
                                 cancel_all=Mock())
    host = factory(frame, controller)
    state = host._wx_transfer_state
    listener = host._wx_transfer_refresh_labels
    assert listener in i18n._LANGUAGE_LISTENERS
    host._wx_transfer_progress(TransferItem("upload", "local", "/remote"), 1, 10)
    host.Destroy()
    # Top-level wx.Frame destruction happens on the native main loop,
    # not necessarily during Yield. Give it a bounded real idle turn.
    app = wx.App.Get()
    if not state["closed"]:
        timer = wx.CallLater(200, app.ExitMainLoop)
        try:
            app.MainLoop()
        finally:
            timer.Stop()
    assert state["closed"]
    assert listener not in i18n._LANGUAGE_LISTENERS
    assert not state.get("pending_progress")
    controller.cancel_all.assert_called_once()
    i18n.set_language("tr")
    host._wx_transfer_progress(TransferItem("upload", "late", "/late"), 1, 10)
    assert not state.get("pending_progress")


@pytest.mark.parametrize("factory", [build_transfers_panel, create_transfer_progress])
@pytest.mark.parametrize("languages", [("en", "tr", "en"), ("tr", "en", "tr")])
def test_language_switch_retains_status_identity(frame, factory, languages):
    i18n.set_language(languages[0])
    host = factory(frame)
    controls = host._wx_transfer_controls
    status = controls.get("status", controls.get("detail"))
    item = TransferItem("upload", "fixture.dat", "/fixture.dat")
    try:
        host._wx_transfer_queue("started", item)
        wx.Yield()
        assert status.GetLabel() == i18n.t("transfer.active_item").format(item=item.label())
        for language in languages[1:]:
            i18n.set_language(language)
            assert status.GetLabel() == i18n.t("transfer.active_item").format(item=item.label())
            if "queue" in controls:
                queue = controls["queue"]
                assert queue.GetItemText(0, 5) == i18n.t("transfer.priority_normal")
                assert queue.GetItemText(0, 6) == i18n.t("transfer.active_item").format(item=item.label())
                assert queue.GetItemText(0) == item.src
        host._wx_transfer_progress(item, 5, 10)
        wx.Yield()
        host._wx_transfer_queue("completed", item)
        wx.Yield()
        assert status.GetLabel() == i18n.t("transfer.completed_tab")
        if "completed" in controls:
            assert controls["completed"].GetItemText(0, 6) == i18n.t("transfer.completed_tab")
            assert controls["completed"].GetItemText(0) == item.src
    finally:
        host.Destroy()
        wx.Yield()


@pytest.mark.parametrize("factory", [build_transfers_panel, create_transfer_progress])
def test_child_destroy_does_not_close_live_transfer_owner(frame, factory):
    host = factory(frame)
    state = host._wx_transfer_state
    listener = host._wx_transfer_refresh_labels
    child = wx.Panel(host)
    try:
        child.Destroy()
        wx.Yield()
        assert not state["closed"]
        assert listener in i18n._LANGUAGE_LISTENERS
        i18n.set_language("tr")
        assert host._wx_transfer_controls["cancel"].GetLabel() == i18n.t("transfer.cancel")
    finally:
        host._wx_transfer_close()
        wx.Yield()
