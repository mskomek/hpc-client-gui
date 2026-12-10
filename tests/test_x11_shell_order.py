"""Order tests for shell opening with and without X11 acceptance."""

import sys
from pathlib import Path

import paramiko
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from hpc_gui.ssh.x11_forwarding import X11Forwarder  # noqa: E402
from hpc_gui.ssh.x11_shell import open_shell_with_x11  # noqa: E402


class FakeShellChannel:
    def __init__(
        self,
        fail_x11=False,
        silent_refuse=False,
        fail_get_pty=False,
        fail_invoke=False,
    ):
        self.calls: list = []
        self.closed = False
        self.fail_x11 = fail_x11
        self.silent_refuse = silent_refuse
        self.fail_get_pty = fail_get_pty
        self.fail_invoke = fail_invoke
        self.handler = None

    def get_pty(self, term, width, height):
        if self.fail_get_pty:
            raise paramiko.SSHException("get_pty failed")
        self.calls.append(("get_pty", term, width, height))

    def request_x11(self, auth_protocol=None, auth_cookie=None,
                    single_connection=False, handler=None):
        self.calls.append(("request_x11", auth_protocol, auth_cookie, handler))
        if self.fail_x11:
            self.closed = True
            raise paramiko.SSHException("Channel closed.")
        if self.silent_refuse:
            self.closed = True
            return auth_cookie
        self.handler = handler
        return auth_cookie

    def invoke_shell(self):
        if self.fail_invoke:
            raise paramiko.SSHException("invoke_shell failed")
        if self.closed:
            raise paramiko.SSHException("Channel is not open")
        self.calls.append(("invoke_shell",))

    def close(self):
        self.closed = True


class FakeTransport:
    def __init__(
        self,
        fail_first_x11=False,
        silent_refuse=False,
        fail_first_get_pty=False,
        fail_first_invoke=False,
    ):
        self.calls: list = []
        self.channels: list[FakeShellChannel] = []
        self.fail_next_x11 = fail_first_x11
        self.silent_refuse = silent_refuse
        self.fail_next_get_pty = fail_first_get_pty
        self.fail_next_invoke = fail_first_invoke

    def open_session(self):
        self.calls.append("open_session")
        channel = FakeShellChannel(
            fail_x11=self.fail_next_x11,
            silent_refuse=self.silent_refuse,
            fail_get_pty=self.fail_next_get_pty,
            fail_invoke=self.fail_next_invoke,
        )
        self.fail_next_x11 = False
        self.fail_next_get_pty = False
        self.fail_next_invoke = False
        self.channels.append(channel)
        return channel


def _forwarder():
    return X11Forwarder(lambda: None)


@pytest.mark.unit
class TestShellOpenOrder:
    def test_methods_run_in_canonical_order_on_success(self):
        transport = FakeTransport()
        forwarder = _forwarder()
        channel, status = open_shell_with_x11(
            transport, forwarder, term="xterm-256color", width=96, height=31
        )
        assert [call if isinstance(call, str) else call for call in transport.calls] == [
            "open_session"
        ]
        assert channel.calls[0] == ("get_pty", "xterm-256color", 96, 31)
        kind, protocol, cookie, handler = channel.calls[1]
        assert kind == "request_x11"
        assert protocol == "MIT-MAGIC-COOKIE-1"
        assert cookie == forwarder.fake_cookie_hex
        assert handler == forwarder.handle
        assert channel.calls[2] == ("invoke_shell",)
        assert (status.state, status.reason) == ("ok", "")

    def test_refused_x11_still_opens_shell_on_a_fresh_channel(self):
        transport = FakeTransport(fail_first_x11=True)
        forwarder = _forwarder()
        channel, status = open_shell_with_x11(
            transport, forwarder, term="xterm", width=80, height=24
        )
        assert transport.calls == ["open_session", "open_session"]
        assert len(transport.channels) == 2
        first, second = transport.channels
        assert [call[0] for call in first.calls] == ["get_pty", "request_x11"]
        assert [call[0] for call in second.calls] == ["get_pty", "invoke_shell"]
        assert channel is second
        assert status.state == "refused"
        assert status.reason
        assert forwarder.fake_cookie_hex not in status.reason

    def test_refused_first_channel_is_closed_explicitly(self):
        transport = FakeTransport(fail_first_x11=True)
        forwarder = _forwarder()
        channel, status = open_shell_with_x11(transport, forwarder)
        first = transport.channels[0]
        assert first.closed
        assert status.state == "refused"
        assert channel is transport.channels[1]

    def test_silent_refusal_without_exception_also_recovers(self):
        transport = FakeTransport(silent_refuse=True)
        forwarder = _forwarder()
        channel, status = open_shell_with_x11(transport, forwarder)
        assert transport.calls == ["open_session", "open_session"]
        assert channel.calls[-1] == ("invoke_shell",)
        assert status.state == "refused"

    def test_silent_refused_first_channel_is_closed(self):
        transport = FakeTransport(silent_refuse=True)
        forwarder = _forwarder()
        channel, status = open_shell_with_x11(transport, forwarder)
        assert transport.channels[0].closed
        assert status.state == "refused"
        assert channel is transport.channels[1]

    def test_get_pty_failure_closes_channel_and_raises(self):
        transport = FakeTransport(fail_first_get_pty=True)
        forwarder = _forwarder()
        try:
            open_shell_with_x11(transport, forwarder)
        except paramiko.SSHException:
            pass
        else:  # pragma: no cover - must raise
            raise AssertionError("get_pty failure must propagate")
        assert transport.calls == ["open_session"]
        assert transport.channels[0].closed

    def test_invoke_shell_failure_closes_channel_and_raises(self):
        transport = FakeTransport(fail_first_invoke=True)
        forwarder = _forwarder()
        try:
            open_shell_with_x11(transport, forwarder)
        except paramiko.SSHException:
            pass
        else:  # pragma: no cover - must raise
            raise AssertionError("invoke_shell failure must propagate")
        assert transport.channels[0].closed

    def test_pty_kwargs_flow_through(self):
        transport = FakeTransport()
        forwarder = _forwarder()
        _channel, _status = open_shell_with_x11(
            transport, forwarder, term="vt100", width=132, height=50
        )
        assert transport.channels[0].calls[0] == ("get_pty", "vt100", 132, 50)
