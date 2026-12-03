"""Guard packaged keyboard input paths and their platform safety gates."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import ctypes
import pytest

from hpc_gui.wx_shell_smoke_input_focus import read_terminal_diagnostics
from hpc_gui import wx_shell_smoke_input_windows as smoke_windows


def test_terminal_focus_readback_uses_fresh_bounded_request():
    class Panel:
        def __init__(self):
            self.polls = 0

        def request_terminal_diagnostics(self):
            return 17

        def poll_terminal_diagnostics(self, request):
            assert request == 17
            self.polls += 1
            return {"focus": {"insideTerminal": True}}

    panel = Panel()
    wx = type("Wx", (), {"Yield": staticmethod(lambda: None)})

    assert read_terminal_diagnostics(panel, wx) == {
        "focus": {"insideTerminal": True}
    }
    assert panel.polls == 1


def test_packaged_smoke_routes_native_input_through_platform_helpers():
    package = Path(__file__).parents[1] / "src/hpc_gui"
    source = (package / "wx_shell_packaged_smoke.py").read_text(encoding="utf-8")
    windows = (package / "wx_shell_smoke_input_windows.py").read_text(encoding="utf-8")
    x11 = (package / "wx_shell_smoke_input_x11.py").read_text(encoding="utf-8")
    guard = (package / "wx_shell_smoke_x11_guard.py").read_text(encoding="utf-8")

    assert "send_windows_smoke_text(" in source
    assert "send_x11_smoke_text(" in source
    assert 'os.environ.get("GDK_BACKEND", "").lower() == "x11"' in source
    assert "SendInput" in windows
    assert "wait_for_xterm_dom_focus" in windows
    assert "foreground_lost" in windows
    assert "activate_own_x11_frame" in x11
    assert '"getmouselocation", "--shell"' in x11
    assert '"getwindowpid", pointer_window' in x11
    assert '"not_required_for_x11"' in x11
    assert "verify_desktop_unlocked" in x11
    assert "LockedHint" in guard


@pytest.mark.parametrize(
    ("desktop_name", "expected", "state"),
    [("Default", True, "unlocked"), ("Winlogon", False, "locked")],
)
def test_windows_desktop_guard_requires_the_default_input_desktop(
    desktop_name, expected, state
):
    user32 = SimpleNamespace(
        OpenInputDesktop=Mock(return_value=17),
        GetUserObjectInformationW=Mock(
            side_effect=lambda _handle, _index, buffer, _size, _needed:
            setattr(buffer, "value", desktop_name) or 1
        ),
        CloseDesktop=Mock(return_value=True),
    )
    diagnostic = {}

    assert smoke_windows.verify_windows_desktop_unlocked(
        user32, diagnostic, "before_input"
    ) is expected
    assert diagnostic["desktop_lock_state"] == state
    assert diagnostic["desktop_lock_check_source"] == "win32-input-desktop"
    user32.CloseDesktop.assert_called_once_with(17)


def test_windows_locked_desktop_stops_before_mouse_or_keyboard_input(monkeypatch):
    user32 = SimpleNamespace(
        GetForegroundWindow=Mock(return_value=42),
        GetWindowThreadProcessId=Mock(return_value=1),
        ShowWindow=Mock(return_value=1),
        BringWindowToTop=Mock(return_value=1),
        SetForegroundWindow=Mock(return_value=1),
        SetFocus=Mock(return_value=42),
        SetCursorPos=Mock(return_value=1),
        SendInput=Mock(return_value=0),
    )
    kernel32 = SimpleNamespace(GetCurrentThreadId=Mock(return_value=1))
    monkeypatch.setattr(
        ctypes,
        "windll",
        SimpleNamespace(user32=user32, kernel32=kernel32),
        raising=False,
    )
    monkeypatch.setattr(
        smoke_windows,
        "verify_windows_desktop_unlocked",
        lambda _user32, diagnostic, stage: diagnostic.update(
            desktop_lock_state="locked", desktop_lock_check_stage=stage
        )
        or False,
    )
    frame = SimpleNamespace(GetHandle=lambda: 42)
    webview = SimpleNamespace(
        GetClientSize=lambda: SimpleNamespace(width=800, height=600),
        ClientToScreen=lambda point: point,
    )
    panel = SimpleNamespace(_webview=webview)
    wx_module = SimpleNamespace(Point=lambda x, y: SimpleNamespace(x=x, y=y))
    diagnostic = {}

    sent, error = smoke_windows.send_windows_smoke_text(
        frame, panel, wx_module, diagnostic, "echo marker"
    )

    assert sent is False
    assert error == "keyboard_input:desktop_locked"
    user32.SetCursorPos.assert_not_called()
    user32.SendInput.assert_not_called()
