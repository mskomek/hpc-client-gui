"""Fake HPC lab: the real shell connects over SSH with MFA and shows quota.

The disposable loopback server stands in for a cluster login node. It
answers the reviewed ``showquota --json`` backend with a fixture; no real
cluster is contacted and no TRUBA-specific format is assumed.
"""
from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import Mock

import paramiko
import pytest

from hpc_gui.config import storage
from hpc_gui.wx_connection_model import _invoke_on_gui_thread
from hpc_gui.wx_shell_quota import shell_quota_label
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer, _MockShell

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx, pytest.mark.integration]

_FIXTURE = Path(__file__).parent / "fixtures/quota/nersc/showquota.json"
_MFA = "disposable-lab-mfa"


def _wait_for(predicate, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        wx.Yield()
        if predicate():
            return
        wx.MilliSleep(20)
    pytest.fail("shell/SSH state did not converge before deadline")


def _click(control):
    event = wx.CommandEvent(wx.EVT_BUTTON.typeId, control.GetId())
    event.SetEventObject(control)
    assert control.GetEventHandler().ProcessEvent(event)


def _lab_profile(port):
    return {
        "name": "fake-hpc-lab", "host": "127.0.0.1", "port": port,
        "username": MOCK_USERNAME, "password": "", "key_path": "",
        "host_key_policy": "accept-new", "ssh_timeout": 5,
        "provider_template": {"profile_id": "fake-hpc-lab", "quota_sources": [
            {"id": "scratch", "enabled": True, "consent": True, "scope": "user",
             "subject_template": "{user}", "backend_id": "nersc-showquota-json",
             "command_template": "showquota --json"}]},
    }


def test_shell_connects_to_fake_hpc_with_mfa_and_shows_quota(tmp_path, monkeypatch):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.setattr(paramiko, "Agent", lambda: Mock(get_keys=lambda: ()))
    quota_commands = []
    original = _MockShell.respond

    def respond(shell, command):
        if command == "showquota --json":
            quota_commands.append(command)
            return 0, _FIXTURE.read_text(encoding="utf-8"), ""
        return original(shell, command)

    monkeypatch.setattr(_MockShell, "respond", respond)
    root = tmp_path / "remote"
    root.mkdir()
    app = wx.App.Get() or wx.App(False)
    with MockSSHServer(root, keyboard_interactive_response=_MFA) as server:
        storage.save_config({"profiles": [_lab_profile(server.port)],
                             "settings": {"ssh_connection_attempts": 1}})
        from hpc_gui.wx_shell import create_shell_frame

        frame, _lifecycle, session_state = create_shell_frame(app, defer_terminal_webview=True)
        frame.Show()
        try:
            panel = next(child for child in _walk(frame) if hasattr(child, "_wx_connection_model"))
            model, controls = panel._wx_connection_model, panel._wx_connection_controls
            assert controls["choices"].SetStringSelection("fake-hpc-lab")
            selection = wx.CommandEvent(wx.EVT_LISTBOX.typeId, controls["choices"].GetId())
            selection.SetEventObject(controls["choices"])
            controls["choices"].GetEventHandler().ProcessEvent(selection)
            model.profiles[0]["password"] = MOCK_PASSWORD
            host_keys, prompts = [], []
            model._host_key_decision = lambda request: _invoke_on_gui_thread(
                lambda: host_keys.append(request) or "once")
            model._keyboard_interactive = lambda request: _invoke_on_gui_thread(
                lambda: prompts.append(request) or [_MFA])

            _click(controls["connect"])
            _wait_for(lambda: session_state.get("_quota_status", ("",))[0] == "ok")
            _wait_for(lambda: shell_quota_label(session_state) in frame.GetStatusBar().GetStatusText())

            assert model.controller.state.value == "connected"
            assert session_state["session"]["ssh"].client.get_transport().is_authenticated()
            assert len(host_keys) == 1 and len(prompts) == 1
            assert quota_commands == ["showquota --json"]
            result = session_state["_quota_status"][1]
            assert result.used_bytes is not None
            assert f"{result.used_bytes:,}" in frame.GetStatusBar().GetStatusText()

            _click(controls["disconnect"])
            _wait_for(lambda: model.controller.state.value == "disconnected")
            _wait_for(lambda: "_quota_status" not in session_state
                      or session_state["_quota_status"][0] != "ok"
                      or session_state.get("session") is None)
        finally:
            frame.Close()
            wx.Yield()


def _walk(window):
    for child in window.GetChildren():
        yield child
        yield from _walk(child)
