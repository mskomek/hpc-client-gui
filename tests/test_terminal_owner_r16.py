"""R16 terminal session ownership regressions, independent of native renderer."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from hpc_gui.wx_terminal_webview_lifecycle import TerminalLifecycleMixin
from hpc_gui.wx_terminal_webview_bridge import TerminalBridgeMixin
from hpc_gui.wx_terminal_url_bridge import parse_terminal_call
from hpc_gui.wx_terminal_fragment_queue import MAX_QUEUE_BYTES
from hpc_gui.wx_terminal_webview_io import TerminalIOMixin
from hpc_gui.wx_terminal_fragment_queue import TerminalFragmentQueue
from hpc_gui.wx_terminal_clipboard import (
    CLIPBOARD_PASTE_REQUEST, install_terminal_clipboard_shortcuts,
)


class Panel(TerminalLifecycleMixin, TerminalIOMixin):
    def __init__(self, ssh):
        self._ssh = ssh
        self._send_input = ssh.send_shell_input
        self._resize_pty = ssh.resize_shell_pty
        self._terminal_model = SimpleNamespace(_send_input=self._send_input, _resize_pty=self._resize_pty)
        self._closed = False
        self._generation = 0
        self._subscriber = None
        self._subscribers_list = None
        self._pending = ["old-output"]
        self._pending_bytes = 10
        self._pending_paste = ["old-paste"]
        self._pending_paste_bytes = 9
        self._last_resize = (90, 30)
        self._gtk_queue = TerminalFragmentQueue()
        self._gtk_screen_snapshot = {"old": True}
        self._gtk_query_pending = True
        self._stop_fragment_ack_timer = Mock()
        self._stop_fragment_response_timer = Mock()
        self._ready = False
        self._webview = None
        self._is_parity = False
        self._write_failure_shown = False
        self._update_status = Mock()
        self._update_identity = Mock()
        self._clear_write_failure = Mock()
        self._show_write_failure = Mock()
        self._attach_ssh(ssh)


def _ssh():
    return SimpleNamespace(send_shell_input=Mock(return_value=True),
                           resize_shell_pty=Mock(), _wx_output_subscribers=[])


def test_rebind_discards_pending_and_replays_geometry():
    old, new = _ssh(), _ssh()
    panel = Panel(old)
    panel._gtk_queue.enqueue("hpcPaste", "old-paste")
    panel.set_ssh(new)
    assert not old._wx_output_subscribers
    assert not panel._pending and panel._pending_bytes == 0
    assert not panel._pending_paste and panel._pending_paste_bytes == 0
    assert panel._gtk_queue.queued_entries == 0
    assert panel._gtk_screen_snapshot is None
    assert not panel._gtk_query_pending
    panel._stop_fragment_response_timer.assert_called_once()
    new.resize_shell_pty.assert_called_once_with(90, 30)
    panel._handle_resize(90, 30)
    new.resize_shell_pty.assert_called_once_with(90, 30)
    assert panel._terminal_model._send_input == new.send_shell_input


def test_rebind_missing_callbacks_never_reuses_old_transport():
    old = _ssh()
    panel = Panel(old)
    panel.set_ssh(SimpleNamespace(_wx_output_subscribers=[]))
    assert panel._send_input is None and panel._resize_pty is None
    assert panel._terminal_model._send_input is None
    assert not panel._handle_input("new-input")
    old.send_shell_input.assert_not_called()
    old.resize_shell_pty.assert_not_called()


def test_closed_terminal_cannot_reattach():
    old, new = _ssh(), _ssh()
    panel = Panel(old)
    panel._closed = True
    panel.set_ssh(new)
    assert not new._wx_output_subscribers


@pytest.mark.parametrize("accepted", [False, True])
def test_clipboard_reports_paste_acceptance(accepted):
    class Clipboard:
        def Open(self): return True
        def GetData(self, value):
            value.text = "fixture"
            return True
        def Close(self): pass
    class Text:
        def GetText(self): return self.text
    panel = SimpleNamespace(_handle_input=Mock(), hpc_paste=Mock(return_value=accepted))
    install_terminal_clipboard_shortcuts(panel, SimpleNamespace(TheClipboard=Clipboard(), TextDataObject=Text))
    assert panel._handle_input(CLIPBOARD_PASTE_REQUEST) is accepted
    panel._wx_terminal_clipboard_input = None
    panel._closed = True
    panel.hpc_paste.reset_mock()
    assert panel._handle_input(CLIPBOARD_PASTE_REQUEST) is False
    panel.hpc_paste.assert_not_called()


def test_late_owned_paste_and_retired_controller_are_rejected():
    current, retired = object(), object()
    document_id = "fedcba9876543210fedcba9876543210"
    panel = SimpleNamespace(_closed=False, _generation=7, _webview=current,
                            _handle_input=Mock(), _navigation_pending=False,
                            _active_document_id=document_id, _pending_document_id=None,
                            _record_webview_event=lambda *_args, **_fields: None)
    def deliver(source, generation):
        event = SimpleNamespace(GetEventObject=lambda: source,
            GetString=lambda: json.dumps({"type": "input", "data": "fixture", "documentId": document_id,
                                 "sessionGeneration": 7, "pasteGeneration": generation}))
        TerminalBridgeMixin._on_script_message(panel, event)
    deliver(current, 6)
    deliver(retired, 7)
    deliver(current, True)
    panel._handle_input.assert_not_called()
    deliver(current, 7)
    panel._handle_input.assert_called_once_with("fixture")


def test_owned_paste_counts_against_fragment_byte_limit():
    queue = TerminalFragmentQueue()
    payload = {"text": "x" * MAX_QUEUE_BYTES, "generation": 1}
    assert not queue.enqueue("hpcPasteOwned", payload)
    assert queue.queued_bytes == 0
    valid = 'window.hpcPasteOwned && window.hpcPasteOwned({"text":"fixture","generation":2});'
    assert parse_terminal_call(valid) == ("hpcPasteOwned", {"text": "fixture", "generation": 2})
    assert parse_terminal_call(valid.replace('"generation":2', '"generation":true')) is None


def test_async_snapshot_rejects_invalidated_and_old_generation_responses():
    panel = Panel(_ssh())
    panel._ready = panel._is_parity = True
    panel._webview = object()
    panel._run_js = Mock(return_value=True)
    assert panel._native_get_snapshot() is None
    first = panel._native_snapshot_pending[1]
    panel._invalidate_native_snapshot()
    panel._accept_native_snapshot({"request": first, "value": {}, "bufferText": "old"})
    assert panel._native_get_snapshot() is None
    second = panel._native_snapshot_pending[1]
    panel._generation += 1
    panel._accept_native_snapshot({"request": second, "value": {}, "bufferText": "old"})
    assert panel._native_get_snapshot() is None
    third = panel._native_snapshot_pending[1]
    assert third > second > first
    panel._accept_native_snapshot({"request": third, "value": {"bufferType": "normal"}, "bufferText": "fresh"})
    assert panel._native_get_snapshot()[2] == "fresh"
    assert panel._run_js.call_count == 3
