"""Connection cleanup ownership and cycle stress for R18."""

import gc
import weakref
from threading import Event, RLock, Thread, enumerate as list_threads
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from hpc_gui.wx_lifecycle import WxLifecycleController
from hpc_gui.jobs.workspace_lifecycle import JobsWorkspaceLifecycle
from hpc_gui.wx_shell_connections import _connection_callbacks
from test_terminal_owner_r16 import Panel


class _OwnedTransport:
    def __init__(self):
        self.channels = 1
        self.close_calls = 0
        self.thread_count_on_close = 0
        self._wx_output_subscribers = []
        self.send_shell_input = Mock(return_value=True)
        self.resize_shell_pty = Mock()

    def close(self):
        self.thread_count_on_close = len(list_threads())
        self.close_calls += 1
        self.channels = 0


@pytest.mark.parametrize("cycles", [10, 25, 50])
def test_reconnect_disconnect_cycles_keep_cleanup_and_channel_ownership_bounded(
    monkeypatch, cycles, record_property
):
    monkeypatch.setattr("hpc_gui.config.storage.load_profiles", lambda: [])
    monkeypatch.setitem(
        __import__("sys").modules,
        "wx",
        SimpleNamespace(CallAfter=lambda callback: callback()),
    )
    lifecycle = WxLifecycleController()
    initial_transport = _OwnedTransport()
    terminal = Panel(initial_transport)
    terminal.set_ssh(None)
    terminal._update_identity = lambda _ssh: None
    initial_transport.channels = 0
    state = {
        "session": None,
        "generation": 0,
        "_embedded_terminal_panel": SimpleNamespace(_wx_terminal_set_ssh=terminal.set_ssh),
    }
    callbacks = _connection_callbacks(state, None, lifecycle)
    transport_refs = []
    close_calls = []
    peak_cleanup = 0
    peak_channels = 0
    peak_subscribers = 0
    active_channels = 0
    peak_threads = len(list_threads())
    transport_refs.append(weakref.ref(initial_transport))

    for index in range(cycles):
        transport = _OwnedTransport()
        session = {"ssh": transport, "profile": {}}
        transport_refs.append(weakref.ref(transport))
        active_channels += transport.channels
        callbacks["on_connected"](session)
        callbacks["on_connected"](session)
        peak_cleanup = max(peak_cleanup, len(lifecycle._cleanup))
        peak_channels = max(peak_channels, active_channels)
        peak_subscribers = max(peak_subscribers, len(transport._wx_output_subscribers))
        peak_threads = max(peak_threads, len(list_threads()))
        assert len(lifecycle._cleanup) == 1
        assert peak_channels <= 1
        assert len(transport._wx_output_subscribers) == 1

        if index < cycles - 1:
            # disconnect_session closes SSH before notifying the shell.
            owned_channels = transport.channels
            transport.close()
            active_channels -= owned_channels
            peak_threads = max(peak_threads, transport.thread_count_on_close)
            close_calls.append(transport.close_calls)
            callbacks["on_disconnected"](session)
            assert state["session"] is None
            assert len(lifecycle._cleanup) == 0
            assert len(transport._wx_output_subscribers) == 0

    # The final live session is closed by the real bounded lifecycle path.
    assert len(lifecycle._cleanup) == 1
    baseline_threads = len(list_threads())
    started = perf_counter()
    owned_channels = transport.channels
    lifecycle.shutdown()
    shutdown_seconds = perf_counter() - started
    peak_threads = max(peak_threads, transport.thread_count_on_close)
    close_calls.append(transport.close_calls)
    callbacks["on_disconnected"](session)
    active_channels -= owned_channels
    final_threads = len(list_threads())

    assert peak_cleanup == 1
    assert peak_channels == 1
    assert close_calls == [1] * cycles
    assert active_channels == 0
    assert peak_subscribers == 1
    assert len(lifecycle._cleanup) == 0
    assert len(list_threads()) == baseline_threads
    assert shutdown_seconds < lifecycle.CLEANUP_TIMEOUT_S
    del transport, session, initial_transport
    terminal.set_ssh(None)
    gc.collect()
    retained_transports = sum(reference() is not None for reference in transport_refs)
    assert retained_transports == 0
    record_property("cycle_count", cycles)
    record_property("peak_cleanup_registry", peak_cleanup)
    record_property("peak_open_ssh_channels", peak_channels)
    record_property("peak_output_subscribers", peak_subscribers)
    record_property("peak_active_threads", peak_threads)
    record_property("threads_before_shutdown", baseline_threads)
    record_property("threads_after_shutdown", final_threads)
    record_property("shutdown_seconds", f"{shutdown_seconds:.6f}")
    record_property("retained_transport_objects_after_gc", retained_transports)
    record_property("native_windows", "not measured by headless stress fixture")


def test_cleanup_registered_after_shutdown_is_disposed_immediately():
    lifecycle = WxLifecycleController()
    calls = []
    lifecycle.shutdown()

    lifecycle.register_cleanup(lambda: calls.append("disposed"))

    assert calls == ["disposed"]
    assert lifecycle._cleanup == []


def test_shutdown_waits_for_cleanup_registered_during_shutdown():
    lifecycle = WxLifecycleController()
    shutdown_cleanup_entered = Event()
    release_shutdown_cleanup = Event()
    entered = Event()
    release = Event()

    def blocking_shutdown_cleanup():
        shutdown_cleanup_entered.set()
        release_shutdown_cleanup.wait()

    lifecycle.register_cleanup(blocking_shutdown_cleanup)
    shutdown = Thread(target=lifecycle.shutdown, daemon=True)
    shutdown.start()
    registration = None
    try:
        assert shutdown_cleanup_entered.wait(1)

        def late_cleanup():
            entered.set()
            release.wait()

        registration = Thread(target=lifecycle.register_cleanup, args=(late_cleanup,), daemon=True)
        registration.start()
        assert entered.wait(1)
        assert shutdown.is_alive()
        release.set()
        registration.join(1)
        assert shutdown.is_alive()
    finally:
        release.set()
        release_shutdown_cleanup.set()
        if registration is not None:
            registration.join(1)
        shutdown.join(1)

    assert registration is not None and not registration.is_alive()
    assert not shutdown.is_alive()
    assert lifecycle.cleanup_complete


def test_shutdown_and_cleanup_registration_have_one_owner():
    lifecycle = WxLifecycleController()
    transport = _OwnedTransport()
    lifecycle.register_cleanup(transport.close, worker_safe=True)
    lifecycle.register_cleanup(transport.close, worker_safe=True)
    assert len(lifecycle._cleanup) == 1
    lifecycle.shutdown()

    assert transport.close_calls == 1
    assert lifecycle._cleanup == []


def test_workspace_close_continues_after_destroyed_follower_raises():
    failing = Mock()
    failing.close.side_effect = RuntimeError("native child already destroyed")
    following = Mock()
    state = {
        "closed": False,
        "files_browser_closed": False,
        "outputs_pending_generations": {3},
        "followers": {"broken": failing, "live": following},
        "detached_followers": [],
    }
    bindings = SimpleNamespace(
        state=state,
        state_lock=RLock(),
        timer=Mock(),
        files_browser=SimpleNamespace(_wx_host_close=Mock()),
        refresh_labels=lambda: None,
        embedded=True,
        host=Mock(),
    )

    JobsWorkspaceLifecycle(bindings).close()

    assert state["closed"] is True
    assert state["outputs_pending_generations"] == set()
    failing.close.assert_called_once_with()
    following.close.assert_called_once_with()
    bindings.timer.Stop.assert_called_once_with()
    bindings.files_browser._wx_host_close.assert_called_once_with()
