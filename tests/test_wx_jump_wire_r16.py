"""R16 real SSH jump-host wire acceptance through native wx connection events."""
import paramiko
import pytest

from hpc_gui.config import storage
from hpc_gui.wx_connection_model import _invoke_on_gui_thread
from support.loopback_bastion_r16 import LoopbackBastion
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer
from test_wx_connection_real_ssh_r16 import _dispatch, _wait_for
from test_wx_connection_real_ssh_r16 import panel_factory as panel_factory

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.integration, pytest.mark.gui, pytest.mark.wx]


@pytest.mark.parametrize("denied", [False, True])
def test_jump_host_wire(tmp_path, panel_factory, monkeypatch, denied):
    messages, decisions = [], []
    monkeypatch.setattr(wx, "MessageBox", lambda text, *a, **k: messages.append(text))
    key = paramiko.RSAKey.generate(2048)
    key_path = tmp_path / "jump-key"
    key.write_private_key_file(str(key_path))
    target_root = tmp_path / "target"
    target_root.mkdir()
    (target_root / "jump-proof.txt").write_text("jump", encoding="utf-8")
    with MockSSHServer(target_root) as target, LoopbackBastion(
        key, target.port, deny=denied
    ) as bastion:
        panel, model, controls = panel_factory({
            "name": "jump", "host": "127.0.0.1", "port": target.port,
            "username": MOCK_USERNAME, "password": MOCK_PASSWORD, "ssh_timeout": 5,
            "jump_host": {"enabled": True, "host": "127.0.0.1", "port": bastion.port,
                          "username": "fixture-jump", "key_path": str(key_path),
                          "host_key_policy": "accept-new"},
        })
        storage.update_settings({"ssh_connection_attempts": 1})

        def decide(request):
            return _invoke_on_gui_thread(lambda: decisions.append(request.role) or "save")

        model._host_key_decision = decide
        _dispatch(controls["connect"], wx.EVT_BUTTON)
        if denied:
            _wait_for(lambda: model.controller.state.value == "failed" and bool(messages))
            assert model.controller.session is None
            assert decisions == ["jump"]
            assert controls["connect"].IsEnabled()
            assert not target.pty_sizes
        else:
            _wait_for(lambda: model.controller.state.value == "connected")
            ssh = model.controller.session["ssh"]
            jump = ssh._jump_connection
            assert jump.client.get_transport().is_authenticated()
            assert ssh.client.get_transport().is_authenticated()
            assert "jump-proof.txt" in ssh.sftp.listdir("/")
            assert decisions == ["jump", "target"]
            known = paramiko.HostKeys(str(tmp_path / "config" / "known_hosts"))
            assert known.lookup(f"[127.0.0.1]:{bastion.port}") is not None
            assert known.lookup(f"[127.0.0.1]:{target.port}") is not None
            _dispatch(controls["disconnect"], wx.EVT_BUTTON)
            _wait_for(lambda: model.controller.state.value == "disconnected")
            assert jump.client is None and jump.channel is None
        assert bastion.requests == [("127.0.0.1", target.port)]
        _wait_for(bastion.finished.is_set)
