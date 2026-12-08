"""macOS terminal commands must not depend on wx RunScriptAsync.

wxWidgets 3.2 wraps RunScriptAsync code in eval(); WKWebView applies the
terminal page CSP (script-src 'self') to it, so every Python-to-JS call
was silently dropped on macOS: no output, focus, paste or readback.
"""

from __future__ import annotations

import pytest

from hpc_gui import wx_terminal_url_bridge
from hpc_gui.wx_terminal_url_bridge import uses_fragment_transport
from hpc_gui.wx_terminal_webview_io import TerminalIOMixin


@pytest.mark.parametrize(
    ("platform", "expected"),
    [("darwin", True), ("linux", True), ("win32", False)],
)
def test_fragment_transport_platforms(platform, expected):
    assert uses_fragment_transport(platform) is expected


class _WebView:
    def __init__(self):
        self.scripts = []

    def RunScriptAsync(self, code):
        self.scripts.append(code)


class _Panel(TerminalIOMixin):
    def __init__(self):
        self._closed = False
        self._is_parity = True
        self._webview = _WebView()
        self.enqueued = []

    def _fragment_enqueue(self, method, arg=None):
        self.enqueued.append((method, arg))
        return True


def _on(monkeypatch, platform):
    monkeypatch.setattr(wx_terminal_url_bridge.sys, "platform", platform)


def test_macos_terminal_calls_use_fragment_transport_not_eval(monkeypatch):
    _on(monkeypatch, "darwin")
    panel = _Panel()
    assert panel._run_js('window.hpcWrite && window.hpcWrite("hi");') is True
    assert panel._run_js("window.hpcFocus && window.hpcFocus();") is True
    assert panel.enqueued == [("hpcWrite", "hi"), ("hpcFocus", None)]
    assert panel._webview.scripts == []


def test_macos_rejects_unlisted_script_instead_of_eval(monkeypatch):
    _on(monkeypatch, "darwin")
    panel = _Panel()
    assert panel._run_js("document.body.innerHTML = '';") is False
    assert panel._webview.scripts == [] and panel.enqueued == []


def test_windows_keeps_webview2_run_script_async(monkeypatch):
    _on(monkeypatch, "win32")
    panel = _Panel()
    assert panel._run_js("window.hpcFocus && window.hpcFocus();") is True
    assert panel._webview.scripts == ["window.hpcFocus && window.hpcFocus();"]
    assert panel.enqueued == []

