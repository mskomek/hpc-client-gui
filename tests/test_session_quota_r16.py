"""R16 automatic quota eligibility and real SSH-to-wx status delivery."""
from pathlib import Path
from time import monotonic, sleep

import pytest

from hpc_gui.config import storage
from hpc_gui.services.nersc_quota import parse_nersc_showquota_json
from hpc_gui.services.session_quota import resolve_session_quota
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo
from hpc_gui.wx_lifecycle import WxLifecycleController
from hpc_gui.wx_shell_connections import _connection_callbacks
from hpc_gui.wx_shell_quota import clear_shell_quota, start_shell_quota
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer, _MockShell


def _profile(**changes):
    return {"name": "fixture", "username": MOCK_USERNAME,
            "provider_template": {"profile_id": "fixture", "quota_sources": [
                {"id": "scratch", "enabled": True, "consent": True, "scope": "user",
                 "subject_template": "{user}", "backend_id": "nersc-showquota-json",
                 "command_template": "showquota --json", **changes}]}}


@pytest.mark.parametrize("changes,expected", [
    ({}, "eligible"), ({"consent": False}, "ready_not_enabled"),
    ({"enabled": False}, "disabled"), ({"scope": "project"}, "incomplete/unsupported"),
    ({"scope": "group"}, "incomplete/unsupported"),
    ({"subject_template": "another-user"}, "incomplete/unsupported"),
    ({"backend_id": "lumi-quota"}, "incomplete/unsupported"),
    ({"command_template": "unreviewed-command"}, "invalid_configuration"),
    ({"timeout_seconds": "bad"}, "invalid_configuration"),
    ({"timeout_seconds": float("nan")}, "invalid_configuration"),
])
def test_session_request_fails_closed(changes, expected):
    assert resolve_session_quota(_profile(**changes), MOCK_USERNAME).state == expected
    assert resolve_session_quota(_profile(**changes), "different").state != "eligible"


@pytest.mark.parametrize("payload", [
    '[{"fs":"scratch","space_used":true}]',
    '[{"fs":"scratch","space_used":-1}]',
    '[{"fs":"scratch","space_used":NaN}]',
    '[{"fs":"scratch","space_used":1.5}]',
    '[{"fs":"scratch"}]',
    '[{"fs":"scratch","space_used":1},{"fs":"pscratch","space_used":2}]',
])
def test_invalid_numeric_or_ambiguous_quota(payload):
    with pytest.raises(ValueError):
        parse_nersc_showquota_json(payload)


@pytest.mark.gui
@pytest.mark.integration
@pytest.mark.parametrize("scenario", ["ok", "no-consent", "wrong-subject", "malformed", "stale"])
def test_quota_shell_real_wire(tmp_path, monkeypatch, scenario):
    wx = pytest.importorskip("wx")
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    storage.save_config({"profiles": [], "settings": {"ssh_connection_attempts": 1}})
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    bar = frame.CreateStatusBar()
    lifecycle = WxLifecycleController()
    state = {"session": None, "generation": 0}
    calls = []
    fixture = (Path(__file__).parent / "fixtures/quota/nersc/showquota.json").read_text()
    original = _MockShell.respond

    def respond(shell, command):
        if command != "showquota --json":
            return original(shell, command)
        calls.append(command)
        return 0, ("bad-json" if scenario == "malformed" else fixture), ""

    monkeypatch.setattr(_MockShell, "respond", respond)
    remote = tmp_path / "remote"
    remote.mkdir()
    with MockSSHServer(remote) as server:
        ssh = SSHClientWrapper(SSHConnInfo(
            host="127.0.0.1", port=server.port, username=MOCK_USERNAME,
            password=MOCK_PASSWORD, known_hosts_path=str(tmp_path / "known_hosts"),
            allow_agent=False, look_for_keys=False, host_key_decision=lambda request: "once",
        ))
        try:
            ssh.connect()
            profile = _profile(consent=scenario != "no-consent")
            if scenario == "wrong-subject":
                profile["provider_template"]["quota_sources"][0]["subject_template"] = "other"
            session = {"connected": True, "ssh": ssh, "profile": profile}
            callbacks = _connection_callbacks(state, frame, lifecycle)
            if scenario == "stale":
                # Hold actual completed delivery until replacement owns the GUI.
                queued = []
                state.update(session=session, generation=1)
                start_shell_quota(state, session, lifecycle, queued.append, lambda: None)
                deadline = monotonic() + 6
                while not queued and monotonic() < deadline:
                    sleep(0.02)
                assert queued
                replacement = {"profile": {"name": "other"}}
                state.update(session=replacement, generation=2)
                clear_shell_quota(state)
                queued.pop()()
                assert "_quota_status" not in state
                return
            callbacks["on_connected"](session)
            deadline = monotonic() + 6
            while state.get("_quota_status", ("", None))[0] == "loading" and monotonic() < deadline:
                wx.Yield()
                sleep(0.02)
            status, result = state["_quota_status"]
            expected = {"ok":"ok","no-consent":"ready_not_enabled",
                        "wrong-subject":"incomplete/unsupported","malformed":"error"}[scenario]
            assert status == expected
            if scenario == "ok":
                assert result.used_bytes == 987654321
                assert "987,654,321" in bar.GetStatusText()
            assert len(calls) == int(scenario in {"ok", "malformed"})
            callbacks["on_disconnected"](session)
            assert "_quota_status" not in state
            assert "987,654,321" not in bar.GetStatusText()
            assert ssh.client.get_transport().is_active()
        finally:
            lifecycle.shutdown()
            ssh.close()
            frame.Destroy()
            wx.Yield()
    assert app is not None
