"""A Cancel click must abort a Paramiko handshake that is waiting on a banner."""

from __future__ import annotations

import socket
import threading
import time

from hpc_gui._wx_connection_worker import cancel_connect
from hpc_gui.wx_connection_model import WxConnectionModel, connect_profile


class _Status:
    def __init__(self) -> None:
        self.label = ""

    def SetLabel(self, value: str) -> None:
        self.label = value


def test_cancel_closes_only_active_ssh_transport_during_banner_wait(tmp_path):
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5)
    accepted = threading.Event()
    client_closed = threading.Event()
    received = bytearray()

    def hold_banner() -> None:
        try:
            peer, _address = listener.accept()
            accepted.set()
            peer.settimeout(0.2)
            with peer:
                while True:
                    try:
                        data = peer.recv(4096)
                    except socket.timeout:
                        continue
                    if not data:
                        client_closed.set()
                        return
                    received.extend(data)
        except OSError:
            return

    server = threading.Thread(target=hold_banner, daemon=True)
    server.start()
    model = WxConnectionModel()
    model.controller.begin_connect()
    errors: list[BaseException] = []
    profile = {
        "name": "cancel-fixture",
        "host": "127.0.0.1",
        "port": listener.getsockname()[1],
        "username": "fixture",
        "ssh_timeout": 30,
        "host_key_policy": "accept-new",
        "known_hosts_path": str(tmp_path / "known_hosts"),
    }

    def connect() -> None:
        try:
            connect_profile(profile, model)
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=connect, daemon=True)
    worker.start()
    try:
        assert accepted.wait(3)
        deadline = time.monotonic() + 3
        while b"SSH-2.0-" not in received and time.monotonic() < deadline:
            time.sleep(0.01)
        assert b"SSH-2.0-" in received

        cancelled_at = time.monotonic()
        cancel_connect(model, _Status(), lambda: None)

        assert client_closed.wait(2)
        worker.join(2)
        assert not worker.is_alive()
        assert time.monotonic() - cancelled_at < 2
        assert errors
        assert model.controller.state.value == "disconnected"
    finally:
        listener.close()
        worker.join(2)
        server.join(2)
