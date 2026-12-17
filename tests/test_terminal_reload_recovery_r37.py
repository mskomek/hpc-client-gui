"""R37 regression: a renderer reload must not be cancelled or stranded.

Linux repeat runs showed WebKitGTK reloads whose new document never started:
fragment commands (including ACK retries) loaded during the document
navigation resolved against the outgoing document, cancelled the reload, and
left the panel rejecting the surviving document as stale indefinitely.
"""

import json

from hpc_gui.wx_terminal_fragment_transport import TerminalFragmentTransportMixin
from hpc_gui.wx_terminal_webview_bridge import TerminalBridgeMixin
from hpc_gui.wx_terminal_webview_navigation import MAX_NAVIGATION_RECOVERIES

BASE = "file:///terminal/wx_index.html"


class _Event:
    def __init__(self, payload=None, url=None):
        self.payload = payload
        self.url = url

    def GetString(self):
        return self.payload

    def GetEventObject(self):
        return None

    def GetURL(self):
        return self.url

    def Skip(self):
        pass

    def Veto(self):
        raise AssertionError("local navigation must not be vetoed")


class _WebView:
    def __init__(self):
        self.loaded = []

    def LoadURL(self, url):
        self.loaded.append(url)


class _Timer:
    def __init__(self):
        self.starts = []
        self.running = False

    def Start(self, ms, oneShot=False):
        self.starts.append(ms)
        self.running = True

    def Stop(self):
        self.running = False

    def IsRunning(self):
        return self.running


class _Panel(TerminalBridgeMixin, TerminalFragmentTransportMixin):
    def __init__(self):
        self._closed = False
        self._generation = 3
        self._webview = _WebView()
        self._init_webview_telemetry()
        self._init_fragment_transport(BASE)
        self._gtk_fragment_transport = True
        self._gtk_ack_timer = _Timer()
        self._ready = False
        self._retired_webviews = []
        self._readiness_timer = None
        self._fits = 0

    def _run_js(self, _code):
        return True

    def _flush_pending(self):
        pass

    def _flush_pending_paste(self):
        pass

    def _schedule_fit(self):
        self._fits += 1


def _send(panel, message):
    panel._on_script_message(_Event(payload=json.dumps(message)))


def _make_ready(panel, document_id):
    _send(panel, {"type": "document-start", "documentId": document_id})
    _send(panel, {"type": "ready", "documentId": document_id})
    assert panel._ready is True
    assert panel._active_document_id == document_id


def _fragment_loads(panel):
    return [url for url in panel._webview.loaded if "#hpc=" in url]


def test_fragment_commands_are_held_during_document_navigation_and_resent():
    panel = _Panel()
    old_document, new_document = "a" * 32, "b" * 32
    _make_ready(panel, old_document)
    panel._fragment_enqueue("hpcFit")
    inflight = panel._gtk_queue.inflight
    assert inflight is not None and len(_fragment_loads(panel)) == 1

    panel._on_navigating(_Event(url=BASE))
    assert panel._navigation_pending is True
    panel._fragment_enqueue("hpcFocus")
    # The outgoing document's ACK is stale and must not release the queue.
    _send(panel, {"type": "bridge-ack", "documentId": old_document,
                  "seq": inflight.seq})
    panel._gtk_ack_deadline = 0.0
    panel._on_fragment_ack_timeout()
    assert len(_fragment_loads(panel)) == 1, "fragment load would cancel reload"
    assert panel._gtk_queue.inflight == inflight
    assert panel._gtk_ack_timer_seq == inflight.seq

    _make_ready(panel, new_document)
    resent = _fragment_loads(panel)[1:]
    assert resent and f'"seq":{inflight.seq}' in resent[0].replace("%22", '"').replace("%3A", ":")
    _send(panel, {"type": "bridge-ack", "documentId": new_document,
                  "seq": inflight.seq})
    assert panel._gtk_queue.inflight is not None
    assert panel._gtk_queue.inflight.method == "hpcFocus"


def test_enqueue_never_reloads_the_identical_inflight_fragment_url():
    # WebKit treats a load of the current URL as a full page reload
    # (FrameLoadType::Same), which discards xterm state mid-session.
    panel = _Panel()
    _make_ready(panel, "9" * 32)
    panel._fragment_enqueue("hpcFit")
    panel._fragment_enqueue("hpcFocus")
    panel._fragment_enqueue("hpcClear")
    assert len(_fragment_loads(panel)) == 1
    inflight = panel._gtk_queue.inflight
    panel._gtk_ack_deadline = 0.0
    panel._on_fragment_ack_timeout()
    loads = _fragment_loads(panel)
    assert len(loads) == 2 and loads[0] != loads[1], "retry must use a distinct URL"
    assert panel._gtk_queue.inflight == inflight


def test_cancelled_navigation_is_recovered_with_bounded_clean_document_load():
    panel = _Panel()
    _make_ready(panel, "c" * 32)
    panel._on_navigating(_Event(url=BASE))
    generation = panel._navigation_generation

    panel._on_navigation_watchdog(generation - 1)
    assert panel._webview.loaded == []

    for attempt in range(MAX_NAVIGATION_RECOVERIES):
        panel._on_navigation_watchdog(panel._navigation_generation)
        assert panel._webview.loaded[-1] == BASE
        panel._on_navigating(_Event(url=BASE))
    loads = len(panel._webview.loaded)
    panel._on_navigation_watchdog(panel._navigation_generation)
    assert len(panel._webview.loaded) == loads
    names = [event["event"] for event in panel.webview_lifecycle_telemetry()]
    assert names.count("navigation-recovery") == MAX_NAVIGATION_RECOVERIES
    assert "navigation-recovery-exhausted" in names

    _make_ready(panel, "d" * 32)
    assert panel._navigation_recoveries == 0


def test_watchdog_is_inert_once_document_started_or_panel_closed():
    panel = _Panel()
    _make_ready(panel, "e" * 32)
    panel._on_navigating(_Event(url=BASE))
    generation = panel._navigation_generation
    _send(panel, {"type": "document-start", "documentId": "f" * 32})
    panel._on_navigation_watchdog(generation)
    assert panel._webview.loaded == []

    panel._on_navigating(_Event(url=BASE))
    panel._closed = True
    panel._on_navigation_watchdog(panel._navigation_generation)
    assert panel._webview.loaded == []


def test_fragment_navigation_does_not_arm_recovery():
    panel = _Panel()
    _make_ready(panel, "1" * 32)
    panel._on_navigating(_Event(url=BASE + "#hpc=%7B%7D"))
    assert panel._navigation_pending is False
    assert getattr(panel, "_navigation_watchdog", None) is None
