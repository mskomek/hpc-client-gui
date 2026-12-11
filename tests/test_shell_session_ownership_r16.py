"""R16 shell/terminal ownership regressions without external cluster access."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from hpc_gui.services.connection_controller import ConnectionState
from hpc_gui.wx_connection_model import WxConnectionModel, _controller_disconnect_cb
from hpc_gui.wx_shell_connections import _connection_callbacks
from hpc_gui.wx_terminal_webview_bridge import TerminalBridgeMixin
from test_terminal_owner_r16 import Panel, _ssh
from support.webview2_profile import run_isolated_webview2


def test_retired_disconnect_cannot_clear_replacement(monkeypatch):
    monkeypatch.setattr("hpc_gui.config.storage.load_profiles", lambda: [])
    old, new = {"ssh": _ssh()}, {"ssh": _ssh()}
    terminal = SimpleNamespace(_wx_terminal_set_ssh=Mock())
    state = {"session": new, "generation": 2, "connection_status": "connected",
             "_embedded_terminal_panel": terminal, "_quota_status": ("ok", None)}
    callbacks = _connection_callbacks(state, None, None)
    callbacks["on_disconnected"](old)
    assert state["session"] is new
    assert state["generation"] == 2
    assert state["_quota_status"] == ("ok", None)
    terminal._wx_terminal_set_ssh.assert_not_called()


def test_loss_callback_identifies_actual_invalidated_owner(monkeypatch):
    model = WxConnectionModel()
    transport = object()
    session = {"ssh": transport}
    model.controller.finish(session)
    owner_hook = Mock()
    model._session_invalidated_owner_hook = owner_hook
    monkeypatch.setitem(sys.modules, "wx", SimpleNamespace(
        App=SimpleNamespace(Get=lambda: None)))
    _controller_disconnect_cb(model, lambda: transport)("transport stopped")
    assert model.controller.state == ConnectionState.FAILED
    owner_hook.assert_called_once_with(session)


def test_native_retry_keeps_current_ssh_output_subscription(monkeypatch):
    pending = []
    monkeypatch.setitem(sys.modules, "wx", SimpleNamespace(
        CallAfter=lambda cb, *args: pending.append((cb, args))))
    ssh, replacement = _ssh(), _ssh()
    panel = Panel(ssh)
    panel.hpc_write = Mock()
    panel._webview = Mock()
    panel._webview_create_attempts = 1
    panel._webview_max_attempts = 3
    panel._webview_failure_stage = "native-create-error"
    panel._retired_webviews = []
    panel.GetSizer = Mock()
    panel._mount_webview = Mock()
    panel.Layout = Mock()
    monkeypatch.setattr("hpc_gui.wx_terminal_webview_factory.invalidate_failed_edge_configuration", lambda: None)
    subscriber = ssh._wx_output_subscribers[0]
    subscriber("queued before renderer retry")
    TerminalBridgeMixin._retry_webview_creation(panel, native_completed=True)
    assert panel._generation == 1
    ssh._wx_output_subscribers[0]("fresh after renderer retry")
    for callback, args in pending:
        callback(*args)
    assert [call.args[0] for call in panel.hpc_write.call_args_list] == [
        "queued before renderer retry", "fresh after renderer retry"]
    pending.clear()
    subscriber("queued before reconnect")
    panel.set_ssh(replacement)
    subscriber("retired transport")
    replacement._wx_output_subscribers[0]("replacement")
    for callback, args in pending:
        callback(*args)
    assert [call.args[0] for call in panel.hpc_write.call_args_list][-1:] == ["replacement"]
    assert panel.hpc_write.call_count == 3
    assert len(ssh._wx_output_subscribers) == 0


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.subprocess
def test_deferred_shell_mount_does_not_resurrect_disconnected_ssh(tmp_path):
    pytest.importorskip("wx")
    root = Path(__file__).resolve().parents[1]
    code = r"""
import time
import wx
from types import SimpleNamespace
from unittest.mock import Mock
import hpc_gui.wx_terminal_webview as webview
from hpc_gui.wx_shell_frame import create_shell_frame
webview._is_webview_available = lambda: False
app = wx.App(False)
app.SetExitOnFrameDelete(False)
old = SimpleNamespace(_wx_output_subscribers=[], send_shell_input=Mock(),
                      resize_shell_pty=Mock())
frame, lifecycle, state = create_shell_frame(
    app, tray_factory=lambda parent: None,
    session_state={"session": {"ssh": old}, "generation": 0},
    defer_terminal_webview=True)
assert state["_embedded_terminal_panel"] is None
state.update(session=None, generation=1)
frame.Show()
wx.Yield()
notebook = frame._wx_shell_controls["notebook"]
page = frame._wx_shell_controls["pages"]["NAV-TERMINAL"]["page"]
notebook.SetSelection(next(i for i in range(notebook.GetPageCount())
                           if notebook.GetPage(i) is page))
deadline = time.monotonic() + 5
while state["_embedded_terminal_panel"] is None and time.monotonic() < deadline:
    app.ProcessPendingEvents()
    wx.Yield()
    wx.MilliSleep(10)
assert state["_embedded_terminal_panel"] is not None
assert not old._wx_output_subscribers, "retired SSH was reattached"
lifecycle.shutdown()
frame.Destroy()
wx.Yield()
print("DEFERRED_MOUNT_PASS", flush=True)
"""
    env = dict(os.environ, HPC_GUI_CONFIG_ROOT=str(tmp_path / "config"), PYTHONUTF8="1",
               PYTHON_KEYRING_BACKEND="keyring.backends.null.Keyring")
    env["PYTHONPATH"] = os.pathsep.join([str(root / "src"), env.get("PYTHONPATH", "")])
    result = run_isolated_webview2([sys.executable, "-u", "-X", "faulthandler", "-c", code],
                            cwd=root, env=env, capture_output=True,
                            text=True, encoding="utf-8", timeout=40)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "DEFERRED_MOUNT_PASS" in result.stdout
