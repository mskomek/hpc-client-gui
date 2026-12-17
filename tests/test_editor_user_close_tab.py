"""User initiated Script Editor tab closing behavior."""

import pytest

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx]

from hpc_gui.wx_editor_view import build_editor_panel


def _panel():
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    panel = build_editor_panel(frame, path="/tmp/close-a.sh", content="a", is_local=True)
    frame.Show()
    wx.Yield()
    return app, frame, panel


def _dirty(panel):
    editor = panel._wx_editor_controls["editor"]
    editor.SetValue("changed")
    event = wx.CommandEvent(wx.wxEVT_TEXT, editor.GetId())
    editor.GetEventHandler().ProcessEvent(event)
    wx.Yield()


def _finish(frame):
    frame.Destroy()
    wx.Yield()


def test_clean_tab_closes():
    _app, frame, panel = _panel()
    try:
        panel._wx_editor_load_document("/tmp/close-b.sh", "b", is_local=True)
        assert panel._wx_editor_user_close_tab(0)
        assert [d.path for d in panel._wx_editor_model.controller.documents] == ["/tmp/close-b.sh"]
    finally:
        _finish(frame)


@pytest.mark.parametrize("choice,closed", [(wx.NO, True), (wx.CANCEL, False)])
def test_dirty_no_discards_and_cancel_keeps(monkeypatch, choice, closed):
    _app, frame, panel = _panel()
    try:
        _dirty(panel)
        monkeypatch.setattr(wx, "MessageBox", lambda *args, **kwargs: choice)
        assert panel._wx_editor_user_close_tab() is closed
        assert len(panel._wx_editor_model.controller.documents) == 1
        if closed:
            assert not panel._wx_editor_model.controller.active.dirty
            assert not panel._wx_editor_model.controller.active.path
    finally:
        _finish(frame)


def test_dirty_yes_closes_only_after_save_callback(monkeypatch):
    import hpc_gui.wx_editor_view as view

    _app, frame, panel = _panel()
    callbacks = []
    try:
        panel._wx_editor_load_document("/tmp/close-b.sh", "b", is_local=True)
        _dirty(panel)
        monkeypatch.setattr(wx, "MessageBox", lambda *args, **kwargs: wx.YES)
        monkeypatch.setattr(view, "_save_document_leaf", lambda ctx, mode="save", on_done=None: callbacks.append(on_done))
        assert panel._wx_editor_user_close_tab(1)
        assert len(panel._wx_editor_model.controller.documents) == 2
        callbacks[0]()
        assert [d.path for d in panel._wx_editor_model.controller.documents] == ["/tmp/close-a.sh"]
    finally:
        _finish(frame)


def test_closing_last_tab_leaves_empty_untitled_document():
    _app, frame, panel = _panel()
    try:
        assert panel._wx_editor_user_close_tab()
        model = panel._wx_editor_model
        assert len(model.controller.documents) == 1
        assert not model.controller.active.path
        assert not model.controller.active.content
        assert panel._wx_editor_controls["editor"].GetValue() == ""
        assert panel._wx_editor_header["path"].GetValue() == ""
    finally:
        _finish(frame)


def test_closing_last_tab_emits_no_text_event_without_a_document():
    _app, frame, panel = _panel()
    editor = panel._wx_editor_controls["editor"]
    seen = []

    def record(event):
        seen.append(len(panel._wx_editor_model.controller.documents))
        event.Skip()

    editor.Bind(wx.EVT_TEXT, record)
    try:
        assert panel._wx_editor_user_close_tab()
        wx.Yield()
        assert 0 not in seen
    finally:
        _finish(frame)


def test_text_event_without_active_document_is_ignored(monkeypatch):
    _app, frame, panel = _panel()
    model = panel._wx_editor_model
    calls = []
    try:
        model.controller.documents = []
        model.controller.active_index = -1
        monkeypatch.setattr(model.controller, "update_content", lambda content: calls.append(content))
        editor = panel._wx_editor_controls["editor"]
        editor.GetEventHandler().ProcessEvent(wx.CommandEvent(wx.wxEVT_TEXT, editor.GetId()))
        wx.Yield()
        assert calls == []
    finally:
        _finish(frame)
