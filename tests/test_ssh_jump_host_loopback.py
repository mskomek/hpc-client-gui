"""Real loopback regression for SSHClientWrapper's one-hop jump transport."""

from __future__ import annotations

import select
import socket
import threading
from pathlib import Path

import paramiko
import pytest

from hpc_gui.ssh.client import SSHClientWrapper
from hpc_gui.ssh.contracts import SSHConnInfo, SSHJumpInfo
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer


class _JumpServerInterface(paramiko.ServerInterface):
    def __init__(self, jump_server: "_LoopbackJumpServer") -> None:
        self.jump_server = jump_server
        self.destinations: list[tuple[str, int]] = []

    def get_allowed_auths(self, username: str) -> str:
        return "publickey"

    def check_auth_publickey(self, username: str, key: paramiko.PKey) -> int:
        expected = self.jump_server.authorized_key
        if (
            username == self.jump_server.username
            and key.asbytes() == expected.asbytes()
        ):
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_channel_direct_tcpip_request(
        self,
        chanid: int,
        origin: tuple[str, int],
        destination: tuple[str, int],
    ) -> int:
        self.destinations.append((str(destination[0]), int(destination[1])))
        expected = (self.jump_server.target_name, self.jump_server.target_port)
        if self.destinations[-1] != expected:
            self.jump_server.errors.append(
                AssertionError(f"unexpected forwarding destination: {destination!r}")
            )
            return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
        return paramiko.OPEN_SUCCEEDED


class _LoopbackJumpServer:
    """A disposable SSH bastion that forwards only to one loopback target."""

    def __init__(
        self,
        *,
        authorized_key: paramiko.PKey,
        target_name: str,
        target_port: int,
        username: str = "jump-test",
    ) -> None:
        self.authorized_key = authorized_key
        self.target_name = target_name
        self.target_port = target_port
        self.username = username
        self.host_key = paramiko.RSAKey.generate(2048)
        self.listener: socket.socket | None = None
        self.port = 0
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.lock = threading.Lock()
        self.transports: list[paramiko.Transport] = []
        self.forwarded_destinations: list[tuple[str, int]] = []
        self.errors: list[BaseException] = []

    def __enter__(self) -> "_LoopbackJumpServer":
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(5)
        self.listener.settimeout(0.1)
        self.port = int(self.listener.getsockname()[1])
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *_exc) -> None:
        self.stop_event.set()
        if self.listener is not None:
            self.listener.close()
        with self.lock:
            transports = tuple(self.transports)
        for transport in transports:
            transport.close()
        if self.thread is not None:
            self.thread.join(timeout=2)

    def _serve(self) -> None:
        assert self.listener is not None
        while not self.stop_event.is_set():
            try:
                client, _address = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(
                target=self._serve_client, args=(client,), daemon=True
            ).start()

    def _serve_client(self, client: socket.socket) -> None:
        transport = paramiko.Transport(client)
        with self.lock:
            self.transports.append(transport)
        interface = _JumpServerInterface(self)
        try:
            transport.add_server_key(self.host_key)
            transport.start_server(server=interface)
            while not self.stop_event.is_set() and transport.is_active():
                channel = transport.accept(timeout=0.1)
                if channel is None:
                    continue
                if not interface.destinations:
                    self.errors.append(
                        AssertionError("channel opened without forwarding request")
                    )
                    channel.close()
                    continue
                destination = interface.destinations[-1]
                with self.lock:
                    self.forwarded_destinations.append(destination)
                upstream = socket.create_connection(
                    ("127.0.0.1", self.target_port), timeout=3
                )
                try:
                    self._relay(channel, upstream)
                finally:
                    upstream.close()
                    channel.close()
        except (OSError, paramiko.SSHException) as exc:
            if not self.stop_event.is_set():
                self.errors.append(exc)
        finally:
            transport.close()

    def _relay(self, channel: paramiko.Channel, upstream: socket.socket) -> None:
        while not self.stop_event.is_set():
            try:
                readable, _writable, _exceptional = select.select(
                    [channel, upstream], [], [], 0.1
                )
            except (OSError, ValueError):
                return
            for source in readable:
                try:
                    data = source.recv(65536)
                except (OSError, paramiko.SSHException):
                    return
                if not data:
                    return
                destination = upstream if source is channel else channel
                try:
                    destination.sendall(data)
                except (OSError, paramiko.SSHException):
                    return


@pytest.mark.integration
def test_ssh_client_reaches_unresolvable_target_only_through_loopback_jump(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target_name = "target-only.invalid"
    target_root = tmp_path / "target"
    target_root.mkdir()
    proof = target_root / "jump-wire-proof.txt"
    proof.write_text("target reached through jump\n", encoding="utf-8")

    jump_key = paramiko.RSAKey.generate(2048)
    jump_key_path = tmp_path / "jump_id_rsa"
    jump_key.write_private_key_file(str(jump_key_path))
    monkeypatch.setattr(
        paramiko.SSHClient,
        "load_system_host_keys",
        lambda self, *_args: None,
    )
    host_key_roles: list[tuple[str, str]] = []
    known_hosts = tmp_path / "known_hosts"

    def record_host_key(request) -> str:
        host_key_roles.append((request.hostname, request.role))
        return "once"

    with MockSSHServer(target_root) as target:
        with _LoopbackJumpServer(
            authorized_key=jump_key,
            target_name=target_name,
            target_port=target.port,
        ) as jump:
            assert jump.port != target.port
            info = SSHConnInfo(
                host=target_name,
                port=target.port,
                username=MOCK_USERNAME,
                password=MOCK_PASSWORD,
                timeout=5,
                known_hosts_path=str(known_hosts),
                host_key_decision=record_host_key,
                allow_agent=False,
                look_for_keys=False,
                jump=SSHJumpInfo(
                    enabled=True,
                    host="127.0.0.1",
                    port=jump.port,
                    username=jump.username,
                    key_path=str(jump_key_path),
                    host_key_policy="accept-new",
                ),
            )
            wrapper = SSHClientWrapper(info)
            try:
                wrapper.connect()
                assert wrapper.client is not None
                transport = wrapper.client.get_transport()
                assert transport is not None and transport.is_authenticated()
                assert proof.name in wrapper.sftp.listdir("/")
                assert wrapper._jump_connection is not None
                assert jump.forwarded_destinations == [(target_name, target.port)]
                assert jump.errors == []
                assert set(host_key_roles) == {
                    (f"[127.0.0.1]:{jump.port}", "jump"),
                    (f"[{target_name}]:{target.port}", "target"),
                }
            finally:
                if wrapper is not None:
                    wrapper.close()
