"""The connection dialog shows the X11 setup guide button next to the checkbox."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx]

from hpc_gui.config import storage
from hpc_gui.core.i18n import current_language, set_language, t
from hpc_gui.wx_connection_dialog import WxConnectionDialog


def _make_dialog(frame, tmp_path, monkeypatch):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    storage.save_config({"profiles": [], "settings": {}})
    return WxConnectionDialog(frame, initial_profile={"name": "fixture"}, mode="add")


def test_guide_button_next_to_x11_checkbox(tmp_path, monkeypatch):
    previous = current_language()
    set_language("en")
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = _make_dialog(frame, tmp_path, monkeypatch)
    try:
        assert hasattr(dialog, "btn_x11_guide")
        assert hasattr(dialog, "cb_x11")
        assert dialog.btn_x11_guide.GetLabel() == t("x11setup.guide_button")
        # Both controls share the same X11 row sizer parent chain.
        assert dialog.btn_x11_guide.GetParent() is dialog.cb_x11.GetParent()
        set_language("tr")
        wx.Yield()
        assert dialog.btn_x11_guide.GetLabel() == t("x11setup.guide_button")
        assert "[x11setup" not in dialog.btn_x11_guide.GetLabel()
    finally:
        dialog.Destroy()
        frame.Destroy()
        set_language(previous)


def test_guide_button_opens_setup_dialog(tmp_path, monkeypatch):
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = _make_dialog(frame, tmp_path, monkeypatch)
    try:
        calls: list[bool] = []
        import hpc_gui.wx_connection_dialog_events as events

        monkeypatch.setattr(
            "hpc_gui.wx_x11_setup_dialog.show_x11_setup_dialog",
            lambda parent: calls.append(True) or 0,
        )
        assert hasattr(events.ConnectionDialogEventsMixin, "_on_x11_guide")
        dialog._on_x11_guide()
        assert calls == [True]
    finally:
        dialog.Destroy()
        frame.Destroy()
