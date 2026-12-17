"""Offline contracts for WebView callbacks and native parent ownership.

These tests do not claim real WebView2/wxGTK crash acceptance.
"""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from hpc_gui.wx_terminal_webview_bridge import TerminalBridgeMixin
from hpc_gui.wx_terminal_webview_io import TerminalIOMixin
from hpc_gui.wx_terminal_webview_lifecycle import TerminalLifecycleMixin


pytestmark = [pytest.mark.unit, pytest.mark.regression]


class _Timer:
    def __init__(self):
        self.stops = 0

    def Stop(self):
        self.stops += 1

    def IsRunning(self):
        return True


class _WebView:
    def __init__(self):
        self.stops = 0
        self.destroys = 0

    def Stop(self):
        self.stops += 1

    def Destroy(self):
        self.destroys += 1


class _NativeParent:
    def Destroy(self):
        self.parent_destroys += 1
        self.native_child.Destroy()
        return True


class _Panel(TerminalLifecycleMixin, _NativeParent):
    def __init__(self, *, pending=False):
        self.native_child = _WebView()
        self._webview = self.native_child
        self.parent_destroys = 0
        self._closed = False
        self._is_parity = True
        self._generation = 0
        self._subscriber = None
        self._subscribers_list = None
        self._retired_webviews = []
        self._readiness_timer = _Timer()
        self._resize_timer = _Timer()
        self._native_retry_timer = _Timer()
        self._native_retry_scheduled = True
        self._gtk_queue = SimpleNamespace(reset=lambda: None)
        self._gtk_screen_snapshot = None
        self._gtk_query_pending = False
        self._gtk_send_scheduled = False
        self._pending = []
        self._pending_bytes = 0
        self._pending_paste = []
        self._pending_paste_bytes = 0
        self._lang_cb = lambda *_: None
        self._webview_pending_native = pending
        self._native_created = not pending
        self._webview_legacy_edge = False
        self._fragment_ack_timer = None

    def _stop_fragment_ack_timer(self):
        pass

    def _stop_fragment_response_timer(self):
        pass

    def IsBeingDeleted(self):
        return False


@pytest.mark.parametrize("pending", [False, True])
def test_panel_destroy_leaves_child_destruction_to_native_parent(pending):
    panel = _Panel(pending=pending)
    retry = panel._native_retry_timer

    assert panel.Destroy() is True

    assert panel.parent_destroys == 1
    assert panel.native_child.destroys == 1
    # Parent teardown must not call native Stop(): WebKitGTK and WebView2
    # can still be running backend callbacks while their child is destroyed.
    assert panel.native_child.stops == 0
    assert retry.stops == 1
    assert panel._native_retry_timer is None
    assert panel._native_retry_scheduled is False
    assert panel._closed is True
    assert panel._generation == 1


def test_explicit_close_releases_state_but_parent_owns_native_child():
    panel = _Panel()

    panel.close()
    panel.close()

    assert panel.native_child.stops == 1
    assert panel.native_child.destroys == 0
    assert panel.parent_destroys == 0
    assert panel._generation == 1

    # A later parent destruction releases exactly one native child, without
    # issuing a second Stop() or running Python cleanup twice.
    assert panel.Destroy() is True
    assert panel.native_child.stops == 1
    assert panel.native_child.destroys == 1
    assert panel.parent_destroys == 1
    assert panel._generation == 1


def test_pending_native_create_is_not_stopped_or_destroyed_on_close():
    panel = _Panel(pending=True)

    panel.close()

    assert panel.native_child.stops == 0
    assert panel.native_child.destroys == 0
    assert panel.Destroy() is True
    assert panel.native_child.destroys == 1


def test_close_during_native_deletion_does_not_touch_webview():
    panel = _Panel()
    panel.IsBeingDeleted = lambda: True

    panel.close()

    assert panel.native_child.stops == 0
    assert panel.native_child.destroys == 0


def test_native_parent_destroy_event_does_not_destroy_child_twice():
    panel = _Panel()
    calls = []

    class Event:
        def GetWindow(self):
            return panel

        def Skip(self):
            calls.append("skip")

    panel._on_destroy(Event())
    assert panel.native_child.destroys == 0
    assert panel.native_child.stops == 0
    assert panel._closed is True
    assert calls == ["skip"]


class _Event:
    def __init__(self, source):
        self.source = source
        self.skipped = False

    def GetEventObject(self):
        return self.source

    def Skip(self):
        self.skipped = True

    def GetString(self):
        return "Operation aborted"


def test_loaded_from_retired_webview_cannot_restore_native_state():
    class Panel(TerminalBridgeMixin):
        _closed = False
        _native_created = False
        _page_loaded = False

        def __init__(self):
            self._webview = object()
            self.a11y_calls = 0

        def _update_accessibility_label(self):
            self.a11y_calls += 1

    panel = Panel()
    stale = _Event(object())
    panel._on_loaded(stale)
    assert stale.skipped
    assert not panel._native_created
    assert not panel._page_loaded
    assert panel.a11y_calls == 0

    current = _Event(panel._webview)
    panel._on_loaded(current)
    assert current.skipped
    assert panel._native_created
    assert panel._page_loaded
    assert panel.a11y_calls == 1


def test_local_reload_buffers_output_until_new_bridge_ready():
    class Panel(TerminalBridgeMixin, TerminalIOMixin):
        def __init__(self):
            self._closed = False
            self._ready = True
            self._page_loaded = True
            self._is_parity = True
            self._webview = object()
            self._gtk_base_url = "file:///app/wx_index.html"
            self._generation = 1
            self._pending = []
            self._pending_bytes = 0
            self._pending_paste = []
            self._pending_paste_bytes = 0
            self._retired_webviews = []
            self._readiness_timer = None
            self.calls = []
            self._schedule_fit = lambda: None
            self._run_js = self.calls.append
            self._update_accessibility_label = lambda: None

    class _Navigation:
        def __init__(self, url):
            self.url = url
            self.vetoed = False

        def GetURL(self):
            return self.url

        def Veto(self):
            self.vetoed = True

        def Skip(self):
            pass

    panel = Panel()
    navigation = _Navigation("file:///app/wx_index.html")
    panel._on_navigating(navigation)
    assert not navigation.vetoed
    assert panel._ready is False
    assert panel._page_loaded is False

    panel.hpc_write("output during reload")
    assert panel._pending == ["output during reload"]
    assert panel.calls == []

    panel._on_loaded(navigation)
    assert panel._page_loaded is True
    panel._on_bridge_ready()
    assert panel._pending == []
    assert any("output during reload" in call for call in panel.calls)

    fragment = _Navigation("file:///app/wx_index.html#hpc=%7B%22op%22%3A%22hpcWrite%22%7D")
    panel._on_navigating(fragment)
    assert not fragment.vetoed
    assert panel._ready is True
    assert panel._page_loaded is True
    generation_index = next(
        i for i, call in enumerate(panel.calls) if "hpcSetSessionGeneration" in call
    )
    output_index = next(i for i, call in enumerate(panel.calls) if "hpcWrite" in call)
    assert generation_index < output_index

    unrelated = _Navigation("file:///other/index.html#hpc=%7B%22op%22%3A%22hpcWrite%22%7D")
    panel._on_navigating(unrelated)
    assert not unrelated.vetoed
    assert panel._ready is False
    assert panel._page_loaded is False


@pytest.mark.parametrize("method", ["_on_loaded", "_on_error"])
def test_post_close_webview_event_does_not_update_state(method):
    class Panel(TerminalBridgeMixin):
        _closed = True
        _native_created = False
        _page_loaded = False
        _webview_failure_stage = "closed"

        def __init__(self):
            self._webview = object()

        def _update_accessibility_label(self):
            raise AssertionError("closed panel updated")

    panel = Panel()
    event = _Event(panel._webview)
    getattr(panel, method)(event)
    assert event.skipped
    assert panel._webview_failure_stage == "closed"
    assert not panel._native_created
    assert not panel._page_loaded


def test_stale_created_event_is_not_queued(monkeypatch):
    queued = []
    monkeypatch.setitem(
        sys.modules, "wx",
        SimpleNamespace(CallAfter=lambda *args: queued.append(args)),
    )

    class Panel(TerminalBridgeMixin):
        def __init__(self):
            self._closed = False
            self._webview = object()

    panel = Panel()
    stale = _Event(object())
    panel._on_native_created(stale)
    assert stale.skipped
    assert queued == []

    current = _Event(panel._webview)
    panel._on_native_created(current)
    assert current.skipped
    assert len(queued) == 1


def test_native_error_timer_can_be_cancelled_on_close(monkeypatch):
    timer = _Timer()
    monkeypatch.setitem(
        sys.modules, "wx",
        SimpleNamespace(CallLater=lambda *_args: timer),
    )

    class Panel(TerminalBridgeMixin, _Panel):
        def __init__(self):
            _Panel.__init__(self, pending=True)
            self._native_retry_scheduled = False
            self._webview_create_attempts = 1
            self._webview_max_attempts = 3
            self._native_create_errors = 0
            self._ready = False
            self._status_label = SimpleNamespace(SetLabel=lambda _s: None)

        def _build_diagnostic_text(self, reason):
            return reason

    panel = Panel()
    event = _Event(panel._webview)
    panel._on_error(event)

    assert event.skipped
    assert panel._native_retry_timer is timer
    assert panel._native_retry_scheduled
    panel.close()
    assert timer.stops == 1
    assert panel._native_retry_timer is None
