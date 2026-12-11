"""A wrong encryption password is named on the re-prompt, not silently retried (F26)."""

from __future__ import annotations

import pytest

from hpc_gui.core.crypto_master import encrypt_with_master
from hpc_gui.core.i18n import t
from hpc_gui.services.connection_profile_service import resolve_password_for_connect


def _profile():
    secret = encrypt_with_master("right-master", "ssh-password")
    # No name: resolved from this dict, never from the saved profile store.
    return {"save_password": True, "password_enc": secret.token, "password_salt": secret.salt}


def test_retry_after_wrong_master_tells_the_prompt(monkeypatch):
    monkeypatch.setattr(
        "hpc_gui.config.storage.update_settings", lambda *a, **k: None,
    )
    answers = iter(["wrong-master", "right-master"])
    events = []

    def ask_master(confirm):
        events.append("ask")
        return next(answers)

    ask_master.notify_wrong = lambda: events.append("wrong")

    assert resolve_password_for_connect(_profile(), ask_master=ask_master) == "ssh-password"
    assert events == ["ask", "wrong", "ask"]


@pytest.mark.gui
@pytest.mark.wx
def test_unlock_dialog_shows_wrong_password_message_after_notify(monkeypatch, wx_app):
    wx = pytest.importorskip("wx")
    from hpc_gui.wx_connection_model import build_master_ask_factory

    monkeypatch.setattr("hpc_gui.config.storage.load_settings", lambda: {})
    seen = []

    def show_modal(dialog):
        # Wrap() turns spaces into line breaks; compare the words only.
        seen.append([
            " ".join(child.GetLabel().split())
            for child in dialog.GetChildren() if isinstance(child, wx.StaticText)
        ])
        return wx.ID_CANCEL

    monkeypatch.setattr(wx.Dialog, "ShowModal", show_modal)
    frame = wx.Frame(None)
    try:
        ask_master = build_master_ask_factory(frame)
        ask_master(False)
        ask_master.notify_wrong()
        ask_master(False)
        ask_master(False)
    finally:
        frame.Destroy()

    wrong = t("login.err_master_wrong")
    assert [wrong in labels for labels in seen] == [False, True, False]
