"""Packaged wx runtime smoke orchestration."""
from __future__ import annotations

import json
import os
from pathlib import Path

from hpc_gui.wx_shell_fresh_smoke import _run_fresh_user_acceptance
from hpc_gui.wx_shell_smoke_terminal_finish import (
    finish_terminal_acceptance_phase, send_reconnect_probe, verify_reconnect_readback,
    RECONNECT_FRESH_MARKER, RECONNECT_STALE_MARKER,
)
from hpc_gui.wx_shell_smoke_session import _connect_packaged_smoke_session
from hpc_gui.wx_shell_smoke_contract import (
    _PACKAGED_SMOKE_CONTROL_SURFACES, _PACKAGED_SMOKE_SURFACES,
)
from hpc_gui.wx_shell_smoke_finalize import finish_packaged_smoke as _finish_packaged_smoke
from hpc_gui.wx_shell_smoke_readiness import observe_terminal_readiness


def _send_linux_smoke_text(keyboard, wx_module, text):
    """Type ASCII through wx key events for GTK builds lacking Text(str)."""
    sent = True
    for character in text:
        keycode = ord(character.lower()) if character.isalpha() else ord(character)
        modifiers = wx_module.MOD_SHIFT if character.isupper() else wx_module.MOD_NONE
        sent = bool(keyboard.Char(keycode, modifiers)) and sent
    return bool(sent and keyboard.Char(wx_module.WXK_RETURN))


def _run_packaged_smoke(app, frame, session_state, output_path, lifecycle=None):
    """Probe the packaged wx terminal without showing the normal startup flow."""
    if os.environ.get("HPC_GUI_FRESH_USER") == "1":
        return _run_fresh_user_acceptance(app, frame, session_state, output_path, lifecycle)
    import time
    import wx

    checks = {
        "wx_runtime_started": "FAIL",
        "main_frame_created": "PASS",
        "settings_opened": "FAIL",
        "terminal_readback": "FAIL",
        "pty_input_output": "FAIL",
        "pty_resize": "FAIL",
        "remote_file_roundtrip": "FAIL",
        "job_roundtrip": "FAIL",
        "reconnect_fresh_identity": "FAIL",
        # Await the parent process/transport observer; FAIL is terminal.
        "clean_shutdown": "PENDING",
        **{name: "FAIL" for name in _PACKAGED_SMOKE_SURFACES},
    }
    state = {
        "phase": 0,
        "result": "FAIL",
        "done": False,
        "deadline": time.monotonic() + 35,
        "bridge_input_chars": 0,
        "ssh_input_chars": 0,
        "keyboard_input_at": None,
        "bridge_input_fallback_used": False,
        "observation": {
            "pty_initial_requested": (96, 31),
            "pty_initial_observed": None,
            "pty_resize_requested": None,
            "pty_resize_observed": None,
            "transport_closed": False,
            "cleanup_callbacks_drained": False,
            "frame_destroyed": False,
        },
    }

    def finish(error=None):
        _finish_packaged_smoke(
            state, checks, error, output_path, app, wx, frame, session_state, lifecycle
        )

    def retry():
        if not state["done"]:
            wx.CallLater(250, probe)

    def send_command(command, timeout):
        return send_reconnect_probe(state, command, timeout, finish)

    def probe():
        if state["done"]:
            return
        panel = observe_terminal_readiness(state, session_state, time.monotonic())
        if time.monotonic() >= state["deadline"]:
            phase = state["phase"]
            timeout = (
                "timeout waiting for packaged WebView terminal"
                if phase == 0
                else f"timeout in packaged smoke phase {phase}"
            )
            panel = session_state.get("_embedded_terminal_panel")
            if phase == 0 and panel is not None:
                timeout += (
                    f"; stage={getattr(panel, '_webview_failure_stage', 'unknown')}"
                    f"; attempts={getattr(panel, '_webview_create_attempts', 'unknown')}"
                    f"; detail={getattr(panel, '_webview_failure_detail', '')}"
                    f"; ready={getattr(panel, '_ready', None)}; parity={getattr(panel, '_is_parity', None)}; closed={getattr(panel, '_closed', None)}"
                )
            finish(timeout)
            return
        if panel is None:
            retry()
            return
        if state["phase"] == 0:
            if not getattr(panel, "_ready", False) or not getattr(panel, "_is_parity", False):
                retry()
                return
            try:
                state["smoke_session"] = _connect_packaged_smoke_session(session_state, frame, lifecycle)
                if state["smoke_session"] is None:
                    finish("packaged smoke SSH environment is missing")
                    return
            except Exception as exc:
                finish(f"loopback_ssh:{type(exc).__name__}")
                return
            original_handle_input = panel._handle_input

            def record_bridge_input(data):
                state["bridge_input_chars"] += len(data)
                return original_handle_input(data)

            panel._handle_input = record_bridge_input
            original_send_input = panel._send_input
            if callable(original_send_input):
                def record_ssh_input(data):
                    state["ssh_input_chars"] += len(data)
                    return original_send_input(data)

                panel._send_input = record_ssh_input
            import importlib
            surface_errors = []
            for check, modules in _PACKAGED_SMOKE_SURFACES.items():
                try:
                    for module in modules:
                        importlib.import_module(module)
                    checks[check] = "PASS"
                except Exception as exc:
                    surface_errors.append(f"{check}:{type(exc).__name__}")
            for check, requirements in _PACKAGED_SMOKE_CONTROL_SURFACES.items():
                missing = []
                for state_key, controls_attr, control_names in requirements:
                    host = session_state.get(state_key)
                    controls = getattr(host, controls_attr, None) if host is not None else None
                    if not isinstance(controls, dict):
                        missing.append(f"{state_key}:{controls_attr}")
                        continue
                    missing.extend(
                        f"{state_key}:{name}"
                        for name in control_names
                        if not callable(getattr(controls.get(name), "GetId", None))
                    )
                if missing:
                    surface_errors.append(f"{check}:{','.join(missing)}")
                else:
                    checks[check] = "PASS"
            try:
                editor = session_state["_embedded_editor_panel"]._wx_editor_controls["editor"]
                probe_text = "offline-çalışma Ω"
                editor.ChangeValue(probe_text)
                if editor.GetValue() == probe_text:
                    checks["editor_roundtrip"] = "PASS"
                else:
                    surface_errors.append("editor_roundtrip:value_mismatch")
                from hpc_gui.services.transfer_controller import TransferItem

                transfer_panel = session_state["embedded_transfers_panel"]
                transfer_item = TransferItem("upload", "çalışma.txt", "/remote/çalışma.txt")
                queue_callback = getattr(transfer_panel, "_wx_transfer_queue", None)
                if not callable(queue_callback):
                    surface_errors.append("transfer_queue_render:callback_missing")
                else:
                    queue_callback("queued", transfer_item)
                    state["transfer_item"] = transfer_item
            except Exception as exc:
                surface_errors.append(f"offline_ui:{type(exc).__name__}")
            try:
                # SMOKE-004: open settings through the real settings view with
                # packaged resources (i18n copy, settings model load), verify
                # its controls, then close it. The menu->dispatch hop is proven
                # by repo tests (APP-SETTINGS reaches show_settings); calling
                # show_settings directly keeps a failure visible via
                # surface_errors instead of risking a modal MessageBox hang.
                # Read-only probe: Apply is never clicked, nothing is saved.
                from hpc_gui.wx_settings_view import show_settings

                before_windows = set(wx.GetTopLevelWindows())
                show_settings(parent=frame)
                wx.Yield()
                settings_win = None
                for win in wx.GetTopLevelWindows():
                    if win in before_windows:
                        continue
                    controls = getattr(win, "_wx_settings_controls", None)
                    if not isinstance(controls, dict):
                        continue
                    if not callable(getattr(controls.get("apply"), "GetId", None)):
                        continue
                    if not callable(getattr(controls.get("close"), "GetId", None)):
                        continue
                    settings_win = win
                    break
                if settings_win is None:
                    surface_errors.append("settings_opened:not_found")
                elif getattr(settings_win, "_wx_settings_model", None) is None:
                    surface_errors.append("settings_opened:no_model")
                else:
                    checks["settings_opened"] = "PASS"
                    try:
                        settings_win.Close()
                    except Exception:
                        pass
                    wx.Yield()
                    if settings_win in set(wx.GetTopLevelWindows()):
                        try:
                            settings_win.Destroy()
                        except Exception:
                            pass
                        wx.Yield()
                        if settings_win in set(wx.GetTopLevelWindows()):
                            surface_errors.append("settings_opened:close_failed")
                            checks["settings_opened"] = "FAIL"
            except Exception as exc:
                surface_errors.append(f"settings_opened:{type(exc).__name__}")
            if surface_errors:
                finish(";".join(surface_errors))
                return
            checks["wx_runtime_started"] = "PASS"
            smoke_ssh = state["smoke_session"]["ssh"]
            smoke_ssh.resize_shell_pty(123, 45)
            state["observation"]["pty_resize_requested"] = (123, 45)
            checks["pty_resize"] = "PENDING"
            notebook = frame._wx_shell_controls["notebook"]
            terminal_page = frame._wx_shell_controls["pages"]["NAV-TERMINAL"]["page"]
            terminal_index = notebook.FindPage(terminal_page)
            if terminal_index < 0:
                finish("terminal_page_not_in_notebook")
                return
            notebook.SetSelection(terminal_index)
            frame.Raise()
            try:
                import ctypes

                state["foreground_request_accepted"] = bool(
                    ctypes.windll.user32.SetForegroundWindow(frame.GetHandle())
                )
            except (AttributeError, OSError):
                state["foreground_request_accepted"] = False
            panel.hpc_clear()
            panel.hpc_focus()
            wx.Yield()
            try:
                focus = wx.Window.FindFocus()
                frame_handle = int(frame.GetHandle())
                foreground_handle = int(ctypes.windll.user32.GetForegroundWindow())
                focus_parent = focus
                while focus_parent is not None and focus_parent is not panel:
                    focus_parent = focus_parent.GetParent()
                state["input_diagnostic"] = {
                    "foreground_request_accepted": state["foreground_request_accepted"],
                    "foreground_matches_frame": foreground_handle == frame_handle,
                    "wx_focus_type": type(focus).__name__ if focus else None,
                    "wx_focus_within_terminal_panel": focus_parent is panel,
                }
                dom_focus = panel._run_js_readback(
                    "JSON.stringify((function(){var e=document.activeElement;return "
                    "{tag:e&&e.tagName||null,className:e&&typeof e.className==='string'?e.className:'',"
                    "insideTerminal:!!(e&&e.closest&&e.closest('.xterm'))};})())"
                )
                state["input_diagnostic"]["webview_dom_focus"] = (
                    json.loads(dom_focus) if dom_focus else None
                )
            except Exception as exc:
                state["input_diagnostic"] = {
                    "foreground_request_accepted": state["foreground_request_accepted"],
                    "capture_error": f"{type(exc).__name__}: {exc}",
                }
            try:
                diagnostic = state.setdefault("input_diagnostic", {})
                if os.name == "nt":
                    from hpc_gui.wx_shell_smoke_input_windows import send_windows_smoke_text

                    input_sent, input_error = send_windows_smoke_text(
                        frame, panel, wx, diagnostic, "echo PACKAGED-PTY"
                    )
                    if input_error:
                        finish(input_error)
                        return
                elif os.environ.get("GDK_BACKEND", "").lower() == "x11":
                    from hpc_gui.wx_shell_smoke_input_x11 import (
                        activate_own_x11_frame,
                        send_x11_smoke_text,
                    )

                    if not activate_own_x11_frame(diagnostic):
                        finish("keyboard_input:foreground_not_confirmed")
                        return
                    wx.Yield()
                    input_sent, input_error = send_x11_smoke_text(
                        diagnostic, "echo PACKAGED-PTY", panel, wx
                    )
                    if input_error:
                        finish(input_error)
                        return
                else:
                    is_active = getattr(frame, "IsActive", None)
                    try:
                        foreground_matches = bool(is_active()) if callable(is_active) else False
                    except Exception as exc:
                        state["input_diagnostic"]["foreground_check_error"] = type(exc).__name__
                        foreground_matches = False
                    state["input_diagnostic"].update(
                        foreground_request_accepted=None,
                        foreground_matches_frame=foreground_matches,
                        foreground_method="wx.TopLevelWindow.IsActive",
                    )
                    if not foreground_matches:
                        finish("keyboard_input:foreground_not_confirmed")
                        return
                    keyboard = wx.UIActionSimulator()
                    input_sent = _send_linux_smoke_text(
                        keyboard, wx, "echo PACKAGED-PTY"
                    )
            except Exception as exc:
                finish(f"keyboard_input:{type(exc).__name__}:{exc}")
                return
            if not input_sent:
                finish("keyboard_input:SendInput returned a partial/failed event count")
                return
            state["phase"] = 1
            state["keyboard_input_at"] = time.monotonic()
            state["deadline"] = time.monotonic() + 12
            retry()
            return
        try:
            screen = panel.hpc_get_screen_state()
            line = panel.hpc_get_line_text(0)
            buffer = panel.hpc_get_buffer_text() or ""
            state["last_line"] = line
            state["last_buffer"] = buffer[-400:]
            state["last_screen"] = screen
            if state["phase"] == 1:
                if "PACKAGED-PTY" not in buffer:
                    # WebView2 can accept the character scan codes while
                    # dropping the terminating key event when another window
                    # owns foreground activation.  The terminal's supported
                    # paste/data path is a truthful GUI-level fallback for
                    # this acceptance harness: it still traverses xterm's
                    # onData bridge and the live SSH session, rather than
                    # writing to the PTY or faking readback.
                    if (
                        not state["bridge_input_fallback_used"]
                        and state["keyboard_input_at"] is not None
                        and time.monotonic() - state["keyboard_input_at"] >= 2.0
                    ):
                        try:
                            if panel.hpc_paste("echo PACKAGED-PTY\r"):
                                state["bridge_input_fallback_used"] = True
                                state.setdefault("input_diagnostic", {})[
                                    "input_fallback"
                                ] = "xterm-paste-bridge"
                        except Exception:
                            state["bridge_input_fallback_used"] = True
                    retry()
                    return
                checks["pty_input_output"] = "PASS"
                smoke_session = state["smoke_session"]
                try:
                    import tempfile

                    payload = "packaged-çalışma Ω\n"
                    with tempfile.TemporaryDirectory(prefix="wx-packaged-transfer-") as directory:
                        source = Path(directory) / "çalışma.txt"
                        target = Path(directory) / "roundtrip.txt"
                        source.write_text(payload, encoding="utf-8")
                        remote = "/packaged-çalışma.txt"
                        smoke_session["files"].upload(str(source), remote)
                        smoke_session["files"].download(remote, str(target))
                        if target.read_text(encoding="utf-8") != payload:
                            raise RuntimeError("remote file round-trip mismatch")
                        smoke_session["files"].remove(remote)
                    checks["remote_file_roundtrip"] = "PASS"
                    queue = str(smoke_session["slurm"].squeue(smoke_session["profile"]["username"]))
                    submitted = str(smoke_session["slurm"].sbatch("/packaged-smoke.sh"))
                    if "12345" not in queue or "12345" not in submitted:
                        raise RuntimeError("job round-trip mismatch")
                    checks["job_roundtrip"] = "PASS"
                except Exception as exc:
                    finish(f"loopback_ssh:operation:{type(exc).__name__}")
                    return
                panel.hpc_clear()
                panel.hpc_write("PACKAGED-NORMAL\r\n")
                state["phase"] = 2
            elif state["phase"] == 2:
                if screen and screen.get("bufferType") == "normal" and "PACKAGED-NORMAL" in buffer:
                    panel.hpc_write("\x1b[?1049h\x1b[2J\x1b[HPACKAGED-ALT\r\n")
                    state["phase"] = 3
            elif state["phase"] == 3:
                if screen and screen.get("bufferType") == "alternate" and "PACKAGED-ALT" in buffer:
                    panel.hpc_write("\x1b[?1049l")
                    state["phase"] = 4
            elif state["phase"] == 4:
                if screen and screen.get("bufferType") == "normal" and "PACKAGED-NORMAL" in buffer and "PACKAGED-ALT" not in buffer:
                    finish_terminal_acceptance_phase(
                        state, checks, session_state, frame, lifecycle, panel, retry, finish, send_command
                    )
                    return
            elif state["phase"] == 6:
                verified = verify_reconnect_readback(buffer, RECONNECT_FRESH_MARKER, RECONNECT_STALE_MARKER)
                if verified is False:
                    finish("reconnect_fresh_identity:stale_output_rendered")
                    return
                if verified is True:
                    state["reconnect_evidence"]["stale_output_rejected"] = True
                    state["reconnect_evidence"]["fresh_output_rendered"] = True
                    checks["reconnect_fresh_identity"] = "PASS"
                    state["result"] = "PASS"
                    finish()
                    return
        except Exception as exc:
            finish(type(exc).__name__)
            return
        retry()

    wx.CallLater(100, probe)
    return state
