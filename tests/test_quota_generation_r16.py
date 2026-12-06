"""R16 quota lifecycle regression tests: superseded requests cannot win."""
from threading import Event

import pytest

from hpc_gui.services.quota_monitor import (
    QuotaBackend, QuotaBackendRegistry, QuotaMonitor, QuotaResult,
)


@pytest.mark.concurrency
@pytest.mark.parametrize("old_outcome", ["ok", "error"])
def test_invalidated_completion_does_not_evict_new_pending_request(old_outcome):
    first_started, second_started = Event(), Event()
    release_first, release_second, callback_drained = Event(), Event(), Event()
    calls = []

    def transport(command, timeout, limit, _cancel_event):
        calls.append(command)
        if len(calls) == 1:
            first_started.set()
            assert release_first.wait(5)
            if old_outcome == "error":
                raise TimeoutError("expired request")
            return "1"
        second_started.set()
        assert release_second.wait(5)
        return "2"

    backend = QuotaBackend("fixture", lambda source: "fixture",
                           lambda output: QuotaResult("ok", used_bytes=int(output)))
    monitor = QuotaMonitor(QuotaBackendRegistry([backend]), transport)
    source = {"id": "s", "enabled": True, "consent": True,
              "backend_id": "fixture", "command_template": "fixture", "scope": "user"}
    key = {"connection_id": "c", "provider_id": "p", "subject": "u"}
    try:
        first = monitor.refresh(source, **key)
        assert first_started.wait(2)
        first.add_done_callback(lambda _: callback_drained.set())
        monitor.invalidate(source_id="s", **key)
        second = monitor.refresh(source, **key)
        assert second is not first
        assert second_started.wait(2)
        release_first.set()
        assert callback_drained.wait(2)
        assert first.result(timeout=2).state == "stale"
        assert monitor.refresh(source, **key) is second
        release_second.set()
        assert second.result(timeout=2).used_bytes == 2
        assert len(calls) == 2
    finally:
        release_first.set()
        release_second.set()
        monitor.close()


@pytest.mark.concurrency
def test_invalidation_during_parser_returns_stale():
    parsing, release_parser = Event(), Event()

    def parse(output):
        parsing.set()
        assert release_parser.wait(5)
        return QuotaResult("ok", used_bytes=3)

    backend = QuotaBackend("fixture", lambda source: "fixture", parse)
    monitor = QuotaMonitor(QuotaBackendRegistry([backend]), lambda *args: "3")
    source = {"id": "s", "enabled": True, "consent": True,
              "backend_id": "fixture", "command_template": "fixture", "scope": "user"}
    key = {"connection_id": "c", "provider_id": "p", "subject": "u"}
    try:
        future = monitor.refresh(source, **key)
        assert parsing.wait(2)
        monitor.invalidate(source_id="s", **key)
        release_parser.set()
        assert future.result(timeout=2).state == "stale"
    finally:
        release_parser.set()
        monitor.close()
