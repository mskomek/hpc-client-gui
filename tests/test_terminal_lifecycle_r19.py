"""R19 regressions for terminal input and fragment session ownership."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import unquote

from hpc_gui.wx_terminal_fragment_queue import TerminalFragmentQueue
from hpc_gui.wx_terminal_url_bridge import (
    encode_terminal_fragment,
    parse_terminal_call,
)
from hpc_gui.wx_terminal_webview_bridge import TerminalBridgeMixin
from hpc_gui.wx_terminal_webview_io import TerminalIOMixin
from hpc_gui.wx_terminal_webview_lifecycle import TerminalLifecycleMixin


# R29 document identity: every renderer message names the document that sent
# it, and only the active document's messages are routed.
DOCUMENT_ID = "0123456789abcdef0123456789abcdef"


def _ready_document():
    return {
        "_navigation_pending": False,
        "_active_document_id": DOCUMENT_ID,
        "_pending_document_id": None,
        "_record_webview_event": lambda *_args, **_fields: None,
    }


def _deliver_input(panel, payload, source):
    event = SimpleNamespace(
        GetEventObject=lambda: source,
        GetString=lambda: json.dumps({"type": "input", "data": "fixture",
                                     "documentId": DOCUMENT_ID, **payload}),
    )
    TerminalBridgeMixin._on_script_message(panel, event)


def _deliver_resize(panel, payload, source):
    event = SimpleNamespace(
        GetEventObject=lambda: source,
        GetString=lambda: json.dumps(
            {
                "type": "resize",
                "documentId": DOCUMENT_ID,
                "cols": 120,
                "rows": 40,
                **payload,
            }
        ),
    )
    TerminalBridgeMixin._on_script_message(panel, event)


def test_every_input_channel_requires_current_session_generation():
    source = object()
    panel = SimpleNamespace(
        **_ready_document(),
        _closed=False,
        _generation=8,
        _webview=source,
        _handle_input=Mock(),
    )

    for payload in (
        {},
        {"sessionGeneration": 7},
        {"sessionGeneration": True},
        {"sessionGeneration": 8, "pasteGeneration": 7},
    ):
        _deliver_input(panel, payload, source)
    panel._handle_input.assert_not_called()

    _deliver_input(panel, {"sessionGeneration": 8}, source)
    _deliver_input(panel, {"sessionGeneration": 8, "pasteGeneration": 8}, source)
    assert panel._handle_input.call_count == 2
    assert all(call.args == ("fixture",) for call in panel._handle_input.call_args_list)


def test_resize_requires_current_session_generation():
    source = object()
    panel = SimpleNamespace(
        **_ready_document(),
        _closed=False,
        _generation=8,
        _webview=source,
        _handle_resize=Mock(),
    )

    for payload in ({}, {"sessionGeneration": 7}, {"sessionGeneration": True}):
        _deliver_resize(panel, payload, source)
    panel._handle_resize.assert_not_called()

    _deliver_resize(panel, {"sessionGeneration": 8}, source)
    panel._handle_resize.assert_called_once_with(120, 40, 0, 0)


def test_reconnect_publishes_new_generation_to_ready_renderer():
    class Panel(TerminalLifecycleMixin):
        def __init__(self):
            self._closed = False
            self._generation = 4
            self._ready = True
            self._is_parity = True
            self._subscriber = None
            self._subscribers_list = None
            self._pending = []
            self._pending_bytes = 0
            self._pending_paste = []
            self._pending_paste_bytes = 0
            self._gtk_queue = TerminalFragmentQueue()
            self._gtk_screen_snapshot = None
            self._gtk_query_pending = False
            self._gtk_query_seq = None
            self._stop_fragment_ack_timer = Mock()
            self._stop_fragment_response_timer = Mock()
            self._write_failure_shown = False
            self._last_resize = None
            self._run_js = Mock(return_value=True)
            self._update_status = Mock()
            self._update_identity = Mock()

    panel = Panel()
    ssh = SimpleNamespace(_wx_output_subscribers=[])
    panel.set_ssh(ssh)
    assert panel._generation == 5
    panel._run_js.assert_called_once_with(
        "window.hpcSetSessionGeneration && window.hpcSetSessionGeneration(5);"
    )
    panel._run_js.reset_mock()
    panel.set_ssh(None)
    assert panel._generation == 6
    panel._run_js.assert_called_once_with(
        "window.hpcSetSessionGeneration && window.hpcSetSessionGeneration(6);"
    )


def test_fragment_transport_tags_commands_with_session_generation():
    fragment = encode_terminal_fragment(
        3,
        "hpcWrite",
        "old output",
        channel="a" * 32,
        session_generation=6,
    )
    envelope = json.loads(unquote(fragment.removeprefix("#hpc=")))
    assert envelope["generation"] == 6

    setter = parse_terminal_call(
        "window.hpcSetSessionGeneration && window.hpcSetSessionGeneration(7);"
    )
    assert setter == ("hpcSetSessionGeneration", 7)


def test_failed_pty_resize_retries_same_dimensions_then_deduplicates_success():
    calls = []

    def resize_pty(cols, rows):
        calls.append((cols, rows))
        if len(calls) == 1:
            raise TimeoutError("temporary PTY resize failure")

    class Panel(TerminalIOMixin):
        def __init__(self):
            self._closed = False
            self._last_resize = None
            self._resize_pty = resize_pty
            self._ssh = None
            self._dimensions_label = SimpleNamespace(SetLabel=Mock())
            self._invalidate_native_snapshot = Mock()

    panel = Panel()
    panel._handle_resize(100, 30)
    assert calls == [(100, 30)]
    assert panel._last_resize_failed == (100, 30)
    assert panel._last_resize_error == "TimeoutError"

    panel._handle_resize(100, 30)
    assert calls == [(100, 30), (100, 30)]
    assert panel._last_resize_failed is None
    assert panel._last_resize_error == ""

    panel._handle_resize(100, 30)
    assert calls == [(100, 30), (100, 30)]
    assert (
        parse_terminal_call(
            "window.hpcSetSessionGeneration && window.hpcSetSessionGeneration(true);"
        )
        is None
    )


def test_late_fragment_snapshot_from_previous_generation_is_ignored():
    queue = TerminalFragmentQueue()
    queue.enqueue("hpcGetScreenState")
    command = queue.start_next()
    panel = SimpleNamespace(
        **_ready_document(),
        _closed=False,
        _generation=9,
        _webview=object(),
        _gtk_queue=queue,
        _gtk_screen_snapshot=None,
        _gtk_query_pending=True,
        _gtk_query_seq=command.seq,
        _stop_fragment_response_timer=lambda: None,
    )

    def deliver(generation):
        event = SimpleNamespace(
            GetEventObject=lambda: panel._webview,
            GetString=lambda: json.dumps(
                {
                    "type": "bridge-response",
                    "documentId": DOCUMENT_ID,
                    "seq": command.seq,
                    "generation": generation,
                    "value": {"lines": []},
                }
            ),
        )
        TerminalBridgeMixin._on_script_message(panel, event)

    deliver(8)
    assert panel._gtk_screen_snapshot is None
    deliver(9)
    assert panel._gtk_screen_snapshot == {"lines": []}


def test_fragment_screen_response_is_accepted_after_command_ack():
    queue = TerminalFragmentQueue()
    assert queue.enqueue("hpcGetScreenState")
    command = queue.start_next()
    assert command is not None
    assert queue.acknowledge(command.seq)

    source = object()
    panel = SimpleNamespace(
        **_ready_document(),
        _closed=False,
        _generation=9,
        _webview=source,
        _gtk_queue=queue,
        _gtk_screen_snapshot=None,
        _gtk_query_pending=True,
        _gtk_query_seq=command.seq,
        _stop_fragment_response_timer=lambda: None,
    )
    event = SimpleNamespace(
        GetEventObject=lambda: source,
        GetString=lambda: json.dumps({
            "type": "bridge-response",
                    "documentId": DOCUMENT_ID,
            "seq": command.seq,
            "generation": 9,
            "value": {"lines": [{"text": "echo result"}]},
        }),
    )

    TerminalBridgeMixin._on_script_message(panel, event)

    assert panel._gtk_screen_snapshot == {"lines": [{"text": "echo result"}]}
    assert not panel._gtk_query_pending
    assert panel._gtk_query_seq is None


def test_bridge_js_tags_keyboard_and_clipboard_messages():
    source = Path("src/hpc_gui/assets/terminal/wx_bridge.js").read_text(encoding="utf-8")
    session = Path("src/hpc_gui/assets/terminal/wx_session.js").read_text(encoding="utf-8")
    assert "window.hpcSession.postInput(postToPython, data, extra)" in source
    assert "postTerminalInput(clipboardCopyPrefix + selection)" in source
    assert "postTerminalInput(clipboardPasteRequest)" in source
    assert "postTerminalInput(data, { pasteGeneration })" in source
    assert 'type: "resize", ...dimensions, sessionGeneration: generation' in session
    assert "Number.isSafeInteger(next)" in session
    assert "next < generation" in session
    assert "candidate === generation" in session
    assert "window.hpcSession.matches(msg.generation)" in source


def test_session_helper_loads_before_wx_bridge_from_production_page():
    page = Path("src/hpc_gui/assets/terminal/wx_index.html").read_text(encoding="utf-8")
    assert page.index('src="wx_session.js"') < page.index('src="wx_diagnostics.js"')
    assert page.index('src="wx_diagnostics.js"') < page.index('src="wx_bridge.js"')
    assert "connect-src 'none'" in page
