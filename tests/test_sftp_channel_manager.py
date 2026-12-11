"""Regression tests for the extracted SFTP channel manager.

Pure in-memory fakes; no sockets, no real SSH. The wrapper facade keeps its
behaviour, these tests pin the new owner of the channel lifecycle.
"""

from __future__ import annotations

import sys
import socket
import threading
import time
import unittest
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hpc_gui.ssh.sftp_channels import SFTPChannelManager  # noqa: E402


def _transport(active=True, authenticated=True):
    class FakeTransport:
        def __init__(self):
            self.channels = []
            self.open_timeouts = []

        def is_active(self):
            return active

        def is_authenticated(self):
            return authenticated

        def open_session(self, *, timeout):
            self.open_timeouts.append(timeout)
            channel = _FakeChannel()
            self.channels.append(channel)
            return channel

    return FakeTransport()


class _FakeChannel:
    def __init__(self) -> None:
        self.timeout = None
        self.timeouts = []
        self.subsystem = None
        self.closed = False

    def settimeout(self, value) -> None:
        self.timeout = value
        self.timeouts.append(value)

    def invoke_subsystem(self, name):
        self.subsystem = name

    def close(self):
        self.closed = True


class _FakeSftp:
    created = 0

    def __init__(self, channel) -> None:
        _FakeSftp.created += 1
        self.serial = _FakeSftp.created
        self.channel = channel
        self.closed = False

    def get_channel(self):
        return self.channel

    def close(self) -> None:
        self.closed = True


class SFTPChannelManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        _FakeSftp.created = 0
        self.opened: list[_FakeSftp] = []

    def _manager(self, transport=None) -> tuple[SFTPChannelManager, list]:
        calls: list = []

        def provider():
            calls.append(1)
            return transport

        import paramiko

        original_sftp_client = paramiko.SFTPClient

        class FakeSftp(_FakeSftp):
            def __init__(inner_self, channel):
                super().__init__(channel)
                self.opened.append(inner_self)

        paramiko.SFTPClient = FakeSftp
        self.addCleanup(setattr, paramiko, "SFTPClient", original_sftp_client)
        return SFTPChannelManager(provider), calls

    def _short_setup_deadline(self):
        import hpc_gui.ssh.sftp_channels as channels

        original = channels._SFTP_SETUP_TIMEOUT_SECONDS
        channels._SFTP_SETUP_TIMEOUT_SECONDS = 0.03
        self.addCleanup(setattr, channels, "_SFTP_SETUP_TIMEOUT_SECONDS", original)

    @pytest.mark.unit
    def test_unauthenticated_transport_is_rejected(self) -> None:
        manager, _ = self._manager(_transport(active=True, authenticated=False))
        with self.assertRaises(RuntimeError):
            manager.open_transfer_sftp()

    @pytest.mark.unit
    def test_inactive_or_missing_transport_is_rejected(self) -> None:
        for bad in (None, _transport(active=False)):
            manager, _ = self._manager(bad)
            with self.assertRaises(RuntimeError):
                manager.open_transfer_sftp()

    @pytest.mark.unit
    @pytest.mark.resource
    def test_transfer_channel_gets_timeout_applied(self) -> None:
        manager, _ = self._manager(_transport())
        sftp = manager.open_transfer_sftp()
        self.assertEqual(sftp.channel.timeouts, [15, 60])
        self.assertEqual(sftp.channel.subsystem, "sftp")

    @pytest.mark.unit
    def test_blocked_channel_open_uses_transport_deadline(self) -> None:
        self._short_setup_deadline()
        entered = threading.Event()

        class BlockedOpen:
            def is_active(self): return True
            def is_authenticated(self): return True
            def open_session(self, *, timeout):
                entered.set()
                threading.Event().wait(timeout)
                raise socket.timeout("channel open timed out")

        manager, _ = self._manager(BlockedOpen())
        started = time.monotonic()
        with self.assertRaises(socket.timeout):
            manager.open_transfer_sftp()
        assert entered.is_set()
        assert time.monotonic() - started < 0.5

    @pytest.mark.unit
    def test_blocked_subsystem_ack_is_closed_at_setup_deadline(self) -> None:
        self._short_setup_deadline()
        transport = _transport()
        channel = _FakeChannel()
        entered = threading.Event()
        released = threading.Event()

        def open_session(*, timeout):
            return channel

        def invoke_subsystem(name):
            channel.subsystem = name
            entered.set()
            released.wait()

        channel.invoke_subsystem = invoke_subsystem
        original_close = channel.close

        def close():
            original_close()
            released.set()

        channel.close = close
        transport.open_session = open_session
        manager, _ = self._manager(transport)
        with self.assertRaises(socket.timeout):
            manager.open_transfer_sftp()
        assert entered.is_set()
        assert released.wait(1)
        assert channel.closed

    @pytest.mark.unit
    @pytest.mark.resource
    def test_listing_channel_is_reused_when_clean(self) -> None:
        manager, _ = self._manager(_transport())
        with manager.listing_sftp() as first:
            pass
        with manager.listing_sftp() as second:
            pass
        self.assertIs(first, second)
        self.assertEqual(len(self.opened), 1)
        self.assertEqual(first.channel.timeout, 15)

    @pytest.mark.unit
    @pytest.mark.resource
    def test_abandoned_listing_context_drops_channel(self) -> None:
        manager, _ = self._manager(_transport())
        try:
            with manager.listing_sftp() as first:
                raise RuntimeError("abandoned iteration")
        except RuntimeError:
            pass
        self.assertTrue(first.closed)
        with manager.listing_sftp() as second:
            self.assertIsNot(second, first)
        self.assertEqual(len(self.opened), 2)

    @pytest.mark.unit
    @pytest.mark.resource
    def test_clean_listing_retains_channel(self) -> None:
        manager, _ = self._manager(_transport())
        with manager.listing_sftp() as handle:
            pass
        self.assertFalse(handle.closed)
        self.assertIs(manager.listing_channel, handle)

    @pytest.mark.unit
    @pytest.mark.resource
    def test_close_is_idempotent(self) -> None:
        manager, _ = self._manager(_transport())
        with manager.listing_sftp():
            pass
        manager.close()
        manager.close()
        self.assertIsNone(manager.listing_channel)
        self.assertTrue(self.opened[0].closed)

    @pytest.mark.unit
    @pytest.mark.resource
    def test_capability_probe_closes_its_temporary_channel(self) -> None:
        manager, _ = self._manager(_transport())
        self.assertTrue(manager.supports_transfer_sftp_channels())
        self.assertTrue(self.opened[0].closed)

    @pytest.mark.unit
    def test_broken_transport_reports_no_capability(self) -> None:
        manager, _ = self._manager(None)
        self.assertFalse(manager.supports_transfer_sftp_channels())


if __name__ == "__main__":
    unittest.main()
