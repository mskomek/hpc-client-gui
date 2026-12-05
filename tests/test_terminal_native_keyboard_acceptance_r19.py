"""Automated native keyboard path from a wx WebView terminal to loopback SSH."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from support.subprocess_environment import project_python_environment


pytestmark = [pytest.mark.gui, pytest.mark.subprocess, pytest.mark.regression]
MARKER = "R28-native-Klavyeden-çğıöşü-Ω"


def test_windows_native_keyboard_reaches_loopback_ssh_pty(record_property):
    if sys.platform != "win32":
        pytest.skip("native Win32 SendInput acceptance runs in the Windows11 guest")

    root = Path(__file__).resolve().parents[1]
    env = project_python_environment(root)
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--native-child"],
            cwd=root,
            capture_output=True,
            text=True,
            env=env,
            timeout=45,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        pytest.fail(
            f"native terminal acceptance timed out; stdout={exc.stdout!r}, stderr={exc.stderr!r}"
        )
    assert result.returncode == 0, (
        f"native terminal acceptance exit={result.returncode}; "
        f"stdout={result.stdout!r}, stderr={result.stderr!r}"
    )
    evidence_line = next(
        (line for line in result.stdout.splitlines() if line.startswith("R19_NATIVE_PTY_RESULT=")),
        None,
    )
    assert evidence_line is not None, result.stdout
    assert evidence_line.isascii(), "child evidence must be safe for locale-dependent Windows pipes"
    evidence = json.loads(evidence_line.partition("=")[2])
    record_property("native_keyboard_evidence", json.dumps(evidence, ensure_ascii=False))
    diagnostic = evidence["diagnostic"]
    assert evidence["status"] == "PASS"
    assert evidence["readback"] == "present"
    assert evidence["rendered_readback"] is True
    assert evidence["marker"] == MARKER
    assert evidence["native_control_bytes"] == {
        "ctrl_c": True,
        "ctrl_z": True,
        "ctrl_d": True,
    }
    assert evidence["pty_initial_size"] == [96, 31]
    assert diagnostic["webview_visible"] is True
    assert diagnostic["webview_client_size"][0] > 0
    assert diagnostic["webview_client_size"][1] > 0
    assert diagnostic["foreground_matches_frame"] is True
    assert diagnostic["desktop_lock_state"] == "unlocked"
    assert diagnostic["desktop_lock_check_source"] == "win32-input-desktop"
    assert diagnostic["input_method"] == "Win32 SendInput"
    assert diagnostic["sendinput_events"] > 0
    assert diagnostic["webview_dom_focus"]["insideTerminal"] is True
    assert "R19_NATIVE_PTY_KEYBOARD_PASS" in result.stdout


def _run_native_child() -> int:
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root / "tests")]

    import threading
    import time
    import tempfile

    import wx

    from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo
    from hpc_gui.wx_shell_smoke_input_focus import wait_for_xterm_dom_focus
    from hpc_gui.wx_shell_smoke_input_windows import (
        send_windows_smoke_text,
        verify_windows_desktop_unlocked,
    )
    from hpc_gui.wx_terminal_webview import WxTerminalWebViewPanel
    from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer

    def send_control_key(frame, panel, wx_module, diagnostic, key_name):
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        frame_handle = int(frame.GetHandle())
        if int(user32.GetForegroundWindow()) != frame_handle:
            diagnostic["control_key_error"] = "foreground_not_test_frame"
            return False
        if not verify_windows_desktop_unlocked(user32, diagnostic, "before_ctrl_" + key_name):
            diagnostic["control_key_error"] = "desktop_not_verified"
            return False
        focus = wait_for_xterm_dom_focus(panel, wx_module)
        diagnostic["control_webview_dom_focus_" + key_name] = focus
        if not isinstance(focus, dict) or focus.get("insideTerminal") is not True:
            diagnostic["control_key_error"] = "terminal_dom_focus_not_confirmed"
            return False
        if int(user32.GetForegroundWindow()) != frame_handle:
            diagnostic["control_key_error"] = "foreground_lost_before_ctrl_key"
            return False
        if not verify_windows_desktop_unlocked(user32, diagnostic, "before_send_ctrl_" + key_name):
            diagnostic["control_key_error"] = "desktop_not_verified_before_ctrl_key"
            return False

        class KeyboardInput(ctypes.Structure):
            _fields_ = [
                ("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class MouseInput(ctypes.Structure):
            _fields_ = [
                ("dx", wintypes.LONG),
                ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class InputUnion(ctypes.Union):
            _fields_ = [("mi", MouseInput), ("ki", KeyboardInput)]

        class Input(ctypes.Structure):
            _anonymous_ = ("data",)
            _fields_ = [("type", wintypes.DWORD), ("data", InputUnion)]

        key_code = {"C": 0x43, "Z": 0x5A, "D": 0x44}[key_name]
        keyup = 0x0002
        events = (Input * 4)(
            Input(1, InputUnion(ki=KeyboardInput(0x11, 0, 0, 0, 0))),
            Input(1, InputUnion(ki=KeyboardInput(key_code, 0, 0, 0, 0))),
            Input(1, InputUnion(ki=KeyboardInput(key_code, 0, keyup, 0, 0))),
            Input(1, InputUnion(ki=KeyboardInput(0x11, 0, keyup, 0, 0))),
        )
        send_input = user32.SendInput
        send_input.argtypes = (wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int)
        send_input.restype = wintypes.UINT
        sent = int(send_input(len(events), events, ctypes.sizeof(Input)))
        diagnostic.setdefault("control_keys_sent", []).append("CTRL+" + key_name)
        diagnostic.setdefault("control_key_event_counts", []).append(sent)
        if sent != len(events):
            return False
        if int(user32.GetForegroundWindow()) != frame_handle:
            diagnostic["control_key_error"] = "foreground_lost_after_ctrl_key"
            return False
        return verify_windows_desktop_unlocked(
            user32, diagnostic, "after_ctrl_" + key_name
        )

    received: list[str] = []
    output_lock = threading.Lock()
    subscribers = []
    marker_seen = threading.Event()

    def capture_output(data: str) -> None:
        with output_lock:
            received.append(data)
            if MARKER in "".join(received):
                marker_seen.set()

    subscribers.append(capture_output)
    diagnostic: dict[str, object] = {"input_method": "Win32 SendInput"}
    result: dict[str, object] = {"status": "PENDING"}

    with tempfile.TemporaryDirectory(prefix="r19_native_pty_") as directory:
        with MockSSHServer(Path(directory)) as server:
            ssh = SSHClientWrapper(
                SSHConnInfo(
                    host="127.0.0.1",
                    port=server.port,
                    username=MOCK_USERNAME,
                    password=MOCK_PASSWORD,
                    known_hosts_path=str(Path(directory) / "known_hosts"),
                ),
                shell_output_cb=lambda data: [callback(data) for callback in tuple(subscribers)],
            )
            ssh._wx_output_subscribers = subscribers
            ssh.connect(shell_size=(96, 31))

            app = wx.App(False)
            app.SetExitOnFrameDelete(True)
            title = f"R19 native terminal acceptance {os.getpid()}"
            frame = wx.Frame(None, title=title, size=(980, 680))
            panel = WxTerminalWebViewPanel(frame, ssh=ssh)
            layout = wx.BoxSizer(wx.VERTICAL)
            layout.Add(panel, 1, wx.EXPAND)
            frame.SetSizer(layout)
            app.SetTopWindow(frame)
            frame.Show()
            frame.Layout()
            frame.Raise()
            wx.Yield()
            ssh.activate_shell_output()

            def finish(status: str, detail: str | None = None) -> None:
                if result["status"] != "PENDING":
                    return
                result["status"] = status
                if detail:
                    result["detail"] = detail
                result["diagnostic"] = diagnostic
                if frame and not frame.IsBeingDeleted():
                    frame.Close()

            deadline = time.monotonic() + 24

            def wait_for_terminal() -> None:
                if time.monotonic() >= deadline:
                    finish(
                        "FAIL",
                        "terminal_not_ready:"
                        + str(getattr(panel, "_webview_failure_stage", "unknown")),
                    )
                    return
                if panel._webview is None:
                    wx.CallLater(100, wait_for_terminal)
                    return
                if not panel._ready or not panel._is_parity:
                    wx.CallLater(100, wait_for_terminal)
                    return
                diagnostic["webview_visible"] = bool(panel._webview.IsShownOnScreen())
                size = panel._webview.GetClientSize()
                diagnostic["webview_client_size"] = [size.width, size.height]
                if not diagnostic["webview_visible"] or size.width <= 0 or size.height <= 0:
                    finish("FAIL", "terminal_webview_not_visible")
                    return
                sent, error = send_windows_smoke_text(
                    frame, panel, wx, diagnostic, "echo " + MARKER
                )
                if not sent:
                    finish("FAIL", error or "native_keyboard_send_failed")
                    return
                wx.CallLater(100, wait_for_readback)

            def wait_for_readback() -> None:
                rendered = MARKER in (panel.hpc_get_buffer_text() or "")
                result["rendered_readback"] = rendered
                if marker_seen.is_set() and rendered:
                    if not result.get("native_control_keys_dispatched"):
                        for key_name in ("C", "Z", "D"):
                            if not send_control_key(frame, panel, wx, diagnostic, key_name):
                                finish("FAIL", "native_ctrl_key_send_failed:" + key_name)
                                return
                        result["native_control_keys_dispatched"] = True
                    wx.CallLater(100, wait_for_control_readback)
                elif time.monotonic() >= deadline:
                    finish("FAIL", "loopback_pty_marker_not_read_back")
                else:
                    wx.CallLater(100, wait_for_readback)

            def wait_for_control_readback() -> None:
                chunks = b"".join(server.shell_input_chunks)
                result["native_control_bytes"] = {
                    "ctrl_c": b"\x03" in chunks,
                    "ctrl_z": b"\x1a" in chunks,
                    "ctrl_d": b"\x04" in chunks,
                }
                if all(result["native_control_bytes"].values()):
                    finish("PASS")
                elif time.monotonic() >= deadline:
                    finish("FAIL", "native_ctrl_bytes_not_received_by_loopback_pty")
                else:
                    wx.CallLater(100, wait_for_control_readback)

            wx.CallLater(100, wait_for_terminal)
            app.MainLoop()
            ssh.close()
            result["pty_initial_size"] = (
                list(server.pty_sizes[-1][:2]) if server.pty_sizes else None
            )
            result["pty_resize_count"] = len(server.resize_sizes)
            result["readback"] = "present" if marker_seen.is_set() else "missing"
            result["marker"] = MARKER if marker_seen.is_set() else None
            received_bytes = b"".join(server.shell_input_chunks)
            result["native_control_bytes"] = {
                "ctrl_c": b"\x03" in received_bytes,
                "ctrl_z": b"\x1a" in received_bytes,
                "ctrl_d": b"\x04" in received_bytes,
            }

    # The parent captures this through a locale-dependent Windows text pipe.
    print("R19_NATIVE_PTY_RESULT=" + json.dumps(result, ensure_ascii=True), flush=True)
    if result["status"] != "PASS" or not marker_seen.is_set():
        return 1
    print("R19_NATIVE_PTY_KEYBOARD_PASS", flush=True)
    return 0


if __name__ == "__main__" and "--native-child" in sys.argv:
    raise SystemExit(_run_native_child())
