import json

from hpc_gui.wx_terminal_webview_bridge import TerminalBridgeMixin


class _Event:
    def __init__(self, payload=None, url=None):
        self.payload = payload
        self.url = url
        self.skipped = False
        self.vetoed = False

    def GetString(self):
        return self.payload

    def GetEventObject(self):
        return None

    def GetURL(self):
        return self.url

    def Skip(self):
        self.skipped = True

    def Veto(self):
        self.vetoed = True


class _Panel(TerminalBridgeMixin):
    def __init__(self):
        self._closed = False
        self._webview = object()
        self._ready_count = 0
        self._init_webview_telemetry()

    def _on_bridge_ready(self):
        self._ready_count += 1


def _send(panel, message):
    TerminalBridgeMixin._on_script_message(
        panel, _Event(payload=json.dumps(message))
    )


def test_reload_rejects_retired_document_messages_and_accepts_new_ready():
    panel = _Panel()
    first_document = "a" * 32
    second_document = "b" * 32
    _send(panel, {"type": "document-start", "documentId": first_document})
    _send(panel, {"type": "ready", "documentId": first_document})
    assert panel._ready_count == 1
    assert panel._active_document_id == first_document

    panel._on_navigating(_Event(url="file:///terminal/wx_index.html"))
    _send(panel, {"type": "input", "documentId": first_document,
                  "sessionGeneration": 0, "data": "must-not-be-forwarded"})
    _send(panel, {"type": "ready", "documentId": first_document})
    assert panel._ready_count == 1

    _send(panel, {"type": "document-start", "documentId": second_document})
    _send(panel, {"type": "ready", "documentId": second_document})
    assert panel._ready_count == 2
    assert panel._active_document_id == second_document

    events = panel.webview_lifecycle_telemetry()
    names = [event["event"] for event in events]
    assert names.index("navigation-start") < names.index("stale-message-rejected")
    second_start = names.index("document-start", names.index("document-start") + 1)
    second_ready = names.index("ready-acknowledged", names.index("ready-acknowledged") + 1)
    assert second_start < second_ready
    assert all(left["sequence"] + 1 == right["sequence"]
               for left, right in zip(events, events[1:]))


def test_lifecycle_telemetry_is_bounded_defensive_and_content_free():
    panel = _Panel()
    for index in range(panel._TELEMETRY_LIMIT + 8):
        panel._record_webview_event("probe", reason="safe", terminal_data="private")

    snapshot = panel.webview_lifecycle_telemetry()
    assert len(snapshot) == panel._TELEMETRY_LIMIT
    assert snapshot[0]["sequence"] == 9
    assert "terminal_data" not in snapshot[0]
    snapshot[0]["event"] = "mutated"
    assert panel.webview_lifecycle_telemetry()[0]["event"] == "probe"


def test_ready_without_document_identity_is_rejected():
    panel = _Panel()
    _send(panel, {"type": "ready"})

    assert panel._ready_count == 0
    assert "document-identity-rejected" in [
        event["event"] for event in panel.webview_lifecycle_telemetry()
    ]
