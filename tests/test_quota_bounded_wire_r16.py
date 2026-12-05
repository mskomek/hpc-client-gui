"""Real-wire acceptance of the bounded production quota command adapter."""
from pathlib import Path
from threading import Event
from time import monotonic, sleep

import pytest

from hpc_gui.config import storage
from hpc_gui.services.quota_monitor import QuotaMonitor, build_production_quota_backend_registry
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo
from support.mock_ssh_server import (
    MOCK_PASSWORD,
    MOCK_USERNAME,
    MockSSHServer,
    _MockShell,
    _ServerInterface,
)


@pytest.mark.integration
@pytest.mark.parametrize("scenario", ["ok", "stdout-limit", "stderr-limit", "timeout",
                                      "failed", "malformed", "no-consent", "cancel",
                                      "cancel-during-channel-open",
                                      "delayed-channel-open", "delayed-channel-open-timeout",
                                      "default-delayed-channel-open-timeout"])
def test_bounded_production_quota(tmp_path, monkeypatch, scenario):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    storage.save_config({"profiles": [], "settings": {"ssh_connection_attempts": 1}})
    calls, logs = [], []
    fixture = (Path(__file__).parent / "fixtures/quota/nersc/showquota.json").read_text()
    original = _MockShell.respond

    def respond(shell, command):
        if command != "showquota --json":
            return original(shell, command)
        calls.append(command)
        if scenario == "stdout-limit":
            return 0, "sensitive-fixture-output" * 100, ""
        if scenario == "stderr-limit":
            return 0, fixture, "sensitive-fixture-error" * 100
        if scenario in {"timeout", "cancel"}:
            sleep(0.6)
        if scenario == "failed":
            return 1, "", "sensitive-fixture-error"
        if scenario == "malformed":
            return 0, "not-json", ""
        return 0, fixture, ""

    monkeypatch.setattr(_MockShell, "respond", respond)
    remote = tmp_path / "remote"
    remote.mkdir()
    (remote / "quota-proof.txt").write_text("alive", encoding="utf-8")
    delayed_open = scenario in {
        "delayed-channel-open",
        "delayed-channel-open-timeout",
        "default-delayed-channel-open-timeout",
        "cancel-during-channel-open",
    }
    delayed_channels = []
    delayed_open_finished = Event()
    channel_open_entered = Event()
    release_channel_open = Event()
    if delayed_open:
        from hpc_gui.ssh import bounded_command

        if scenario == "delayed-channel-open-timeout":
            monkeypatch.setattr(bounded_command, "MAX_CHANNEL_OPEN_SECONDS", 0.05)
        elif scenario == "default-delayed-channel-open-timeout":
            assert bounded_command.MAX_CHANNEL_OPEN_SECONDS == 2.0
        original_check_channel_request = _ServerInterface.check_channel_request
        session_requests = 0

        def check_channel_request_with_delay(server_interface, kind, chanid):
            nonlocal session_requests
            if kind == "session":
                session_requests += 1
                if session_requests == 3:
                    delayed_channels.append(chanid)
                    if scenario == "cancel-during-channel-open":
                        channel_open_entered.set()
                        release_channel_open.wait(timeout=5)
                    else:
                        delay = 2.3 if scenario == "default-delayed-channel-open-timeout" else 0.3
                        sleep(delay)
            try:
                return original_check_channel_request(server_interface, kind, chanid)
            finally:
                if kind == "session" and session_requests == 3:
                    delayed_open_finished.set()

        monkeypatch.setattr(_ServerInterface, "check_channel_request", check_channel_request_with_delay)
    with MockSSHServer(remote) as server:
        ssh = SSHClientWrapper(SSHConnInfo(
            host="127.0.0.1", port=server.port, username=MOCK_USERNAME,
            password=MOCK_PASSWORD, known_hosts_path=str(tmp_path / "known_hosts"),
            allow_agent=False, look_for_keys=False, host_key_decision=lambda request: "once",
        ), log_cb=logs.append)
        monitor = QuotaMonitor(build_production_quota_backend_registry(), ssh.run_quota,
                               max_output=1024)
        try:
            ssh.connect()
            opened_channels = []
            if scenario == "cancel-during-channel-open":
                transport = ssh.client.get_transport()
                original_open_session = transport.open_session

                def track_open_session(*args, **kwargs):
                    channel = original_open_session(*args, **kwargs)
                    opened_channels.append(channel)
                    return channel

                transport.open_session = track_open_session
            source = {"id": "scratch", "enabled": True, "consent": scenario != "no-consent",
                      "backend_id": "nersc-showquota-json", "command_template": "showquota --json",
                      "scope": "user", "timeout_seconds": 0.15 if scenario == "timeout" else 3}
            start = monotonic()
            future = monitor.refresh(source, connection_id="fixture", provider_id="nersc",
                                     subject=MOCK_USERNAME)
            if scenario == "no-consent":
                assert future is None and not calls
                return
            if scenario == "cancel":
                deadline = monotonic() + 2
                while not calls and monotonic() < deadline:
                    sleep(0.01)
                assert calls == ["showquota --json"]
                monitor.close()
                assert future.result(timeout=2).state == "stale"
                assert ssh.client.get_transport().is_active()
                assert "quota-proof.txt" in ssh.sftp.listdir("/")
                return
            if scenario == "cancel-during-channel-open":
                assert channel_open_entered.wait(timeout=2)
                assert len(delayed_channels) == 1
                monitor.close()
                release_channel_open.set()
                assert future.result(timeout=3).state == "stale"
                assert delayed_open_finished.is_set()
                assert calls == []
                assert len(opened_channels) == 1 and opened_channels[0].closed
                assert ssh.client.get_transport().is_active()
                assert "quota-proof.txt" in ssh.sftp.listdir("/")
                return
            result = future.result(timeout=6)
            elapsed = monotonic() - start
            if scenario in {
                "delayed-channel-open-timeout",
                "default-delayed-channel-open-timeout",
            }:
                assert calls == []
            else:
                assert calls == ["showquota --json"]
            if scenario == "ok":
                assert result.state == "ok" and result.used_bytes == 987654321
            elif scenario == "delayed-channel-open-timeout":
                assert result.state == "error" and result.error == "timeout"
                assert len(delayed_channels) == 1
                assert elapsed < 0.5
                assert delayed_open_finished.wait(timeout=1)
            elif scenario == "default-delayed-channel-open-timeout":
                assert result.state == "error" and result.error == "timeout"
                assert len(delayed_channels) == 1
                assert 1.5 <= elapsed < 2.8
                assert delayed_open_finished.wait(timeout=1)
            elif delayed_open:
                assert result.state == "ok" and result.used_bytes == 987654321
                assert len(delayed_channels) == 1
                assert elapsed >= 0.25 and elapsed < 1.5
            else:
                assert result.state == "error"
                assert result.used_bytes is None
                if scenario == "timeout":
                    assert result.error == "timeout" and elapsed < 0.5
                if scenario in {"stdout-limit", "stderr-limit"}:
                    assert result.error == "ValueError"
            assert not any("sensitive-fixture" in line for line in logs)
            assert ssh.client.get_transport().is_active()
            assert "quota-proof.txt" in ssh.sftp.listdir("/")
        finally:
            release_channel_open.set()
            monitor.close()
            ssh.close()
