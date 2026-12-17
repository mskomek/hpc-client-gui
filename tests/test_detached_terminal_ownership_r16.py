"""Native detached-terminal ownership and child teardown regressions."""
import os
from pathlib import Path
import sys

import pytest
from support.webview2_profile import run_isolated_webview2


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.subprocess
@pytest.mark.parametrize("scenario", ["disconnect", "replace", "destroy", "child"])
def test_detached_terminal_owner_lifetime(tmp_path, scenario):
    pytest.importorskip("wx")
    root = Path(__file__).resolve().parents[1]
    code = r"""
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import wx
import hpc_gui.wx_terminal_webview as webview
from hpc_gui.core import i18n
from hpc_gui.wx_lifecycle import WxLifecycleController
from hpc_gui.wx_shell_connections import _connection_callbacks
from hpc_gui.wx_terminal import show_terminal

scenario = sys.argv[1]
webview._is_webview_available = lambda: False
app = wx.App(False)
app.SetExitOnFrameDelete(False)
parent = wx.Frame(None)
other_parent = wx.Frame(None)
parent.Show()
other_parent.Show()
lifecycle = WxLifecycleController()
other_lifecycle = WxLifecycleController()
old = SimpleNamespace(_wx_output_subscribers=[], send_shell_input=Mock(),
                      resize_shell_pty=Mock(), close=Mock())
new = SimpleNamespace(_wx_output_subscribers=[], send_shell_input=Mock(),
                      resize_shell_pty=Mock(), close=Mock())
session = {"ssh": old}
state = {"session": session, "generation": 1}
before = set(i18n._LANGUAGE_LISTENERS)
baseline_cleanup = len(lifecycle._cleanup)
assert show_terminal(parent, ssh=old, lifecycle=lifecycle,
                     session_owner=session, session_generation=1) == wx.ID_OK
frame = next(w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_terminal_panel"))
panel = frame._wx_terminal_panel
listeners = set(i18n._LANGUAGE_LISTENERS) - before
assert listeners and len(old._wx_output_subscribers) == 1
if scenario == "child":
    child = wx.Panel(panel)
    child.Destroy()
    wx.Yield()
    assert len(old._wx_output_subscribers) == 1, "child destroy closed the terminal"
    assert callable(panel._wx_terminal_model._send_input)
    frame.Destroy()
elif scenario == "destroy":
    frame.Destroy()
else:
    # Same SSH object on another shell is intentionally outside ownership scope.
    show_terminal(other_parent, ssh=old, lifecycle=other_lifecycle)
    other = next(w for w in wx.GetTopLevelWindows()
                 if w is not frame and hasattr(w, "_wx_terminal_panel"))
    assert len(old._wx_output_subscribers) == 2
    callbacks = _connection_callbacks(state, parent, lifecycle)
    if scenario == "disconnect":
        callbacks["on_disconnected"](session)
    else:
        callbacks["on_connected"]({"ssh": new})
    assert len(old._wx_output_subscribers) == 1, "retired subscriber still active"
    assert other._wx_terminal_panel._wx_terminal_model._send_input is not None

wx.CallLater(250, app.ExitMainLoop)
app.MainLoop()
assert not (listeners & i18n._LANGUAGE_LISTENERS), "terminal listeners leaked"
assert panel._wx_terminal_model._send_input is None
assert len(lifecycle._cleanup) == baseline_cleanup + int(scenario == "replace"), "cleanup leaked"
if scenario in {"disconnect", "replace"}:
    assert other in wx.GetTopLevelWindows()
    other.Close()
else:
    assert not old._wx_output_subscribers
i18n.set_language("tr")
lifecycle.shutdown()
other_lifecycle.shutdown()
parent.Destroy()
other_parent.Destroy()
wx.Yield()
print("DETACHED_TERMINAL_PASS", scenario, flush=True)
"""
    env = dict(os.environ, HPC_GUI_CONFIG_ROOT=str(tmp_path / "config"), PYTHONUTF8="1",
               PYTHON_KEYRING_BACKEND="keyring.backends.null.Keyring")
    env["PYTHONPATH"] = os.pathsep.join([str(root / "src"), env.get("PYTHONPATH", "")])
    result = run_isolated_webview2([sys.executable, "-u", "-X", "faulthandler", "-c", code,
                            scenario], cwd=root, env=env, capture_output=True,
                            text=True, encoding="utf-8", timeout=40)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "DETACHED_TERMINAL_PASS" in result.stdout
