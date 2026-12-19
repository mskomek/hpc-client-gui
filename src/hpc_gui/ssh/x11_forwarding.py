"""Paramiko-side X11 forwarding: fake-cookie bridge to a local X server.

No wx imports; every blocking call runs off the GUI thread. The pattern
mirrors ``ssh -X``: the shell channel requests X11 with a random fake
cookie, and each X11 channel the server opens is bridged to the local X
server with the auth data replaced by the real cookie. The remote host never
sees the real cookie, and cookie values are never written to any log.

Fail closed: a target without a real cookie is never used; the bridge never
sends empty auth.
"""

from __future__ import annotations

import hmac
import secrets
import socket
import threading
import time
import weakref
from typing import Callable, NamedTuple

from hpc_gui.ssh.x11_setup_codec import (
    _BIG_ENDIAN_MARK,
    _LITTLE_ENDIAN_MARK,
    _MAX_AUTH_FIELD_BYTES,
    build_x11_setup,
    parse_x11_setup,
)
from hpc_gui.ssh.x11_target import X11Target

_AUTH_NAME = b"MIT-MAGIC-COOKIE-1"
_SETUP_TIMEOUT_SECONDS = 10.0
_BRIDGE_IO_TIMEOUT_SECONDS = 2.0
_PUMP_JOIN_TIMEOUT_SECONDS = 5.0
_PUMP_POLL_SECONDS = 0.25
_CLOSE_JOIN_TIMEOUT_SECONDS = 2.0

_forwarder_registry_lock = threading.Lock()
_live_forwarders: "weakref.WeakSet[X11Forwarder]" = weakref.WeakSet()


def active_forwarder_count() -> int:
    """Live X11 forwarders (production clipboard-restart guard)."""
    with _forwarder_registry_lock:
        return len(_live_forwarders)


class X11Status(NamedTuple):
    """Outcome of the X11 handshake for one shell session."""

    state: str  # "off" | "ok" | "refused" | "no_local_server" | "no_local_cookie"
    reason: str = ""


def _default_connect(target: X11Target, timeout: float = 5.0) -> socket.socket:
    if target.kind == "unix":
        if not hasattr(socket, "AF_UNIX"):
            raise OSError("local Unix-socket X server not supported on this platform")
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            sock.connect(target.path)
        except Exception:
            sock.close()
            raise
        return sock
    sock = socket.create_connection((target.host, target.port), timeout=timeout)
    sock.settimeout(timeout)
    return sock


def _recv_exactly(channel, count: int, deadline: float, stop) -> bytes:
    """Read exactly ``count`` bytes; the setup may arrive in pieces."""
    received = bytearray()
    while len(received) < count:
        if stop is not None and stop.is_set():
            raise EOFError("x11 forwarder closed during setup")
        if time.monotonic() > deadline:
            raise TimeoutError("timed out reading x11 setup")
        try:
            chunk = channel.recv(count - len(received))
        except socket.timeout:
            continue
        if not chunk:
            raise EOFError("x11 channel closed during setup")
        received += chunk
    return bytes(received)


def _send_to_channel(channel, data: bytes) -> None:
    """Send all bytes over a paramiko channel (``send`` loop, no sendall)."""
    send = getattr(channel, "send", None)
    if callable(send):
        view = bytes(data)
        while view:
            sent = send(view)
            if not sent:
                raise OSError("x11 channel closed during send")
            view = view[sent:]
        return
    sendall = getattr(channel, "sendall", None)
    if callable(sendall):
        sendall(data)
        return
    raise OSError("x11 channel has no send method")


class X11Forwarder:
    """Bridges server-opened X11 channels to the local X server.

    ``target_provider`` is called lazily inside each bridge worker, so a
    missing local server closes that channel cleanly instead of failing
    the shell. ``connect`` is an injectable ``(target) -> socket`` used by
    tests to stand in for the real X server.
    """

    def __init__(
        self,
        target_provider: Callable[[], X11Target | None],
        log: Callable[[str], None] | None = None,
        connect: Callable[[X11Target], socket.socket] | None = None,
        max_bridges: int = 64,
        setup_timeout: float = _SETUP_TIMEOUT_SECONDS,
    ) -> None:
        self._target_provider = target_provider
        self._log = log or (lambda _message: None)
        self._connect = connect or _default_connect
        self._max_bridges = max(1, int(max_bridges))
        self._setup_timeout = max(0.1, float(setup_timeout))
        self._fake_cookie = secrets.token_bytes(16)
        self._guard = threading.Lock()
        self._bridges: list[list] = []
        self._threads: list[threading.Thread] = []
        self._active_count = 0
        self._closed = False
        self._stop = threading.Event()
        with _forwarder_registry_lock:
            _live_forwarders.add(self)

    @property
    def fake_cookie_hex(self) -> str:
        """Hex form offered to the server; the real cookie stays local."""
        return self._fake_cookie.hex()

    def _note(self, message: str) -> None:
        try:
            self._log(message)
        except Exception:
            pass

    def handle(self, channel, origin) -> None:
        """Paramiko x11 handler: return fast, bridge on a worker thread."""
        with self._guard:
            overwhelmed = (
                self._closed
                or self._stop.is_set()
                or self._active_count >= self._max_bridges
            )
            if not overwhelmed:
                self._active_count += 1
        if overwhelmed:
            self._note("SSH: X11 bridge limit reached; closing extra channel")
            try:
                channel.close()
            except Exception:
                pass
            return
        worker = threading.Thread(
            target=self._bridge,
            args=(channel,),
            name="hpc-gui-x11-bridge",
            daemon=True,
        )
        try:
            worker.start()
        except Exception:
            with self._guard:
                self._active_count -= 1
            try:
                channel.close()
            except Exception:
                pass
            return
        with self._guard:
            self._threads.append(worker)

    def _cookie_ok(self, auth_data: bytes) -> bool:
        if not isinstance(auth_data, (bytes, bytearray)):
            return False
        return hmac.compare_digest(bytes(auth_data), self._fake_cookie)

    def _bridge(self, channel) -> None:
        sock: socket.socket | None = None
        self._register(channel, None)
        try:
            if self._stop.is_set():
                return
            try:
                target = self._target_provider()
            except Exception as exc:
                self._note(f"SSH: X11 target lookup failed ({exc.__class__.__name__})")
                return
            if target is None or not getattr(target, "cookie", None):
                self._note("SSH: no local X cookie; closing X11 channel")
                return
            if self._stop.is_set():
                return
            try:
                order, major, minor, name, data, _hlen = self._read_setup(channel)
            except Exception as exc:
                self._note(f"SSH: unreadable X11 setup ({exc.__class__.__name__})")
                return
            if name != _AUTH_NAME or not self._cookie_ok(data):
                self._note("SSH: X11 auth rejected (protocol or cookie mismatch)")
                return
            if self._stop.is_set():
                return
            try:
                sock = self._connect(target)
            except Exception as exc:
                self._note(f"SSH: local X server unreachable ({exc.__class__.__name__})")
                return
            self._update_sock(channel, sock)
            replacement = build_x11_setup(order, major, minor, _AUTH_NAME, target.cookie)
            try:
                sock.sendall(replacement)
            except (OSError, EOFError):
                return
            if self._stop.is_set():
                return
            self._pump(channel, sock)
        finally:
            self._unregister(channel)
            try:
                channel.close()
            except Exception:
                pass
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
            with self._guard:
                self._active_count -= 1
                current = threading.current_thread()
                self._threads = [t for t in self._threads if t is not current]

    def _read_setup(self, channel) -> tuple[str, int, int, bytes, bytes, int]:
        try:
            channel.settimeout(_BRIDGE_IO_TIMEOUT_SECONDS)
        except Exception:
            pass
        deadline = time.monotonic() + self._setup_timeout
        prefix = _recv_exactly(channel, 12, deadline, self._stop)
        mark = prefix[0]
        if mark != _BIG_ENDIAN_MARK and mark != _LITTLE_ENDIAN_MARK:
            raise ValueError(f"bad x11 byte order: {mark:#x}")
        order = "B" if mark == _BIG_ENDIAN_MARK else "l"
        endian = "big" if order == "B" else "little"
        name_len = int.from_bytes(prefix[6:8], endian)
        data_len = int.from_bytes(prefix[8:10], endian)
        if name_len > _MAX_AUTH_FIELD_BYTES or data_len > _MAX_AUTH_FIELD_BYTES:
            raise ValueError("x11 auth field implausibly large")
        rest_len = name_len + data_len + (-name_len) % 4 + (-data_len) % 4
        rest = _recv_exactly(channel, rest_len, deadline, self._stop) if rest_len else b""
        return parse_x11_setup(prefix + rest)

    def _register(self, channel, sock) -> None:
        with self._guard:
            self._bridges.append([channel, sock])

    def _update_sock(self, channel, sock) -> None:
        with self._guard:
            for entry in self._bridges:
                if entry[0] is channel:
                    entry[1] = sock
                    break

    def _unregister(self, channel) -> None:
        with self._guard:
            self._bridges = [e for e in self._bridges if e[0] is not channel]

    def _pump(self, channel, sock: socket.socket) -> None:
        stop = threading.Event()

        def channel_to_sock() -> None:
            try:
                while not stop.is_set() and not self._stop.is_set():
                    try:
                        data = channel.recv(65536)
                    except socket.timeout:
                        if stop.is_set() or self._stop.is_set() or getattr(
                            channel, "closed", False
                        ):
                            break
                        continue
                    except Exception:
                        break
                    if not data:
                        break
                    try:
                        sock.sendall(data)
                    except OSError:
                        break
            finally:
                stop.set()

        def sock_to_channel() -> None:
            try:
                while not stop.is_set() and not self._stop.is_set():
                    try:
                        data = sock.recv(65536)
                    except socket.timeout:
                        if stop.is_set() or self._stop.is_set():
                            break
                        continue
                    except OSError:
                        break
                    if not data:
                        break
                    try:
                        _send_to_channel(channel, data)
                    except Exception:
                        break
            finally:
                stop.set()

        first = threading.Thread(target=channel_to_sock, daemon=True)
        second = threading.Thread(target=sock_to_channel, daemon=True)
        first.start()
        second.start()
        # Keep the bridge open for as long as the X client lives: wait until
        # either direction ends or the forwarder is closed. (A timed join here
        # cut every X11 program off a few seconds after it started.)
        while not stop.is_set() and not self._stop.is_set():
            stop.wait(_PUMP_POLL_SECONDS)
        stop.set()
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        first.join(timeout=_PUMP_JOIN_TIMEOUT_SECONDS)
        second.join(timeout=_PUMP_JOIN_TIMEOUT_SECONDS)
        try:
            channel.close()
        except Exception:
            pass

    def close(self) -> None:
        """Close every live bridge; idempotent."""
        with _forwarder_registry_lock:
            try:
                _live_forwarders.discard(self)
            except Exception:
                pass
        with self._guard:
            self._closed = True
            self._stop.set()
            live = list(self._bridges)
            threads = list(self._threads)
        for entry in live:
            channel, sock = entry[0], entry[1]
            try:
                channel.close()
            except Exception:
                pass
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
        for worker in threads:
            try:
                worker.join(timeout=_CLOSE_JOIN_TIMEOUT_SECONDS)
            except Exception:
                pass
