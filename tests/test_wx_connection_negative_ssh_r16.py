"""R16 negative connection acceptance over disposable loopback sockets."""
import socket
from threading import Event

import pytest

from hpc_gui.config import storage
from hpc_gui.ssh.client import SSHClientWrapper
from hpc_gui.wx_connection_model import _invoke_on_gui_thread
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer
from test_wx_connection_real_ssh_r16 import _dispatch, _wait_for
from test_wx_connection_real_ssh_r16 import panel_factory as panel_factory

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.integration, pytest.mark.gui, pytest.mark.wx]


def _profile(port, **overrides):
    return {"name": "r16-negative", "host": "127.0.0.1", "port": port,
            "username": MOCK_USERNAME, "password": MOCK_PASSWORD,
            "host_key_policy": "accept-new", "ssh_timeout": 1, **overrides}


def _capture_errors(monkeypatch):
    messages = []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text))
    return messages


@pytest.mark.parametrize("scenario", ["incorrect-credential", "reject-new-key", "replace-host-key"])
def test_real_ssh_negative_outcome(tmp_path, panel_factory, monkeypatch, caplog, scenario):
    root = tmp_path / "server"
    root.mkdir()
    messages = _capture_errors(monkeypatch)
    decisions = []

    with MockSSHServer(root) as server:
        port = server.port
        profile = _profile(port)
        if scenario == "incorrect-credential":
            profile["password"] = MOCK_PASSWORD + "-invalid"
        panel, model, controls = panel_factory(profile)
        storage.update_settings({"ssh_connection_attempts": 1})

        def decide(request):
            def answer():
                assert wx.IsMainThread()
                decisions.append(request)
                return "reject" if scenario == "reject-new-key" else "save"
            return _invoke_on_gui_thread(answer)

        model._host_key_decision = decide
        model._keyboard_interactive = lambda request: []
        _dispatch(controls["connect"], wx.EVT_BUTTON)
        if scenario != "replace-host-key":
            _wait_for(lambda: model.controller.state.value == "failed" and bool(messages))
            assert model.controller.session is None
            assert controls["connect"].IsEnabled()
            assert profile["password"] not in "\n".join(messages) + caplog.text
            assert len(decisions) == 1
            if scenario == "reject-new-key":
                assert not (tmp_path / "config" / "known_hosts").exists()
            return
        _wait_for(lambda: model.controller.state.value == "connected")
        _dispatch(controls["disconnect"], wx.EVT_BUTTON)
        _wait_for(lambda: model.controller.state.value == "disconnected")

    known_hosts = tmp_path / "config" / "known_hosts"
    saved = known_hosts.read_bytes()
    with MockSSHServer(root, port=port):
        _dispatch(controls["connect"], wx.EVT_BUTTON)
        _wait_for(lambda: model.controller.state.value == "failed" and bool(messages))
        assert model.controller.session is None
        assert controls["connect"].IsEnabled()
        assert len(decisions) == 1
        assert known_hosts.read_bytes() == saved
        assert MOCK_PASSWORD not in "\n".join(messages) + caplog.text


def test_cancel_at_host_key_discards_late_real_transport(tmp_path, panel_factory, monkeypatch):
    closed = Event()
    result_drained = Event()
    close = SSHClientWrapper.close
    call_after = wx.CallAfter

    def observe_close(ssh):
        try:
            return close(ssh)
        finally:
            closed.set()

    def observe_call_after(callback, *args, **kwargs):
        # Wait through the worker's result callback, not just the Cancel click.
        if getattr(callback, "__name__", "") == "done":
            def drain_result(*callback_args, **callback_kwargs):
                try:
                    return callback(*callback_args, **callback_kwargs)
                finally:
                    result_drained.set()

            return call_after(drain_result, *args, **kwargs)
        return call_after(callback, *args, **kwargs)

    monkeypatch.setattr(SSHClientWrapper, "close", observe_close)
    monkeypatch.setattr(wx, "CallAfter", observe_call_after)
    with MockSSHServer(tmp_path) as server:
        panel, model, controls = panel_factory(_profile(server.port, ssh_timeout=5))
        storage.update_settings({"ssh_connection_attempts": 1})

        def decide(request):
            def cancel():
                _dispatch(controls["cancel"], wx.EVT_BUTTON)
                assert model.controller.state.value == "disconnected"
                return "once"
            return _invoke_on_gui_thread(cancel)

        model._host_key_decision = decide
        _dispatch(controls["connect"], wx.EVT_BUTTON)
        _wait_for(lambda: closed.is_set() and result_drained.is_set())
        assert model.controller.session is None
        assert model.controller.state.value == "disconnected"
        assert controls["connect"].IsEnabled()
        assert not server.pty_sizes


def test_ssh_banner_timeout_rearms_connection(panel_factory, monkeypatch):
    messages = _capture_errors(monkeypatch)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        panel, model, controls = panel_factory(_profile(listener.getsockname()[1]))
        storage.update_settings({"ssh_connection_attempts": 1})
        _dispatch(controls["connect"], wx.EVT_BUTTON)
        _wait_for(lambda: model.controller.state.value == "failed" and bool(messages), timeout=8)
        assert model.controller.session is None
        assert controls["connect"].IsEnabled()
