"""Unit tests for the X11 fake-cookie bridge (no network beyond loopback)."""

import socket
import struct
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from hpc_gui.ssh.x11_forwarding import X11Forwarder  # noqa: E402
from hpc_gui.ssh.x11_setup_codec import build_x11_setup, parse_x11_setup  # noqa: E402
from hpc_gui.ssh.x11_target import X11Target  # noqa: E402

AUTH_NAME = b"MIT-MAGIC-COOKIE-1"
REAL_COOKIE = bytes(range(16))
FIXED_FAKE = b"\xab" * 16

# Golden vectors: hand-computed setup packets (major 11, minor 0, 18-byte
# name, 16-byte data 00..0f, header length 48). Independent of the builder.
GOLDEN_B = bytes.fromhex(
    "4200000b0000001200100000"
    "4d49542d4d414749432d434f4f4b49452d31"
    "0000"
    "000102030405060708090a0b0c0d0e0f"
)
GOLDEN_L = bytes.fromhex(
    "6c000b000000120010000000"
    "4d49542d4d414749432d434f4f4b49452d31"
    "0000"
    "000102030405060708090a0b0c0d0e0f"
)


def _hand_setup(order, major, minor, name, data, extra=b""):
    """Build an incoming X11 setup by hand (struct, never the production builder)."""
    name = bytes(name)
    data = bytes(data)
    if order == "B":
        endian, mark = ">", 0x42
    else:
        endian, mark = "<", 0x6C
    header = struct.pack(
        f"{endian}BBHHHHH", mark, 0, major, minor, len(name), len(data), 0
    )
    return (
        header
        + name
        + bytes((-len(name)) % 4)
        + data
        + bytes((-len(data)) % 4)
        + bytes(extra)
    )


class FakeX11Channel:
    """Paramiko channel double with controllable recv chunking."""

    def __init__(self, incoming: bytes = b"", chunk_size: int | None = None):
        self._incoming = bytearray(incoming)
        self._chunk_size = chunk_size
        self._lock = threading.Lock()
        self.sent = bytearray()
        self.closed = False
        self.timeout = None

    def settimeout(self, value):
        self.timeout = value

    def feed(self, data: bytes):
        with self._lock:
            self._incoming += data

    def recv(self, count: int) -> bytes:
        with self._lock:
            if self.closed:
                return b""
            if not self._incoming:
                raise socket.timeout("no data")
            limit = len(self._incoming)
            if self._chunk_size is not None:
                limit = min(limit, self._chunk_size)
            take = max(1, min(count, limit))
            out = bytes(self._incoming[:take])
            del self._incoming[:take]
            return out

    def send(self, data: bytes) -> int:
        with self._lock:
            self.sent += data
            return len(data)

    def sendall(self, data: bytes) -> None:
        with self._lock:
            self.sent += bytes(data)

    def close(self) -> None:
        self.closed = True


def _target(cookie=REAL_COOKIE) -> X11Target:
    return X11Target(kind="tcp", host="127.0.0.1", port=6001, cookie=cookie)


def _make_forwarder(target_provider, **kwargs) -> X11Forwarder:
    forwarder = X11Forwarder(target_provider, **kwargs)
    # Force distinct fake vs real cookies (deterministic, no collision luck).
    forwarder._fake_cookie = bytes(FIXED_FAKE)  # noqa: SLF001
    assert forwarder._fake_cookie != REAL_COOKIE
    assert forwarder.fake_cookie_hex.encode("ascii") != REAL_COOKIE
    return forwarder


def _run_bridge(forwarder, channel, timeout=5.0):
    forwarder.handle(channel, ("127.0.0.1", 0))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if channel.closed:
            return
        time.sleep(0.01)


def _read_setup(sock: socket.socket, timeout=5.0) -> bytes:
    sock.settimeout(timeout)
    received = bytearray()
    while len(received) < 12:
        chunk = sock.recv(12 - len(received))
        if not chunk:
            raise EOFError("x server end closed")
        received += chunk
    prefix = bytes(received)
    endian = "big" if prefix[0:1] == b"B" else "little"
    name_len = int.from_bytes(prefix[6:8], endian)
    data_len = int.from_bytes(prefix[8:10], endian)
    header_len = 12 + name_len + (-name_len) % 4 + data_len + (-data_len) % 4
    while len(received) < header_len:
        chunk = sock.recv(header_len - len(received))
        if not chunk:
            raise EOFError("x server end closed")
        received += chunk
    return bytes(received)


def _bridge_with_pair(forwarder, incoming, chunk_size=None):
    """Run one bridge against a socketpair; return (channel, x_end)."""
    channel = FakeX11Channel(incoming, chunk_size)
    local, x_end = socket.socketpair()
    forwarder._connect = lambda _target: local  # noqa: SLF001 - test double
    forwarder.handle(channel, ("127.0.0.1", 0))
    return channel, x_end


@pytest.mark.unit
class TestGoldenVectors:
    def test_golden_big_endian_parses(self):
        order, major, minor, name, data, header_len = parse_x11_setup(GOLDEN_B)
        assert (order, major, minor, name, data, header_len) == (
            "B",
            11,
            0,
            AUTH_NAME,
            REAL_COOKIE,
            48,
        )

    def test_golden_little_endian_parses(self):
        order, major, minor, name, data, header_len = parse_x11_setup(GOLDEN_L)
        assert (order, major, minor, name, data, header_len) == (
            "l",
            11,
            0,
            AUTH_NAME,
            REAL_COOKIE,
            48,
        )

    def test_builder_matches_golden_vectors(self):
        assert build_x11_setup("B", 11, 0, AUTH_NAME, REAL_COOKIE) == GOLDEN_B
        assert build_x11_setup("l", 11, 0, AUTH_NAME, REAL_COOKIE) == GOLDEN_L

    @pytest.mark.parametrize("order", ["B", "l"])
    def test_hand_rolled_matches_builder_for_orders(self, order):
        assert _hand_setup(order, 11, 0, AUTH_NAME, REAL_COOKIE) == build_x11_setup(
            order, 11, 0, AUTH_NAME, REAL_COOKIE
        )


@pytest.mark.unit
class TestSetupCodec:
    @pytest.mark.parametrize("order", ["B", "l"])
    def test_rewrite_roundtrip_both_byte_orders(self, order):
        forwarder = _make_forwarder(lambda: _target())
        try:
            setup = _hand_setup(order, 11, 0, AUTH_NAME, bytes(forwarder._fake_cookie))  # noqa: SLF001
            channel, x_end = _bridge_with_pair(forwarder, setup)
            try:
                rewritten = _read_setup(x_end)
                parsed = parse_x11_setup(rewritten)
                assert (parsed[0], parsed[1], parsed[2]) == (order, 11, 0)
                assert parsed[3] == AUTH_NAME
                assert parsed[4] == REAL_COOKIE
                assert parsed[5] == len(rewritten)
                assert forwarder._fake_cookie not in rewritten  # noqa: SLF001
                assert rewritten == build_x11_setup(order, 11, 0, AUTH_NAME, REAL_COOKIE)
            finally:
                x_end.close()
        finally:
            forwarder.close()

    @pytest.mark.parametrize("order", ["B", "l"])
    def test_every_recv_boundary_rewrites_identically(self, order):
        fake = bytes(FIXED_FAKE)
        expected = build_x11_setup(order, 11, 0, AUTH_NAME, REAL_COOKIE)
        incoming = _hand_setup(order, 11, 0, AUTH_NAME, fake)
        for chunk_size in range(1, len(incoming) + 1):
            forwarder = _make_forwarder(lambda: _target())
            try:
                channel, x_end = _bridge_with_pair(forwarder, incoming, chunk_size)
                try:
                    assert _read_setup(x_end) == expected
                finally:
                    x_end.close()
                    channel.close()
            finally:
                forwarder.close()

    def test_pipelined_bytes_after_header_reach_x_server(self):
        forwarder = _make_forwarder(lambda: _target())
        try:
            pipelined = b"PIPELINED-AFTER-SETUP"
            setup = _hand_setup("l", 11, 0, AUTH_NAME, bytes(forwarder._fake_cookie))  # noqa: SLF001
            channel, x_end = _bridge_with_pair(forwarder, setup + pipelined)
            try:
                rewritten = _read_setup(x_end)
                assert parse_x11_setup(rewritten)[4] == REAL_COOKIE
                x_end.settimeout(5.0)
                tail = b""
                deadline = time.monotonic() + 5.0
                while len(tail) < len(pipelined) and time.monotonic() < deadline:
                    chunk = x_end.recv(len(pipelined) - len(tail))
                    if chunk:
                        tail += chunk
                assert tail == pipelined
            finally:
                x_end.close()
        finally:
            forwarder.close()

    def test_hex_ascii_cookie_is_rejected(self):
        connected = []
        forwarder = _make_forwarder(
            lambda: _target(), connect=lambda _t: connected.append(_t)
        )
        try:
            hex_cookie = forwarder.fake_cookie_hex.encode("ascii")
            assert len(hex_cookie) == 32
            channel = FakeX11Channel(_hand_setup("B", 11, 0, AUTH_NAME, hex_cookie))
            _run_bridge(forwarder, channel)
            assert channel.closed
            assert connected == []
        finally:
            forwarder.close()

    def test_bad_byte_order_fails_fast(self):
        forwarder = _make_forwarder(lambda: _target(), setup_timeout=10.0)
        try:
            channel = FakeX11Channel(b"X" + bytes(47))
            started = time.monotonic()
            _run_bridge(forwarder, channel, timeout=5.0)
            elapsed = time.monotonic() - started
            assert channel.closed
            assert elapsed < 5.0
        finally:
            forwarder.close()

    def test_close_during_setup_stops_worker(self):
        forwarder = _make_forwarder(lambda: _target(), setup_timeout=10.0)
        try:
            channel = FakeX11Channel(b"")  # starves: recv always raises timeout
            forwarder.handle(channel, ("127.0.0.1", 0))
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline and forwarder._active_count < 1:  # noqa: SLF001
                time.sleep(0.01)
            assert forwarder._active_count == 1  # noqa: SLF001
            forwarder.close()
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline and forwarder._active_count > 0:  # noqa: SLF001
                time.sleep(0.01)
            assert forwarder._active_count == 0  # noqa: SLF001
            assert channel.closed
        finally:
            forwarder.close()


@pytest.mark.unit
class TestBridgeRejection:
    def test_wrong_cookie_closes_without_connecting(self):
        connected = []
        logs: list[str] = []
        forwarder = _make_forwarder(
            lambda: _target(),
            log=logs.append,
            connect=lambda _t: connected.append(_t),
        )
        try:
            setup = _hand_setup("l", 11, 0, AUTH_NAME, b"\x00" * 16)
            channel = FakeX11Channel(setup)
            _run_bridge(forwarder, channel)
            assert channel.closed
            assert connected == []
        finally:
            forwarder.close()

    def test_wrong_protocol_closes_without_connecting(self):
        connected = []
        forwarder = _make_forwarder(
            lambda: _target(), connect=lambda _t: connected.append(_t)
        )
        try:
            setup = _hand_setup("l", 11, 0, b"XDM-AUTHORIZATION-1", bytes(forwarder._fake_cookie))  # noqa: SLF001
            channel = FakeX11Channel(setup)
            _run_bridge(forwarder, channel)
            assert channel.closed
            assert connected == []
        finally:
            forwarder.close()

    def test_garbage_byte_order_closes_without_connecting(self):
        connected = []
        forwarder = _make_forwarder(
            lambda: _target(), connect=lambda _t: connected.append(_t)
        )
        try:
            channel = FakeX11Channel(b"X" + bytes(47))
            _run_bridge(forwarder, channel)
            assert channel.closed
            assert connected == []
        finally:
            forwarder.close()

    def test_missing_target_closes_channel_cleanly(self):
        connected = []
        forwarder = _make_forwarder(
            lambda: None, connect=lambda _t: connected.append(_t)
        )
        try:
            channel = FakeX11Channel(b"")
            _run_bridge(forwarder, channel)
            assert channel.closed
            assert connected == []
        finally:
            forwarder.close()

    def test_target_without_cookie_fail_closed_no_connect(self):
        connected = []
        bare = X11Target(kind="tcp", host="127.0.0.1", port=6001, cookie=None)
        forwarder = _make_forwarder(
            lambda: bare, connect=lambda _t: connected.append(_t)
        )
        try:
            setup = _hand_setup("l", 11, 0, AUTH_NAME, bytes(forwarder._fake_cookie))  # noqa: SLF001
            channel = FakeX11Channel(setup)
            _run_bridge(forwarder, channel)
            assert channel.closed
            assert connected == []
        finally:
            forwarder.close()

    def test_target_lookup_failure_closes_channel_cleanly(self):
        def _boom():
            raise RuntimeError("DISPLAY vanished")

        forwarder = _make_forwarder(_boom)
        try:
            channel = FakeX11Channel(b"")
            _run_bridge(forwarder, channel)
            assert channel.closed
        finally:
            forwarder.close()


@pytest.mark.unit
class TestBridgeHygiene:
    def test_bridge_limit_closes_extra_channels(self):
        forwarder = _make_forwarder(lambda: _target(), max_bridges=1, setup_timeout=5.0)
        try:
            first = FakeX11Channel(b"")  # starves: worker stays busy, bridge occupied
            forwarder.handle(first, ("127.0.0.1", 0))
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline and forwarder._active_count < 1:  # noqa: SLF001
                time.sleep(0.01)
            second = FakeX11Channel(b"")
            forwarder.handle(second, ("127.0.0.1", 0))
            assert second.closed
            assert not first.closed  # the occupying bridge is untouched
        finally:
            forwarder.close()

    def test_cookies_never_reach_logs(self):
        logs: list[str] = []
        real_hex = REAL_COOKIE.hex()
        forwarder = _make_forwarder(lambda: _target(), log=logs.append)
        try:
            fake_hex = forwarder.fake_cookie_hex
            good = _hand_setup("l", 11, 0, AUTH_NAME, bytes.fromhex(fake_hex))
            channel, x_end = _bridge_with_pair(forwarder, good)
            try:
                _read_setup(x_end)
            finally:
                x_end.close()
            bad = FakeX11Channel(_hand_setup("l", 11, 0, AUTH_NAME, b"\x99" * 16))
            _run_bridge(forwarder, bad)
            joined = "\n".join(logs)
            assert fake_hex not in joined
            assert real_hex not in joined
        finally:
            forwarder.close()

    def test_close_is_idempotent(self):
        forwarder = _make_forwarder(lambda: _target())
        forwarder.close()
        forwarder.close()
        channel = FakeX11Channel(b"")
        forwarder.handle(channel, ("127.0.0.1", 0))
        assert channel.closed


@pytest.mark.unit
class TestBridgeLifetime:
    def test_bridge_stays_open_past_the_join_timeout(self, monkeypatch):
        """An X program must keep working long after it started (xclock regression)."""
        import hpc_gui.ssh.x11_forwarding as fwd

        monkeypatch.setattr(fwd, "_PUMP_JOIN_TIMEOUT_SECONDS", 0.2)
        forwarder = _make_forwarder(lambda: _target())
        try:
            setup = _hand_setup("l", 11, 0, AUTH_NAME, bytes(forwarder._fake_cookie))  # noqa: SLF001
            channel, x_end = _bridge_with_pair(forwarder, setup)
            try:
                _read_setup(x_end)
                time.sleep(1.0)  # five times the (patched) join timeout
                assert not channel.closed
                channel.feed(b"LATE-REQUEST")
                x_end.settimeout(5.0)
                got = b""
                deadline = time.monotonic() + 5.0
                while len(got) < 12 and time.monotonic() < deadline:
                    got += x_end.recv(12 - len(got))
                assert got == b"LATE-REQUEST"
                x_end.sendall(b"LATE-REPLY")
                deadline = time.monotonic() + 5.0
                while b"LATE-REPLY" not in bytes(channel.sent) and time.monotonic() < deadline:
                    time.sleep(0.01)
                assert b"LATE-REPLY" in bytes(channel.sent)
            finally:
                x_end.close()
        finally:
            forwarder.close()

    def test_bridge_ends_when_the_x_server_closes(self):
        forwarder = _make_forwarder(lambda: _target())
        try:
            setup = _hand_setup("l", 11, 0, AUTH_NAME, bytes(forwarder._fake_cookie))  # noqa: SLF001
            channel, x_end = _bridge_with_pair(forwarder, setup)
            _read_setup(x_end)
            x_end.close()
            deadline = time.monotonic() + 5.0
            while not channel.closed and time.monotonic() < deadline:
                time.sleep(0.01)
            assert channel.closed
        finally:
            forwarder.close()
