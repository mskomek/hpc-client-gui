"""End-to-end X11 forwarding over the real SSH wire.

A disposable loopback SSH server plus a fake local X server (a 127.0.0.1
TCP listener in the test process) prove the whole path: the wrapper opens
the shell with ``request_x11``, the server opens an X11 channel carrying a
scripted setup request with the fake cookie, and the fake X server receives
the *real* cookie with bytes flowing both ways. A second scenario refuses
``x11-req`` and still gets a working shell with status ``refused``. A third
proves fail-closed: no cookie gives a plain shell with ``no_local_cookie``
and no X11 bytes reach the fake X server.
"""

import os
import socket
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo  # noqa: E402
from hpc_gui.ssh.x11_target import X11Target  # noqa: E402
from support.mock_ssh_server import (  # noqa: E402
    MOCK_PASSWORD,
    MOCK_USERNAME,
    MockSSHServer,
)
from support.mock_ssh_x11 import (  # noqa: E402
    build_setup_request,
    server_open_x11,
    wait_for_x11_request,
)

REAL_COOKIE = bytes(range(16))
AUTH_NAME = b"MIT-MAGIC-COOKIE-1"


class FakeXServer:
    """A scripted local X server: records the setup, then echoes payload."""

    def __init__(self) -> None:
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.port = int(self.listener.getsockname()[1])
        self.conn: socket.socket | None = None
        self.auth_name: bytes | None = None
        self.auth_data: bytes | None = None

    def accept(self, timeout: float = 10.0) -> None:
        self.listener.settimeout(timeout)
        self.conn, _peer = self.listener.accept()
        self.conn.settimeout(timeout)

    def _recv_exactly(self, count: int) -> bytes:
        assert self.conn is not None
        received = bytearray()
        while len(received) < count:
            chunk = self.conn.recv(count - len(received))
            if not chunk:
                raise EOFError("x11 bridge closed the connection")
            received += chunk
        return bytes(received)

    def read_setup(self, timeout: float = 10.0) -> None:
        assert self.conn is not None
        self.conn.settimeout(timeout)
        prefix = self._recv_exactly(12)
        endian = "big" if prefix[0:1] == b"B" else "little"
        name_len = int.from_bytes(prefix[6:8], endian)
        data_len = int.from_bytes(prefix[8:10], endian)
        rest = self._recv_exactly(name_len + (-name_len) % 4 + data_len + (-data_len) % 4)
        self.auth_name = bytes(rest[:name_len])
        data_start = name_len + (-name_len) % 4
        self.auth_data = bytes(rest[data_start : data_start + data_len])

    def close(self) -> None:
        for sock in (self.conn, self.listener):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        self.conn = None


def _connect(known_hosts_path, server, target):
    info = SSHConnInfo(
        host="127.0.0.1",
        port=server.port,
        username=MOCK_USERNAME,
        password=MOCK_PASSWORD,
        timeout=10,
        known_hosts_path=str(known_hosts_path),
        allow_agent=False,
        look_for_keys=False,
        x11_forwarding=True,
        x11_trusted=True,
    )
    wrapper = SSHClientWrapper(info)
    wrapper.x11.set_target_provider(lambda: target)
    wrapper.connect(shell_size=(96, 31))
    return wrapper


def _wait_for(predicate, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


@pytest.mark.integration
class TestX11EndToEnd:
    def test_fake_cookie_in_real_cookie_out_with_two_way_flow(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DISPLAY", ":99")
        root = tmp_path / "remote"
        root.mkdir()
        x_server = FakeXServer()
        try:
            target = X11Target(
                kind="tcp", host="127.0.0.1", port=x_server.port,
                cookie=REAL_COOKIE, display_name=":99",
            )
            with MockSSHServer(root) as server:
                wrapper = _connect(tmp_path / "known_hosts", server, target)
                try:
                    assert wrapper.x11.status.state == "ok_trusted", wrapper.x11.status.reason
                    request = wait_for_x11_request(server)
                    assert request["protocol"] == "MIT-MAGIC-COOKIE-1"
                    fake_cookie = bytes.fromhex(request["cookie"].decode("ascii"))
                    assert len(fake_cookie) == 16
                    # Forced distinct: fixed real cookie vs random fake cookie.
                    assert fake_cookie != REAL_COOKIE

                    x_channel = server_open_x11(
                        server, build_setup_request(fake_cookie)
                    )
                    x_channel.settimeout(10.0)
                    x_server.accept()
                    x_server.read_setup()
                    assert x_server.auth_name == AUTH_NAME
                    assert x_server.auth_data == REAL_COOKIE

                    x_channel.sendall(b"ping-from-remote")
                    assert x_server._recv_exactly(16) == b"ping-from-remote"
                    assert x_server.conn is not None
                    x_server.conn.sendall(b"pong-from-local")
                    assert _wait_for(lambda: x_channel.recv_ready(), timeout=10.0)
                    assert x_channel.recv(64) == b"pong-from-local"
                finally:
                    wrapper.close()
        finally:
            x_server.close()

    def test_refused_x11_still_gives_a_working_shell(self, tmp_path):
        root = tmp_path / "remote"
        root.mkdir()
        output: list[str] = []
        target = X11Target(kind="tcp", host="127.0.0.1", port=5999, cookie=os.urandom(16))
        with MockSSHServer(root, x11_refuse=True) as server:
            info = SSHConnInfo(
                host="127.0.0.1",
                port=server.port,
                username=MOCK_USERNAME,
                password=MOCK_PASSWORD,
                timeout=10,
                known_hosts_path=str(tmp_path / "known_hosts"),
                allow_agent=False,
                look_for_keys=False,
                x11_forwarding=True,
                x11_trusted=True,
            )
            wrapper = SSHClientWrapper(info, shell_output_cb=output.append)
            try:
                wrapper.x11.set_target_provider(lambda: target)
                wrapper.connect(shell_size=(96, 31))
                assert wrapper.x11.status.state == "refused", wrapper.x11.status
                assert wrapper.x11.status.reason
                request = wait_for_x11_request(server)
                assert request["protocol"] == "MIT-MAGIC-COOKIE-1"
                wrapper.activate_shell_output()
                assert wrapper.send_shell_input("echo X11-REFUSED-OK\r")
                assert _wait_for(
                    lambda: "X11-REFUSED-OK" in "".join(output), timeout=10.0
                ), "".join(output)[-500:]
            finally:
                wrapper.close()

    def test_fail_closed_no_cookie_gives_plain_shell(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DISPLAY", ":99")
        root = tmp_path / "remote"
        root.mkdir()
        output: list[str] = []
        x_server = FakeXServer()
        try:
            with MockSSHServer(root) as server:
                info = SSHConnInfo(
                    host="127.0.0.1",
                    port=server.port,
                    username=MOCK_USERNAME,
                    password=MOCK_PASSWORD,
                    timeout=10,
                    known_hosts_path=str(tmp_path / "known_hosts"),
                    allow_agent=False,
                    look_for_keys=False,
                    x11_forwarding=True,
                    x11_trusted=True,
                )
                wrapper = SSHClientWrapper(info, shell_output_cb=output.append)
                try:
                    # No usable target (cookie lookup failed): fail closed.
                    wrapper.x11.set_target_provider(lambda: None)
                    wrapper.connect(shell_size=(96, 31))
                    assert wrapper.x11.status.state == "no_local_cookie"
                    assert server.server_interface is not None
                    assert server.server_interface.x11_requests == []
                    wrapper.activate_shell_output()
                    assert wrapper.send_shell_input("echo FAIL-CLOSED-OK\r")
                    assert _wait_for(
                        lambda: "FAIL-CLOSED-OK" in "".join(output), timeout=10.0
                    )
                    # No X11 bytes reached the fake X server.
                    x_server.listener.settimeout(1.0)
                    try:
                        conn, _peer = x_server.listener.accept()
                    except socket.timeout:
                        pass
                    else:
                        conn.close()
                        raise AssertionError("x11 bytes reached the X server")
                finally:
                    wrapper.close()
        finally:
            x_server.close()

    def test_x11_off_by_default_without_forwarding(self, tmp_path):
        root = tmp_path / "remote"
        root.mkdir()
        with MockSSHServer(root) as server:
            info = SSHConnInfo(
                host="127.0.0.1",
                port=server.port,
                username=MOCK_USERNAME,
                password=MOCK_PASSWORD,
                timeout=10,
                known_hosts_path=str(tmp_path / "known_hosts"),
                allow_agent=False,
                look_for_keys=False,
            )
            wrapper = SSHClientWrapper(info)
            try:
                wrapper.connect(shell_size=(96, 31))
                assert wrapper.x11.status.state == "off"
                assert server.server_interface is not None
                assert server.server_interface.x11_requests == []
            finally:
                wrapper.close()
