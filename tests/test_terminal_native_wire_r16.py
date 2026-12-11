"""Real native WebView and loopback SSH PTY; no OS-level input injection."""
from pathlib import Path
import subprocess
import faulthandler
import sys
import time

import pytest

from hpc_gui.config import storage
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer
from support.subprocess_environment import project_python_environment
from support.wx_webview_probe import wait_until_ready


@pytest.mark.gui
@pytest.mark.integration
@pytest.mark.subprocess
def test_native_webview_real_ssh_paste_and_resize(tmp_path):
    env = project_python_environment(Path(__file__).resolve().parents[1])
    env["WEBVIEW2_USER_DATA_FOLDER"] = str(tmp_path / "webview-profile")
    env["HPC_GUI_CONFIG_ROOT"] = str(tmp_path / "config")
    env["PYTHON_KEYRING_BACKEND"] = "keyring.backends.null.Keyring"
    env["PYTHONUTF8"] = "1"
    stdout = tmp_path / "native-stdout.log"
    stderr = tmp_path / "native-stderr.log"
    with stdout.open("wb") as out, stderr.open("wb") as err:
        try:
            result = subprocess.run([sys.executable, "-X", "faulthandler", str(Path(__file__).resolve()), str(tmp_path)],
                                    env=env, stdout=out, stderr=err, timeout=60)
        except subprocess.TimeoutExpired:
            pytest.fail("native probe timeout:\n" + stdout.read_text(encoding="utf-8", errors="replace")
                        + stderr.read_text(encoding="utf-8", errors="replace"))
    logs = stdout.read_text(encoding="utf-8", errors="replace") + stderr.read_text(encoding="utf-8", errors="replace")
    assert result.returncode == 0, logs
    assert "NATIVE_DIAGNOSTICS_PASS" in logs
    assert "NATIVE_WIRE_PASS" in logs
    assert "NATIVE_TEARDOWN_RETURNED" in logs



def probe(root):
    faulthandler.enable()
    faulthandler.dump_traceback_later(25, repeat=True)
    print("STAGE: before wx", flush=True)
    import wx
    from hpc_gui.wx_terminal_webview import WxTerminalWebViewPanel

    storage.save_config({"profiles": [], "settings": {"ssh_connection_attempts": 1}})
    app = wx.App(False)
    app.SetExitOnFrameDelete(False)
    print("STAGE: app ready", flush=True)
    frame = wx.Frame(None, size=(900, 600), title="R16 native PTY fixture")
    remote = root / "remote"
    remote.mkdir()
    subscribers = []
    ssh_output_chunks = []
    with MockSSHServer(remote) as server:

        def record_shell_output(data):
            ssh_output_chunks.append(data)
            for callback in tuple(subscribers):
                callback(data)

        ssh = SSHClientWrapper(SSHConnInfo(
            host="127.0.0.1", port=server.port, username=MOCK_USERNAME,
            password=MOCK_PASSWORD, known_hosts_path=str(root / "known_hosts"),
            allow_agent=False, look_for_keys=False, host_key_decision=lambda request: "once",
        ), shell_output_cb=record_shell_output)
        ssh._wx_output_subscribers = subscribers
        panel = WxTerminalWebViewPanel(frame, ssh=ssh)
        ssh_input_chunks = []
        original_send_input = panel._send_input

        def record_shell_input(data):
            ssh_input_chunks.append(data)
            return original_send_input(data)

        panel._send_input = record_shell_input
        print("STAGE: panel constructed", flush=True)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(panel, 1, wx.EXPAND)
        frame.SetSizer(sizer)
        try:
            ssh.connect(shell_size=(96, 31))
            print("STAGE: SSH connected", flush=True)
            ssh.activate_shell_output()
            frame.Show()
            print("STAGE: frame shown", flush=True)
            assert wait_until_ready(wx, lambda: panel._ready and panel._is_parity, 25), (
                panel._webview_failure_stage, panel._webview_failure_detail)
            print("STAGE: WebView ready", flush=True)
            panel.hpc_focus()
            diagnostic_request = panel.request_terminal_diagnostics()
            assert diagnostic_request is not None
            assert wait_until_ready(wx, lambda: panel.poll_terminal_diagnostics(diagnostic_request) is not None, 5)
            diagnostics = panel.poll_terminal_diagnostics(diagnostic_request)
            assert type(diagnostics["focus"]["insideTerminal"]) is bool
            assert set(diagnostics["inputEvents"]) == {"keydown", "beforeinput", "input"}
            print("NATIVE_DIAGNOSTICS_PASS", flush=True)
            marker = "R16-WIRE-\u00e7\u011f\u0131"
            panel_write_marker = []
            original_hpc_write = panel.hpc_write

            def record_terminal_write(data):
                if marker in str(data):
                    panel_write_marker.append(True)
                return original_hpc_write(data)

            panel.hpc_write = record_terminal_write
            assert panel.hpc_paste("echo " + marker + "\r")
            if not wait_until_ready(wx, lambda: marker in (panel.hpc_get_buffer_text() or ""), 10):
                server_input = b"".join(server.shell_input_chunks).decode("utf-8", errors="replace")
                ssh_input = "".join(str(chunk) for chunk in ssh_input_chunks)
                ssh_output = "".join(str(chunk) for chunk in ssh_output_chunks)
                buffer = panel.hpc_get_buffer_text() or ""
                inflight = panel._gtk_queue.inflight
                snapshot = panel._gtk_screen_snapshot
                pytest.fail(
                    "terminal paste marker did not reach xterm readback: "
                    f"focus={diagnostics['focus']!r}; "
                    f"marker_at_panel_input={marker in ssh_input}; "
                    f"marker_at_server_input={marker in server_input}; "
                    f"marker_at_ssh_output={marker in ssh_output}; "
                    f"marker_at_terminal_write={bool(panel_write_marker)}; "
                    f"gtk_query_pending={panel._gtk_query_pending}; "
                    f"gtk_inflight={(inflight.seq, inflight.method) if inflight else None}; "
                    f"gtk_queued={[(item.seq, item.method) for item in panel._gtk_queue._queued]!r}; "
                    f"gtk_snapshot_lines={len(snapshot.get('lines', [])) if isinstance(snapshot, dict) else None}; "
                    f"gtk_snapshot_has_marker={marker in repr(snapshot) if snapshot is not None else None}; "
                    f"buffer_tail={buffer[-200:]!r}; "
                    f"lifecycle={panel.webview_lifecycle_telemetry()!r}"
                )
            print("STAGE: readback", flush=True)
            bracketed_payload = "R28-BRACKETED-PASTE"
            panel.hpc_write("\x1b[?2004h")
            wx.MilliSleep(200)
            wx.Yield()
            assert panel.hpc_paste(bracketed_payload)
            expected_bracketed_input = (
                b"\x1b[200~" + bracketed_payload.encode("ascii") + b"\x1b[201~"
            )
            assert wait_until_ready(
                wx,
                lambda: expected_bracketed_input in b"".join(server.shell_input_chunks),
                8,
            ), (
                "xterm did not wrap paste while bracketed-paste mode was enabled: "
                f"{b''.join(server.shell_input_chunks)!r}"
            )
            panel.hpc_write("\x1b[?2004l")
            assert wait_until_ready(
                wx,
                lambda: panel._gtk_queue.inflight is None
                and not panel._gtk_queue._queued,
                5,
            ), "terminal bridge queue did not drain before renderer reload"
            ready_messages = []
            original_ready = panel._on_bridge_ready

            def record_bridge_ready():
                ready_messages.append(True)
                return original_ready()

            panel._on_bridge_ready = record_bridge_ready
            # LoadURL of the already-loaded file URL is a no-op on GTK WebKit.
            # Exercise an actual renderer document reload on each backend.
            panel._webview.Reload()
            assert wait_until_ready(wx, lambda: bool(ready_messages), 25), (
                "reloaded terminal document did not send a bridge-ready message; "
                f"lifecycle={panel.webview_lifecycle_telemetry()!r}"
            )
            prior_resize_count = len(server.resize_sizes)
            prior_geometry = (
                server.resize_sizes[-1][:2]
                if server.resize_sizes
                else server.pty_sizes[-1][:2]
            )
            bridge_resize_messages = []
            original_handle_resize = panel._handle_resize

            def record_resize_message(cols, rows, pixel_width=0, pixel_height=0):
                bridge_resize_messages.append((cols, rows, pixel_width, pixel_height))
                return original_handle_resize(cols, rows, pixel_width, pixel_height)

            panel._handle_resize = record_resize_message
            prior_fragment_sequence = panel._gtk_queue.last_sequence
            prior_client_size = frame.GetClientSize()
            frame.SetClientSize((
                prior_client_size.width + 160,
                prior_client_size.height + 80,
            ))
            frame.Layout()
            assert wait_until_ready(
                wx,
                lambda: len(server.resize_sizes) > prior_resize_count
                and any(
                    resize[:2] != prior_geometry
                    for resize in server.resize_sizes[prior_resize_count:]
                ),
                8,
            ), (
                "native FitAddon resize did not reach SSH PTY: "
                f"server={server.resize_sizes!r} frame={frame.GetClientSize()!r} "
                f"panel={panel.GetClientSize()!r} webview={panel._webview.GetClientSize()!r} "
                f"timer_running={panel._resize_timer.IsRunning()} "
                f"fragment_sequence={prior_fragment_sequence}->{panel._gtk_queue.last_sequence} "
                f"fragment_inflight={panel._gtk_queue.inflight!r} "
                f"fragment_queued={[(item.seq, item.method) for item in panel._gtk_queue._queued]!r} "
                f"ack_timer_sequence={panel._gtk_ack_timer_seq} "
                f"bridge_resize_messages={bridge_resize_messages!r}"
            )
            assert ssh.client.get_transport().is_active()
            print("NATIVE_WIRE_PASS", flush=True)
        finally:
            print("STAGE: closing panel", flush=True)
            panel.close()
            ssh.close()
            print("STAGE: destroying frame", flush=True)
            frame.Destroy()
            wx.YieldIfNeeded()
            print("NATIVE_TEARDOWN_RETURNED", flush=True)
    # No forced exit: the native process must return normally.
    time.sleep(0.05)
    faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    probe(Path(sys.argv[1]))
