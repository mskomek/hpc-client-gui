"""Local file-fragment transport for WebKitGTK terminal commands."""

import time
import uuid

try:
    import wx
except ImportError:  # keep non-GUI protocol tooling importable without wxPython
    wx = None

from hpc_gui.wx_terminal_url_bridge import encode_terminal_fragment, uses_fragment_transport
from hpc_gui.wx_terminal_fragment_queue import TerminalFragmentQueue
from hpc_gui.wx_terminal_webview_telemetry import record_webview_event

ACK_TIMEOUT_MS = 5000
SCREEN_RESPONSE_TIMEOUT_MS = 2000


class TerminalFragmentTransportMixin:
    """Serialize bounded commands over same-document local fragment changes."""

    def _init_fragment_transport(self, base_url):
        self._gtk_fragment_transport = uses_fragment_transport()
        self._gtk_base_url = base_url
        self._gtk_queue = TerminalFragmentQueue()
        self._gtk_channel = uuid.uuid4().hex
        self._gtk_send_scheduled = False
        self._gtk_load_attempt = 0
        self._gtk_loaded_marker = None
        self._gtk_ack_timer = None
        self._gtk_ack_timer_seq = None
        self._gtk_ack_deadline = 0.0
        self._gtk_response_timer = None
        self._gtk_response_timer_seq = None
        self._gtk_response_deadline = 0.0
        self._gtk_screen_snapshot = None
        self._gtk_query_pending = False
        self._gtk_query_seq = None
        self._gtk_query_stale = False

    def _init_fragment_timer(self):
        if self._gtk_fragment_transport and wx is not None:
            self._gtk_ack_timer = wx.Timer(self)
            self.Bind(wx.EVT_TIMER, self._on_fragment_ack_timeout, self._gtk_ack_timer)
            self._gtk_response_timer = wx.Timer(self)
            self.Bind(
                wx.EVT_TIMER,
                self._on_fragment_response_timeout,
                self._gtk_response_timer,
            )

    def _fragment_enqueue(self, method, arg=None):
        if self._closed or self._webview is None:
            return False
        if method in {"hpcWrite", "hpcClear"}:
            if not self._gtk_query_pending:
                self._stop_fragment_response_timer()
            self._gtk_screen_snapshot = None
            self._gtk_query_stale = self._gtk_query_pending
        accepted = self._gtk_queue.enqueue(method, arg)
        if method == "hpcGetScreenState":
            if accepted:
                # The renderer may acknowledge the fragment before its
                # separate screen-state response reaches wx.
                self._gtk_query_seq = self._gtk_queue.last_sequence
                self._gtk_query_stale = False
            else:
                self._gtk_query_pending = False
                self._gtk_query_seq = None
                self._gtk_query_stale = False
        if method == "hpcWrite":
            if not self._gtk_send_scheduled:
                self._gtk_send_scheduled = True
                if wx is not None:
                    wx.CallAfter(self._send_scheduled_fragment)
                else:
                    self._send_scheduled_fragment()
        else:
            self._send_next_fragment()
        return accepted

    def _send_scheduled_fragment(self):
        self._gtk_send_scheduled = False
        self._send_next_fragment()

    def _send_next_fragment(self):
        if self._closed or self._webview is None:
            return
        if getattr(self, "_navigation_pending", False):
            # A fragment load during a document navigation is resolved against
            # the outgoing document and cancels the new load; bridge-ready
            # of the replacement document resumes the queue.
            return
        command = self._gtk_queue.start_next()
        if command is None:
            return
        loaded = (command.seq, getattr(self, "_navigation_generation", 0))
        if getattr(self, "_gtk_loaded_marker", None) == loaded:
            # Already delivered to this document; its ACK timer owns retries.
            return
        self._load_fragment(command)
        self._start_fragment_ack_timer(command.seq)

    def _load_fragment(self, command):
        try:
            self._gtk_load_attempt = getattr(self, "_gtk_load_attempt", 0) + 1
            fragment = encode_terminal_fragment(
                command.seq, command.method, command.arg, channel=self._gtk_channel,
                session_generation=self._generation, attempt=self._gtk_load_attempt,
            )
            self._gtk_loaded_marker = (
                command.seq, getattr(self, "_navigation_generation", 0)
            )
            self._webview.LoadURL(self._gtk_base_url + fragment)
        except Exception:
            self._stop_fragment_response_timer()
            self._gtk_screen_snapshot = None
            self._gtk_query_pending = False
            self._gtk_query_seq = None
            self._gtk_query_stale = False

    def _start_fragment_ack_timer(self, seq):
        if self._gtk_ack_timer is None:
            return
        self._gtk_ack_timer_seq = seq
        self._gtk_ack_deadline = time.monotonic() + ACK_TIMEOUT_MS / 1000
        self._gtk_ack_timer.Start(ACK_TIMEOUT_MS, oneShot=True)

    def _stop_fragment_ack_timer(self):
        self._gtk_ack_timer_seq = None
        self._gtk_ack_deadline = 0.0
        try:
            if self._gtk_ack_timer and self._gtk_ack_timer.IsRunning():
                self._gtk_ack_timer.Stop()
        except Exception:
            pass

    def _start_fragment_response_timer(self, seq):
        if self._gtk_response_timer is None:
            return
        self._gtk_response_timer_seq = seq
        self._gtk_response_deadline = (
            time.monotonic() + SCREEN_RESPONSE_TIMEOUT_MS / 1000
        )
        self._gtk_response_timer.Start(SCREEN_RESPONSE_TIMEOUT_MS, oneShot=True)

    def _stop_fragment_response_timer(self):
        self._gtk_response_timer_seq = None
        self._gtk_response_deadline = 0.0
        try:
            if self._gtk_response_timer and self._gtk_response_timer.IsRunning():
                self._gtk_response_timer.Stop()
        except Exception:
            pass

    def _on_fragment_response_timeout(self, _event=None):
        if self._closed or self._webview is None:
            return
        seq = self._gtk_response_timer_seq
        if (seq is None or not self._gtk_query_pending
                or self._gtk_query_seq != seq):
            self._stop_fragment_response_timer()
            return
        remaining = int((self._gtk_response_deadline - time.monotonic()) * 1000)
        if remaining > 0:
            self._gtk_response_timer.Start(remaining, oneShot=True)
            return
        self._stop_fragment_response_timer()
        self._gtk_query_pending = False
        self._gtk_query_seq = None
        self._gtk_query_stale = False

    def _on_fragment_ack_timeout(self, _event=None):
        if self._closed or self._webview is None:
            return
        current = self._gtk_queue.inflight
        if current is None or current.seq != self._gtk_ack_timer_seq:
            return
        remaining = int((self._gtk_ack_deadline - time.monotonic()) * 1000)
        if remaining > 0:
            self._gtk_ack_timer.Start(remaining, oneShot=True)
            return
        if getattr(self, "_navigation_pending", False):
            self._start_fragment_ack_timer(current.seq)
            return
        retry, exhausted = self._gtk_queue.retry(current.seq)
        if retry is not None:
            self._load_fragment(retry)
            self._start_fragment_ack_timer(retry.seq)
        elif exhausted:
            self._stop_fragment_ack_timer()
            if current.method == "hpcWrite":
                self._gtk_queue.report_output_loss()
            if current.method == "hpcGetScreenState":
                self._gtk_query_pending = False
                self._gtk_query_seq = None
                self._gtk_query_stale = False
            self._gtk_screen_snapshot = None
            self._send_next_fragment()

    def _fragment_acknowledged(self, seq):
        current = self._gtk_queue.inflight
        if not self._gtk_queue.acknowledge(seq):
            return False
        self._stop_fragment_ack_timer()
        if (current is not None and current.method == "hpcGetScreenState"
                and self._gtk_query_pending and self._gtk_query_seq == seq):
            self._start_fragment_response_timer(seq)
        self._send_next_fragment()
        return True

    def _gtk_get_snapshot(self):
        if self._closed or not self._ready:
            return None
        if self._gtk_screen_snapshot is None and not self._gtk_query_pending:
            self._gtk_query_pending = True
            self._fragment_enqueue("hpcGetScreenState")
            record_webview_event(
                self, "snapshot-request", request=getattr(self, "_gtk_query_seq", None),
                transport="gtk-fragment",
            )
        return self._gtk_screen_snapshot
