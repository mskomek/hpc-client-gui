"""Real-wire quota monitor acceptance against the disposable SSH server.

The adapter is test-owned: production GUI scheduling is not exercised.
Only fixture quota responses are generated; no cluster is contacted.
"""
from pathlib import Path
from threading import Event, Thread

import pytest

from hpc_gui.services.quota_monitor import QuotaMonitor, build_production_quota_backend_registry
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo
from support.mock_ssh_server import (
    MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer, _MockShell, _ServerInterface,
)


@pytest.mark.integration
@pytest.mark.parametrize("scenario", ["success", "malformed", "command-failure", "no-consent",
                                      "unknown-backend", "disconnected", "no-subject", "rekey"])
def test_quota_monitor_over_real_ssh(tmp_path, monkeypatch, scenario):
    commands = []
    command_started, release_command, rekey_done = Event(), Event(), Event()
    rekey_errors = []
    fixture = (Path(__file__).parent / "fixtures/quota/nersc/showquota.json").read_text()
    original = _MockShell.respond

    def respond(shell, command):
        if command != "showquota --json":
            return original(shell, command)
        commands.append(command)
        if scenario == "rekey":
            command_started.set()
            if not release_command.wait(5):
                return 1, "", "fixture response release timed out"
        if scenario == "command-failure":
            return 1, "", "fixture failure"
        if scenario == "malformed":
            return 0, "not-json", ""
        return 0, fixture, ""

    monkeypatch.setattr(_MockShell, "respond", respond)
    if scenario == "rekey":
        original_exec = _ServerInterface.check_channel_exec_request

        def delayed_quota_exec(server, channel, command):
            decoded = command.decode("utf-8", errors="replace")
            if decoded != "showquota --json":
                return original_exec(server, channel, command)

            def send_quota_result():
                code, stdout, stderr = server.shell.respond(decoded)
                if stdout:
                    channel.send(stdout.encode("utf-8"))
                if stderr:
                    channel.send_stderr(stderr.encode("utf-8"))
                channel.send_exit_status(code)
                Thread(target=server._close_after, args=(channel,), daemon=True).start()

            Thread(target=send_quota_result, daemon=True).start()
            return True

        monkeypatch.setattr(_ServerInterface, "check_channel_exec_request", delayed_quota_exec)
    source = {"id": "scratch", "enabled": True, "consent": scenario != "no-consent",
              "backend_id": "unknown" if scenario == "unknown-backend" else "nersc-showquota-json",
              "command_template": "showquota --json", "scope": "user",
              "timeout_seconds": 3}
    with MockSSHServer(tmp_path) as server:
        ssh = SSHClientWrapper(SSHConnInfo(
            host="127.0.0.1", port=server.port, username=MOCK_USERNAME,
            password=MOCK_PASSWORD, known_hosts_path=str(tmp_path / "known_hosts"),
            allow_agent=False, look_for_keys=False,
            host_key_decision=lambda request: "once",
        ))

        def transport(command, timeout, limit, _cancel_event):
            rc, stdout, stderr = ssh.run(command, timeout_s=timeout, log_output=False)
            if rc == 124:
                raise TimeoutError("fixture deadline")
            if rc != 0:
                raise RuntimeError("quota command failed")
            if len(stdout.encode("utf-8")) > limit:
                raise ValueError("quota response too large")
            return stdout

        monitor = QuotaMonitor(build_production_quota_backend_registry(), transport)
        try:
            ssh.connect()
            future = monitor.refresh(
                source, connection_id="fixture-session", provider_id="nersc",
                subject="" if scenario == "no-subject" else MOCK_USERNAME,
                connected=scenario != "disconnected",
            )
            if scenario in {"no-consent", "unknown-backend", "disconnected", "no-subject"}:
                assert future is None
                assert commands == []
                return
            if scenario == "rekey":
                assert command_started.wait(3)
                transport = ssh.client.get_transport()
                assert transport is not None and transport.is_active()

                def force_rekey():
                    try:
                        transport.renegotiate_keys()
                    except Exception as exc:
                        rekey_errors.append(type(exc).__name__)
                    finally:
                        rekey_done.set()

                Thread(target=force_rekey, daemon=True).start()
                assert rekey_done.wait(5), "SSH rekey did not finish while quota channel was open"
                assert not rekey_errors
                release_command.set()
            result = future.result(timeout=8)
            assert commands == ["showquota --json"]
            if scenario in {"success", "rekey"}:
                assert result.state == "ok"
                assert result.used_bytes == 987654321
                assert result.soft_limit_bytes == 21990232555520
                assert result.used_files == 54321
                assert result.storage_id == "scratch"
            else:
                assert result.state == "error"
                assert result.used_bytes is None
        finally:
            monitor.close()
            ssh.close()
