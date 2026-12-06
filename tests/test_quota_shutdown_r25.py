"""Quota monitor shutdown must cancel the active bounded transport."""

from threading import Event
from types import SimpleNamespace

import pytest

from hpc_gui.services.quota_monitor import (
    QuotaBackend,
    QuotaBackendRegistry,
    QuotaMonitor,
    QuotaResult,
)
import hpc_gui.ssh.bounded_command as bounded_command
from hpc_gui.ssh.bounded_command import run_bounded_ssh_command


@pytest.mark.concurrency
def test_close_cancels_in_flight_quota_transport() -> None:
    started, cancelled = Event(), Event()

    def transport(command, timeout, max_output, cancel_event):
        started.set()
        assert cancel_event.wait(3)
        cancelled.set()
        return "1"

    backend = QuotaBackend(
        "fixture",
        lambda _source: "quota",
        lambda _output: QuotaResult("ok", used_bytes=1),
    )
    monitor = QuotaMonitor(QuotaBackendRegistry([backend]), transport)
    source = {
        "id": "storage",
        "enabled": True,
        "consent": True,
        "backend_id": "fixture",
        "command_template": "quota",
        "scope": "user",
    }
    try:
        future = monitor.refresh(
            source,
            connection_id="connection",
            provider_id="provider",
            subject="test",
        )
        assert future is not None
        assert started.wait(2)

        monitor.close()

        assert cancelled.wait(2)
        assert future.result(timeout=2).state == "stale"
    finally:
        monitor.close()


@pytest.mark.concurrency
def test_close_bounds_cancellation_while_opening_ssh_channel(monkeypatch) -> None:
    monkeypatch.setattr(bounded_command, "MAX_CHANNEL_OPEN_SECONDS", 0.1, raising=False)
    started, release_open = Event(), Event()

    class OpeningTransport:
        open_timeout = None

        def is_active(self):
            return True

        def is_authenticated(self):
            return True

        def open_session(self, timeout):
            self.open_timeout = timeout
            started.set()
            if release_open.wait(timeout):
                raise RuntimeError("test released channel open")
            raise TimeoutError("channel open deadline")

    channel_transport = OpeningTransport()
    client = SimpleNamespace(get_transport=lambda: channel_transport)

    def transport(command, timeout, max_output, cancel_event):
        return run_bounded_ssh_command(client, command, timeout, max_output, cancel_event)

    backend = QuotaBackend("fixture", lambda _source: "quota", lambda _output: QuotaResult("ok"))
    monitor = QuotaMonitor(QuotaBackendRegistry([backend]), transport)
    source = {
        "id": "storage",
        "enabled": True,
        "consent": True,
        "backend_id": "fixture",
        "command_template": "quota",
        "scope": "user",
    }
    try:
        future = monitor.refresh(source, connection_id="c", provider_id="p", subject="u")
        assert future is not None and started.wait(2)
        monitor.close()
        assert future.result(timeout=0.5).state == "stale"
        assert channel_transport.open_timeout <= 0.1
        assert channel_transport.is_active()
    finally:
        release_open.set()
        monitor.close()
