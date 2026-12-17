"""Fitted dialogs are refitted once shown, so GTK cannot leave buttons clipped."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from hpc_gui.wx_view_support import refit_dialog_when_shown


class _Dialog:
    def __init__(self, alive: bool = True) -> None:
        self.alive = alive
        self.calls: list[str] = []

    def __bool__(self) -> bool:
        return self.alive

    def IsBeingDeleted(self) -> bool:
        return False

    def Layout(self) -> None:
        self.calls.append("Layout")

    def Fit(self) -> None:
        self.calls.append("Fit")

    def CentreOnParent(self) -> None:
        self.calls.append("CentreOnParent")


def _fake_wx():
    queued = []
    return SimpleNamespace(CallAfter=queued.append, GetApp=lambda: object()), queued


def test_dialog_is_centred_now_and_refitted_after_show():
    fake_wx, queued = _fake_wx()
    dialog = _Dialog()

    refit_dialog_when_shown(fake_wx, dialog)

    assert dialog.calls == ["CentreOnParent"]
    assert len(queued) == 1
    queued[0]()
    assert dialog.calls == ["CentreOnParent", "Layout", "Fit", "CentreOnParent"]


def test_destroyed_dialog_is_not_touched_by_the_queued_refit():
    fake_wx, queued = _fake_wx()
    dialog = _Dialog()

    refit_dialog_when_shown(fake_wx, dialog)
    dialog.alive = False
    queued[0]()

    assert dialog.calls == ["CentreOnParent"]


@pytest.mark.gui
@pytest.mark.wx
def test_connection_master_password_dialog_requests_refit(monkeypatch, wx_app):
    wx = pytest.importorskip("wx")
    import hpc_gui.wx_view_support as view_support
    from hpc_gui.wx_connection_model import build_master_ask_factory

    monkeypatch.setattr("hpc_gui.config.storage.load_settings", lambda: {})
    refitted = []
    monkeypatch.setattr(
        view_support, "refit_dialog_when_shown",
        lambda wx_module, dialog: refitted.append(dialog.GetTitle()),
    )
    monkeypatch.setattr(wx.Dialog, "ShowModal", lambda self: wx.ID_CANCEL)
    frame = wx.Frame(None)
    try:
        ask_master = build_master_ask_factory(frame)
        assert ask_master(True) is None
        assert ask_master(False) is None
    finally:
        frame.Destroy()

    assert len(refitted) == 2
