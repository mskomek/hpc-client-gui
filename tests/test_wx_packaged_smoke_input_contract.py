"""Guard packaged keyboard input paths and their platform safety gates."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import ctypes
import os
import stat
import pytest

from hpc_gui.wx_shell_smoke_input_focus import (
    read_terminal_diagnostics,
    wx_focus_diagnostic,
)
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


def test_wx_focus_diagnostic_uses_supported_panel_readback():
    class Panel:
        def __init__(self):
            self.focus = Focus(self)

        def request_terminal_diagnostics(self):
            return 19

        def poll_terminal_diagnostics(self, request):
            assert request == 19
            return {"focus": {"insideTerminal": True}}

    class Focus:
        def __init__(self, parent):
            self.parent = parent

        def GetParent(self):
            return self.parent

    panel = Panel()
    wx = SimpleNamespace(
        Window=SimpleNamespace(FindFocus=lambda: panel.focus),
        Yield=lambda: None,
    )

    assert wx_focus_diagnostic(panel, wx) == {
        "wx_focus_type": "Focus",
        "wx_focus_within_terminal_panel": True,
        "webview_dom_focus": {"insideTerminal": True},
    }


def test_packaged_smoke_routes_native_input_through_platform_helpers():
    package = Path(__file__).parents[1] / "src/hpc_gui"
    source = (package / "wx_shell_packaged_smoke.py").read_text(encoding="utf-8")
    assert "wx_focus_diagnostic(panel, wx)" in source
    assert "ctypes.windll.user32" not in source
    assert "_run_js_readback" not in source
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
    assert "_x11_pointer_hit_path(" in x11
    assert "pointer_hit_path_contains_active_window(" in x11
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


def _install_xvfb_proof(monkeypatch, tmp_path, *, failure=None):
    from hpc_gui import wx_shell_smoke_x11_guard as guard

    authority = tmp_path / "Xauthority"
    authority.write_bytes(b"private-fixture-cookie")
    authority.chmod(0o600)
    proc_root = tmp_path / "proc"
    process = proc_root / "123"
    process.mkdir(parents=True)
    socket_root = tmp_path / "sockets"
    socket_root.mkdir()
    socket_path = socket_root / "X99"
    socket_path.touch()
    server_display = ":98" if failure == "display_mismatch" else ":99"
    server_args = ["/usr/bin/Xvfb", server_display, "-screen", "0", "1280x900x24"]
    if failure != "tcp_not_disabled":
        server_args += ["-nolisten", "tcp"]
    if failure == "access_control_disabled":
        server_args.append("-ac")
    server_args += ["-auth", str(authority)]
    (process / "comm").write_text("Xvfb" + chr(10), encoding="ascii")
    (process / "cmdline").write_bytes(bytes([0]).join(os.fsencode(arg) for arg in server_args) + bytes([0]))
    monkeypatch.setattr(guard, "_PROC_ROOT", proc_root)
    monkeypatch.setattr(guard, "_X11_SOCKET_ROOT", socket_root)
    monkeypatch.setattr(guard.os, "getuid", lambda: 1000, raising=False)
    monkeypatch.setenv("HPC_GUI_TEST_XVFB_ISOLATED", "1")
    monkeypatch.setenv("GDK_BACKEND", "x11")
    monkeypatch.setenv("DISPLAY", ":99.0")
    monkeypatch.setenv("XAUTHORITY", str(authority))

    original_stat = guard.os.stat
    original_lstat = guard.os.lstat

    def fake_stat(path, *args, **kwargs):
        if Path(path) == process:
            return SimpleNamespace(st_uid=1000)
        return original_stat(path, *args, **kwargs)

    def fake_lstat(path, *args, **kwargs):
        path = Path(path)
        if path == authority:
            mode = 0o644 if failure == "authority_mode" else 0o600
            owner = 1001 if failure == "authority_owner" else 1000
            return SimpleNamespace(st_mode=stat.S_IFREG | mode, st_uid=owner, st_size=23)
        if path == socket_path:
            owner = 1001 if failure == "socket_owner" else 1000
            return SimpleNamespace(st_mode=stat.S_IFSOCK | 0o777, st_uid=owner)
        return original_lstat(path, *args, **kwargs)

    monkeypatch.setattr(guard.os, "stat", fake_stat)
    monkeypatch.setattr(guard.os, "lstat", fake_lstat)

    def fake_which(name):
        if failure == "ss_unavailable" and name == "ss":
            return None
        if failure == "loginctl_unavailable" and name == "loginctl":
            return None
        return f"/usr/bin/{name}" if name in {"ss", "loginctl"} else None

    monkeypatch.setattr(guard.shutil, "which", fake_which)

    def fake_run(arguments, **_kwargs):
        if arguments[0] == "/usr/bin/ss" and arguments[1:] == ["-x", "-l", "-n", "-p"]:
            pid = {
                "socket_pid": 124,
                "socket_pid_prefix": 1234,
            }.get(failure, 123)
            reported_socket = (
                f"{socket_path}0" if failure == "socket_path_prefix" else socket_path
            )
            output = (
                f"u_str LISTEN 0 4096 {reported_socket} * 0 "
                f'users:(("Xvfb",pid={pid},fd=3))'
            )
            return SimpleNamespace(returncode=0, stdout=output, stderr="")
        if arguments[0] == "/usr/bin/ss" and arguments[1:] == ["-l", "-t", "-n", "-p"]:
            output = "State Recv-Q Send-Q Local Address:Port Peer Address:Port Process" + chr(10)
            if failure == "tcp_listener":
                output += (
                    "LISTEN 0 128 0.0.0.0:6099 0.0.0.0:* "
                    "users:(('Xvfb',pid=123))" + chr(10)
                )
            return SimpleNamespace(returncode=0, stdout=output, stderr="")
        if arguments[0] == "/usr/bin/loginctl" and arguments[1] == "list-sessions":
            return SimpleNamespace(
                returncode=0, stdout="42 1000 test - - active no -" + chr(10), stderr=""
            )
        if arguments[0] == "/usr/bin/loginctl" and arguments[1] == "show-session":
            display = ":99" if failure == "active_session_conflict" else ":10"
            return SimpleNamespace(
                returncode=0,
                stdout="Active=yes" + chr(10) + f"Display={display}" + chr(10),
                stderr="",
            )
        raise AssertionError(f"unexpected isolation probe: {arguments}")

    monkeypatch.setattr(guard.subprocess, "run", fake_run)
    return guard


@pytest.mark.parametrize(
    ("failure", "expected_error"),
    [
        ("authority_mode", "xauthority_not_private"),
        ("authority_owner", "xauthority_not_private"),
        ("display_mismatch", "xvfb_process_not_unique"),
        ("tcp_not_disabled", "xvfb_tcp_not_disabled"),
        ("access_control_disabled", "xvfb_access_control_disabled"),
        ("socket_owner", "xvfb_socket_not_private"),
        ("socket_pid", "xvfb_socket_owner_mismatch"),
        ("socket_path_prefix", "xvfb_socket_owner_mismatch"),
        ("socket_pid_prefix", "xvfb_socket_owner_mismatch"),
        ("tcp_listener", "xvfb_tcp_listener_present"),
        ("active_session_conflict", "display_is_active_logind_session"),
        ("ss_unavailable", "isolation_probe_unavailable"),
        ("loginctl_unavailable", "isolation_probe_unavailable"),
    ],
)
def test_isolated_xvfb_requires_every_security_proof(
    tmp_path, monkeypatch, failure, expected_error
):
    guard = _install_xvfb_proof(monkeypatch, tmp_path, failure=failure)
    diagnostic = {}

    assert guard.verify_desktop_unlocked(diagnostic, "before_input") is False
    assert diagnostic["xvfb_isolation_verified"] is False
    assert diagnostic["xvfb_isolation_error"] == expected_error
    assert diagnostic["desktop_lock_state"] == "unknown"


def test_isolated_xvfb_requests_numeric_ports_and_requires_private_display(
    tmp_path, monkeypatch
):
    guard = _install_xvfb_proof(monkeypatch, tmp_path)
    diagnostic = {}

    assert guard.verify_desktop_unlocked(diagnostic, "before_input") is True
    assert diagnostic["desktop_lock_state"] == "isolated_test_display"
    assert diagnostic["desktop_lock_check_source"] == "verified-xvfb-isolation"
    assert diagnostic["xvfb_isolation_verified"] is True
    assert diagnostic["xvfb_server_pid"] == 123


def test_isolated_xvfb_flag_alone_does_not_bypass_display_checks(monkeypatch):
    from hpc_gui import wx_shell_smoke_x11_guard as guard

    monkeypatch.setenv("HPC_GUI_TEST_XVFB_ISOLATED", "1")
    monkeypatch.setenv("GDK_BACKEND", "wayland")
    monkeypatch.setenv("DISPLAY", ":99")
    diagnostic = {}

    assert guard.verify_desktop_unlocked(diagnostic, "before_input") is False
    assert diagnostic["xvfb_isolation_error"] == "x11_backend_not_explicit"
