"""Shared metadata SFTP client must tolerate concurrent transfer workers.

Regression: two parallel downloads called ``stat`` on the shared SFTP client
at the same time; Paramiko dropped one response and both workers waited
forever in ``_read_response`` (rows stuck in "preparing").
"""

from __future__ import annotations

import threading

from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer
from hpc_gui.services.files_ssh import SSHFilesBackend
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo
from hpc_gui.ssh.sftp_channels import _SFTP_TRANSFER_TIMEOUT_SECONDS, serialize_shared_sftp


class _FakeChannel:
    def __init__(self):
        self.timeout = None

    def settimeout(self, value):
        self.timeout = value


class _FakeSFTP:
    def __init__(self):
        self.channel = _FakeChannel()
        self.active = 0
        self.max_active = 0
        self._guard = threading.Lock()
        self.entered = threading.Event()
        self.release = threading.Event()

    def get_channel(self):
        return self.channel

    def _request(self, *_args):
        with self._guard:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        self.entered.set()
        self.release.wait(5)
        with self._guard:
            self.active -= 1
        return "ok"


def test_serialized_requests_never_overlap_and_are_bounded():
    sftp = _FakeSFTP()
    assert serialize_shared_sftp(sftp) is sftp
    assert serialize_shared_sftp(sftp) is sftp  # idempotent: no double wrapping
    assert sftp.channel.timeout == _SFTP_TRANSFER_TIMEOUT_SECONDS
    results = []
    workers = [threading.Thread(target=lambda: results.append(sftp._request("stat"))) for _ in range(3)]
    for worker in workers:
        worker.start()
    assert sftp.entered.wait(5)
    sftp.release.set()
    for worker in workers:
        worker.join(10)
        assert not worker.is_alive()
    assert results == ["ok", "ok", "ok"]
    assert sftp.max_active == 1


def test_parallel_stat_on_shared_client_completes(tmp_path):
    remote = tmp_path / "remote"
    remote.mkdir()
    names = [f"f{i}.txt" for i in range(6)]
    for name in names:
        (remote / name).write_bytes(b"x" * 824)
    with MockSSHServer(tmp_path) as server:
        ssh = SSHClientWrapper()
        ssh.connect(SSHConnInfo(
            host="127.0.0.1", port=server.port, username=MOCK_USERNAME,
            password=MOCK_PASSWORD, host_key_policy="accept-new",
            known_hosts_path=str(tmp_path / "known_hosts"),
        ))
        try:
            backend = SSHFilesBackend(ssh)
            errors: list[BaseException] = []
            sizes: list[int] = []

            def worker():
                try:
                    for _ in range(25):
                        for name in names:
                            # Server-root-relative path: works on Windows and Linux.
                            sizes.append(backend.stat(f"/remote/{name}")[0])
                except BaseException as exc:  # pragma: no cover - surfaced below
                    errors.append(exc)

            # Daemon threads: without the fix they deadlock, and the test must
            # fail with the assertion below instead of hanging the run.
            threads = [threading.Thread(target=worker, daemon=True) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(60)
            assert not any(thread.is_alive() for thread in threads), "shared SFTP stat deadlocked"
            assert errors == []
            assert sizes == [824] * (4 * 25 * len(names))
        finally:
            ssh.close()
