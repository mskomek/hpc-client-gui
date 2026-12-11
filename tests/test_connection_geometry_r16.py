"""Logical DPI geometry and native connection dialog small-window acceptance."""
from pathlib import Path
from types import SimpleNamespace
import time

import pytest

from hpc_gui.services.geometry_policy import Rect
from hpc_gui.wx_connection_dialog_geometry import dialog_work_area, fit_dialog_bounds, footer_columns


def _wait_for_layout(wx, predicate, timeout_s: float = 2.0) -> bool:
    app = wx.GetApp()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        app.ProcessPendingEvents()
        wx.Yield()
        if predicate():
            return True
        wx.MilliSleep(5)
    return bool(predicate())


@pytest.mark.parametrize("scale", [100, 125, 150, 200])
@pytest.mark.parametrize("area", [Rect(0, 0, 1024, 720), Rect(-1280, 40, 1280, 680)])
def test_display_fit_caps_minimum_and_repositions(scale, area):
    dip = lambda value: round(value * scale / 100)  # noqa: E731
    current = Rect(9000, -500, dip(900), dip(680))
    target, minimum = fit_dialog_bounds(area, current, (dip(420), dip(300)), dip(12))
    assert area.x <= target.x <= target.x + target.width <= area.x + area.width
    assert area.y <= target.y <= target.y + target.height <= area.y + area.height
    assert minimum[0] <= target.width and minimum[1] <= target.height


@pytest.mark.parametrize("width,expected", [(424, 4), (423, 2), (208, 2), (207, 1)])
def test_footer_columns_never_split_button(width, expected):
    assert footer_columns(width, 100, 8) == expected


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
@pytest.mark.parametrize("width,height", [(1024, 690), (600, 460)])
def test_native_dialog_actions_reachable_after_language_and_expansion(tmp_path, monkeypatch, width, height):
    wx = pytest.importorskip("wx")
    from hpc_gui.config import storage
    from hpc_gui.core.i18n import current_language, set_language
    from hpc_gui.wx_connection_dialog import WxConnectionDialog
    from hpc_gui import wx_connection_dialog_geometry as geometry

    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    storage.save_config({"profiles": [], "settings": {}})
    original = current_language()
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    area = Rect(0, 0, width, height)
    monkeypatch.setattr(geometry, "dialog_work_area", lambda *_args: area)
    dialog = WxConnectionDialog(frame, initial_profile={"name": "fixture", "host": "test"})
    try:
        dialog.dlg.Show()
        dialog.host_ctrl.ChangeValue("unsaved-host")
        for language in ("tr", "en"):
            set_language(language)
            dialog._set_cluster_visible(True)
            dialog._set_advanced_visible(True)
            wx.Yield()
            dialog._relayout()
            wx.Yield()
            bounds = dialog.dlg.GetRect()
            assert bounds.width <= width and bounds.height <= height
            assert dialog.cluster_toggle.GetValue() and dialog.advanced_toggle.GetValue()
            assert dialog.cluster_panel.IsShown() and dialog.advanced_panel.IsShown()
            assert _wait_for_layout(
                wx,
                lambda: (
                    dialog.dlg.GetClientSize().width > 100
                    and dialog.dlg.GetClientSize().height > 100
                    and dialog.scrolled.GetClientSize().height > 0
                ),
            ), (dialog.dlg.GetSize(), dialog.scrolled.GetSize())
            # Read the client area only after the native window has settled;
            # GTK may briefly report its 1x1 creation size during relayout.
            client = dialog.dlg.GetClientSize()
            for button in dialog._action_buttons:
                rect = button.GetRect()
                assert rect.x >= 0 and rect.y >= 0
                assert rect.GetRight() < client.width, (button.GetLabel(), rect, client)
                assert rect.GetBottom() < client.height, (button.GetLabel(), rect, client)
                assert rect.width >= button.GetBestSize().width
                assert rect.height >= button.GetBestSize().height
            content_min = dialog.content.GetMinSize()
            virtual = dialog.scrolled.GetVirtualSize()
            assert virtual.height >= content_min.height, (virtual, content_min)
            assert virtual.width >= content_min.width, (virtual, content_min)
            assert dialog.host_ctrl.GetValue() == "unsaved-host"
            # Native DPI refresh callback must retain all unsaved state.
            dialog._refresh_dialog_dpi()
            wx.Yield()
            assert dialog.host_ctrl.GetValue() == "unsaved-host"
        assert app is not None
    finally:
        dialog.Destroy()
        frame.Destroy()
        wx.Yield()
        set_language(original)


def test_dialog_prefers_owner_monitor_and_recovers_offscreen_window():
    owner, dialog = object(), object()
    areas = [Rect(0, 0, 1920, 1040), Rect(-1280, 40, 1280, 680)]
    class Display:
        def __init__(self, index): self.index = index
        def GetClientArea(self): return areas[self.index]
        @staticmethod
        def GetFromWindow(window): return 1 if window is owner else -1
    wx = SimpleNamespace(Display=Display, NOT_FOUND=-1)
    assert dialog_work_area(wx, dialog, owner) == areas[1]
    assert dialog_work_area(wx, dialog) == areas[0]
