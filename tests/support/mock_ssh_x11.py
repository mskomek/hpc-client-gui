"""X11 helpers for the disposable loopback SSH test server.

Imported by ``tests/support/mock_ssh_server.py`` with a few lines: the
server interface gains X11 request recording plus a refusal switch, and
tests can make the server open scripted X11 channels back to the client.
Real sockets stay on 127.0.0.1 inside the test process.
"""

from __future__ import annotations

import struct
import time

import paramiko


class MockSSHX11Mixin:
    """Records ``x11-req`` channel requests; optionally refuses them."""

    x11_refuse: bool = False

    def configure_x11(self) -> None:
        self.x11_requests: list[dict] = []

    # Paramiko calls this on the transport thread when the client sends
    # "x11-req" on its shell channel.
    def check_channel_x11_request(
        self,
        channel: paramiko.Channel,
        single_connection: bool,
        auth_protocol: str,
        auth_cookie: bytes,
        screen_number: int,
    ) -> bool:
        self.x11_requests.append(
            {
                "single_connection": single_connection,
                "protocol": auth_protocol,
                "cookie": auth_cookie,
                "screen_number": screen_number,
            }
        )
        return not self.x11_refuse


def wait_for_x11_request(server, timeout: float = 10.0) -> dict:
    """Block until the mock server records an ``x11-req`` from the client."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        interface = getattr(server, "server_interface", None)
        requests = getattr(interface, "x11_requests", None) if interface else None
        if requests:
            return requests[0]
        time.sleep(0.02)
    raise TimeoutError("mock server never received an x11-req")


def server_open_x11(server, setup_bytes: bytes, timeout: float = 10.0):
    """Open an X11 channel from the mock server and send a scripted setup."""
    deadline = time.monotonic() + timeout
    transport = None
    while time.monotonic() < deadline:
        transport = getattr(server, "server_transport", None)
        if transport is not None and transport.is_active():
            break
        time.sleep(0.02)
    if transport is None or not transport.is_active():
        raise TimeoutError("mock server transport not available for x11")
    channel = transport.open_x11_channel(("127.0.0.1", 0))
    channel.sendall(setup_bytes)
    return channel


def build_setup_request(
    auth_data: bytes,
    auth_name: bytes = b"MIT-MAGIC-COOKIE-1",
    order: str = "l",
) -> bytes:
    """Build a scripted X11 setup by hand (struct, not the production builder)."""
    auth_name = bytes(auth_name)
    auth_data = bytes(auth_data)
    if order == "B":
        endian, mark = ">", 0x42
    elif order == "l":
        endian, mark = "<", 0x6C
    else:
        raise ValueError(f"bad byte order: {order!r}")
    header = struct.pack(
        f"{endian}BBHHHHH",
        mark,
        0,
        11,
        0,
        len(auth_name),
        len(auth_data),
        0,
    )
    return (
        header
        + auth_name
        + bytes((-len(auth_name)) % 4)
        + auth_data
        + bytes((-len(auth_data)) % 4)
    )
