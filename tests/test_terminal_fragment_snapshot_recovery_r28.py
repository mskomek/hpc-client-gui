"""Regress GTK terminal snapshot replies that arrive late or disappear."""

import json
from types import SimpleNamespace

from hpc_gui.wx_terminal_fragment_transport import TerminalFragmentTransportMixin
from hpc_gui.wx_terminal_webview_bridge import TerminalBridgeMixin


class FakeTimer:
    def __init__(self):
        self.running = False
        self.interval = None

    def Start(self, interval, oneShot=False):
        self.running = True
        self.interval = interval

    def Stop(self):
        self.running = False

    def IsRunning(self):
        return self.running


class FakeWebView:
    def __init__(self):
        self.urls = []

    def LoadURL(self, url):
        self.urls.append(url)


DOCUMENT_ID = "00112233445566778899aabbccddeeff"


class PanelHarness(TerminalFragmentTransportMixin, TerminalBridgeMixin):
    pass


def _panel(monkeypatch):
    import hpc_gui.wx_terminal_fragment_transport as transport

    monkeypatch.setattr(transport, "wx", None)
    panel = PanelHarness()
    panel._closed = False
    panel._ready = True
    panel._webview = FakeWebView()
    panel._generation = 3
    panel.Bind = lambda *_args, **_kwargs: None
    TerminalFragmentTransportMixin._init_fragment_transport(
        panel, "file:///terminal.html"
    )
    panel._gtk_ack_timer = FakeTimer()
    panel._gtk_response_timer = FakeTimer()
    # R29: replies are routed only from the active renderer document.
    panel._init_webview_telemetry()
    panel._active_document_id = DOCUMENT_ID
    return panel


def _deliver(panel, seq, value, generation=3):
    event = SimpleNamespace(
        GetEventObject=lambda: panel._webview,
        GetString=lambda: json.dumps({
            "type": "bridge-response",
            "documentId": DOCUMENT_ID,
            "seq": seq,
            "generation": generation,
            "value": value,
        }),
    )
    TerminalBridgeMixin._on_script_message(panel, event)


def test_lost_snapshot_reply_retries_with_fresh_sequence(monkeypatch):
    panel = _panel(monkeypatch)

    assert TerminalFragmentTransportMixin._gtk_get_snapshot(panel) is None
    first = panel._gtk_query_seq
    assert first is not None
    assert TerminalFragmentTransportMixin._fragment_acknowledged(panel, first)
    assert panel._gtk_response_timer.running

    panel._gtk_response_deadline = 0
    TerminalFragmentTransportMixin._on_fragment_response_timeout(panel)
    assert not panel._gtk_query_pending
    assert not panel._gtk_query_stale
    assert panel._gtk_query_seq is None

    assert TerminalFragmentTransportMixin._gtk_get_snapshot(panel) is None
    second = panel._gtk_query_seq
    assert second is not None and second > first

    _deliver(panel, first, {"lines": [{"text": "stale"}]})
    assert panel._gtk_screen_snapshot is None
    assert panel._gtk_query_pending
    assert not panel._gtk_query_stale
    _deliver(panel, second, {"lines": [{"text": "fresh"}]})
    assert panel._gtk_screen_snapshot == {"lines": [{"text": "fresh"}]}
    assert not panel._gtk_query_pending


def test_output_invalidates_pending_snapshot_then_fresh_snapshot_contains_marker(monkeypatch):
    panel = _panel(monkeypatch)

    TerminalFragmentTransportMixin._gtk_get_snapshot(panel)
    first = panel._gtk_query_seq
    assert first is not None
    assert TerminalFragmentTransportMixin._fragment_enqueue(
        panel, "hpcWrite", "marker arrived"
    )
    assert panel._gtk_query_pending
    assert panel._gtk_query_stale

    _deliver(panel, first, {"lines": [{"text": "stale"}]})
    assert panel._gtk_screen_snapshot is None
    assert not panel._gtk_query_pending
    assert not panel._gtk_query_stale
    assert TerminalFragmentTransportMixin._fragment_acknowledged(panel, first)
    write = panel._gtk_queue.inflight
    assert write is not None and write.method == "hpcWrite"
    assert TerminalFragmentTransportMixin._fragment_acknowledged(panel, write.seq)

    assert TerminalFragmentTransportMixin._gtk_get_snapshot(panel) is None
    second = panel._gtk_query_seq
    assert second is not None and second > first
    _deliver(panel, second, {"lines": [{"text": "marker arrived"}]})
    assert panel._gtk_screen_snapshot == {"lines": [{"text": "marker arrived"}]}


def test_acked_snapshot_timeout_survives_output_invalidation(monkeypatch):
    panel = _panel(monkeypatch)

    TerminalFragmentTransportMixin._gtk_get_snapshot(panel)
    first = panel._gtk_query_seq
    assert first is not None
    assert TerminalFragmentTransportMixin._fragment_acknowledged(panel, first)
    assert panel._gtk_response_timer.running

    assert TerminalFragmentTransportMixin._fragment_enqueue(
        panel, "hpcWrite", "marker arrived"
    )
    assert panel._gtk_query_pending
    assert panel._gtk_query_stale
    assert panel._gtk_response_timer.running

    panel._gtk_response_deadline = 0
    TerminalFragmentTransportMixin._on_fragment_response_timeout(panel)
    assert not panel._gtk_query_pending
    assert panel._gtk_query_seq is None

    TerminalFragmentTransportMixin._gtk_get_snapshot(panel)
    second = panel._gtk_query_seq
    assert second is not None and second > first
    write = panel._gtk_queue.inflight
    assert write is not None and write.method == "hpcWrite"
    assert TerminalFragmentTransportMixin._fragment_acknowledged(panel, write.seq)
    assert TerminalFragmentTransportMixin._fragment_acknowledged(panel, second)

    _deliver(panel, first, {"lines": [{"text": "stale"}]})
    assert panel._gtk_screen_snapshot is None
    _deliver(panel, second, {"lines": [{"text": "marker arrived"}]})
    assert panel._gtk_screen_snapshot == {"lines": [{"text": "marker arrived"}]}
