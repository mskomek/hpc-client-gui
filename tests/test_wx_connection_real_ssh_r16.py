"""R16: native wx connection events with a real loopback SSH/SFTP wire.

Prompt answers are supplied at the dialog boundary; no transport or
connection-worker replacement is used. This is automated parity, not
manual or foreground-dialog acceptance.
"""
from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import Mock

import paramiko
import pytest

from hpc_gui.config import storage
from hpc_gui.wx_connection import build_connection_panel
from hpc_gui.wx_connection_model import _invoke_on_gui_thread
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx, pytest.mark.integration]


def _dispatch(control, event_type):
    event = wx.CommandEvent(event_type.typeId, control.GetId())
    event.SetEventObject(control)
    assert control.GetEventHandler().ProcessEvent(event)


def _wait_for(predicate, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        wx.Yield()
        if predicate():
            return
        wx.MilliSleep(20)
    pytest.fail("wx/SSH state did not converge before deadline")


@pytest.fixture
def panel_factory(tmp_path, monkeypatch):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    # Do not offer the real operator's agent keys to the disposable server.
    monkeypatch.setattr(paramiko, "Agent", lambda: Mock(get_keys=lambda: ()))
    storage.save_config({"profiles": [], "settings": {}})
    app = wx.App.Get() or wx.App(False)
    frames = []

    def create(profile):
        # The password lives only in the test process. The initial list is
        # loaded through the panel's regular profile loader.
        storage.upsert_profile({**profile, "password": ""})
        frame = wx.Frame(None, size=(900, 600))
        panel = build_connection_panel(frame)
        frames.append((frame, panel))
        model = panel._wx_connection_model
        model.profiles[0]["password"] = profile.get("password", "")
        controls = panel._wx_connection_controls
        frame.Show()
        choices = controls["choices"]
        assert choices.SetStringSelection(profile["name"])
        _dispatch(choices, wx.EVT_LISTBOX)
        return panel, model, controls

    yield create
    for frame, panel in reversed(frames):
        model = panel._wx_connection_model
        if model.controller.session is not None:
            panel._wx_connection_disconnect()
        frame.Destroy()
        wx.Yield()
    assert app is not None


@pytest.mark.parametrize("method", ["password", "publickey", "encrypted-key", "mfa"])
def test_native_wx_connection_real_ssh(tmp_path, panel_factory, method):
    root = tmp_path / "remote"
    root.mkdir()
    (root / "r16-wire-proof.txt").write_text("R16", encoding="utf-8")
    key = paramiko.RSAKey.generate(2048) if "key" in method else None
    phrase = "disposable-r16-key-phrase" if method == "encrypted-key" else ""
    response = "disposable-r16-mfa" if method == "mfa" else None
    key_path = tmp_path / "test-key"
    if key is not None:
        key.write_private_key_file(str(key_path), password=phrase or None)

    with MockSSHServer(root, authorized_public_key=key,
                       keyboard_interactive_response=response) as server:
        panel, model, controls = panel_factory({
            "name": "r16-loopback",
            "host": "127.0.0.1",
            "port": server.port,
            "username": MOCK_USERNAME,
            "password": phrase if key is not None else MOCK_PASSWORD,
            "key_path": str(key_path) if key is not None else "",
            "host_key_policy": "accept-new",
            "ssh_timeout": 5,
        })
        host_keys = []
        prompts = []

        def decide(request):
            def answer():
                assert wx.IsMainThread()
                host_keys.append(request)
                return "save"
            return _invoke_on_gui_thread(answer)

        def interactive(request):
            def answer():
                assert wx.IsMainThread()
                prompts.append(request)
                return [response] if response else []
            return _invoke_on_gui_thread(answer)

        model._host_key_decision = decide
        model._keyboard_interactive = interactive

        _dispatch(controls["connect"], wx.EVT_BUTTON)
        _wait_for(lambda: model.controller.state.value == "connected")
        session = model.controller.session
        transport = session["ssh"].client.get_transport()
        assert transport.is_authenticated()
        assert "r16-wire-proof.txt" in session["ssh"].sftp.listdir("/")
        assert session["profile"]["password"] == ""
        assert len(host_keys) == 1
        assert len(prompts) == (1 if response else 0)
        if response:
            assert prompts[0].echo == (False,)
        generation = session["session_generation"]

        _dispatch(controls["disconnect"], wx.EVT_BUTTON)
        _wait_for(lambda: model.controller.state.value == "disconnected")
        assert model.controller.session is None
        assert not transport.is_active()

        _dispatch(controls["connect"], wx.EVT_BUTTON)
        _wait_for(lambda: model.controller.state.value == "connected")
        assert model.controller.session["session_generation"] != generation
        assert model.controller.session["ssh"].client.get_transport().is_authenticated()
        assert len(host_keys) == 1
        _dispatch(controls["disconnect"], wx.EVT_BUTTON)
        _wait_for(lambda: model.controller.state.value == "disconnected")
